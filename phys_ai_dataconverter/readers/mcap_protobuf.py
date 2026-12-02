"""
Protobuf-encoded MCAP files (Foxglove format, ABC-130k dataset format).

Messages are Protobuf-encoded with schema definitions embedded in the MCAP file.
Used by Foxglove Studio and datasets like ABC-130k.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from google.protobuf.descriptor_pb2 import FileDescriptorSet
from google.protobuf.message_factory import GetMessages
from mcap.reader import make_reader

from phys_ai_dataconverter.model import (
    CARTESIAN_POSE, GRIPPER_STATE, IMAGE, JOINT_STATE,
    CartesianPose, CompressedImage, ConversionError, Stream, TopicInfo,
)

EXTENSIONS = (".mcap",)

# Map schema names to our internal stream kinds
SCHEMA_KINDS = {
    "RobotState": JOINT_STATE,           # Joint state (position, velocity) + EE pose (pose field)
    "GripperState": GRIPPER_STATE,       # Gripper aperture only
    "foxglove.CompressedVideo": IMAGE,   # Compressed video frames
}

# ABC-130k specific: RobotState contains BOTH joints and EE pose
# We'll store both and let the caller decide which to use based on topic selection


def _timestamp_ns(msg) -> int:
    """Extract timestamp from protobuf message with google.protobuf.Timestamp field."""
    if hasattr(msg, "timestamp"):
        ts = msg.timestamp
        return int(ts.seconds) * 1_000_000_000 + int(ts.nanos)
    return 0


def list_topics(path: Path) -> dict[str, TopicInfo]:
    """List topics in a Protobuf MCAP file."""
    with path.open("rb") as f:
        summary = make_reader(f).get_summary()
    if summary is None:
        raise ConversionError(f"{path}: no MCAP summary (recording not closed?); repair it with `mcap recover`")

    counts = summary.statistics.channel_message_counts if summary.statistics else {}
    out = {}
    for cid, ch in summary.channels.items():
        sc = summary.schemas.get(ch.schema_id)
        name = sc.name if sc else ""
        kind = SCHEMA_KINDS.get(name)
        out[ch.topic] = TopicInfo(ch.topic, kind, name, counts.get(cid, 0))
    return out


def first_images(path: Path, topics: list[str]) -> dict[str, CompressedImage]:
    """Get first frame from each camera topic (for resolution detection)."""
    found: dict[str, CompressedImage] = {}

    with path.open("rb") as f:
        reader = make_reader(f)
        summary = reader.get_summary()
        if not summary:
            raise ConversionError(f"{path}: no MCAP summary")

        # Build protobuf message types from schemas
        schema_types = _build_message_types(summary)

        for schema, channel, message in reader.iter_messages(topics=topics, log_time_order=False):
            raw_data = message.data
            if channel.topic in found or channel.topic not in topics:
                continue

            msg_type = schema_types.get(schema.name)
            if msg_type and schema.name == "foxglove.CompressedVideo":
                msg = msg_type()
                msg.ParseFromString(raw_data)
                # foxglove.CompressedVideo: data field contains compressed image
                found[channel.topic] = CompressedImage(msg.format, bytes(msg.data))
                if len(found) == len(topics):
                    break

    return found


def read(path: Path, topics: set[str]) -> dict[str, Stream]:
    """Read and decode Protobuf messages from MCAP file."""
    streams: dict[str, Stream] = {}

    with path.open("rb") as f:
        reader = make_reader(f)
        summary = reader.get_summary()
        if not summary:
            raise ConversionError(f"{path}: no MCAP summary")

        # Build protobuf message types from schemas
        schema_types = _build_message_types(summary)

        for schema, channel, message in reader.iter_messages(topics=sorted(topics), log_time_order=True):
            raw_data = message.data
            record = message
            kind = SCHEMA_KINDS.get(schema.name)
            if kind is None:
                raise ConversionError(
                    f"{path.name}: {channel.topic} is {schema.name}, which the converter cannot use"
                )

            msg_type = schema_types.get(schema.name)
            if not msg_type:
                raise ConversionError(f"{path.name}: no message type for schema {schema.name}")

            # Decode protobuf message
            msg = msg_type()
            msg.ParseFromString(raw_data)

            s = streams.setdefault(channel.topic, Stream(channel.topic, kind, schema.name))
            s.log_ns.append(record.log_time)
            s.stamp_ns.append(_timestamp_ns(msg))

            # Parse message based on schema type
            if schema.name == "RobotState":
                # ABC-130k RobotState contains BOTH joint data AND end-effector pose!
                # - position: array of joint positions (6 values per arm)
                # - pose: 4x4 transformation matrix (16 values) for end-effector

                # Joint positions
                positions = np.array(msg.position, dtype=np.float64)
                joint_names = tuple(f"joint_{i}" for i in range(len(positions)))

                # End-effector pose (4x4 matrix stored as 16-element array)
                # Convert to position (xyz) + quaternion (xyzw)
                if hasattr(msg, "pose") and len(msg.pose) == 16:
                    # Extract translation from last column of 4x4 matrix
                    # Matrix is row-major: [m00, m01, m02, m03, m10, m11, m12, m13, ...]
                    pose_matrix = np.array(msg.pose, dtype=np.float64).reshape(4, 4)
                    position = tuple(pose_matrix[:3, 3])  # Last column, first 3 rows

                    # Extract rotation matrix and convert to quaternion
                    # Using simple conversion (can be improved)
                    rot = pose_matrix[:3, :3]
                    qw = np.sqrt(1.0 + rot[0, 0] + rot[1, 1] + rot[2, 2]) / 2.0
                    qx = (rot[2, 1] - rot[1, 2]) / (4.0 * qw) if qw > 1e-6 else 0.0
                    qy = (rot[0, 2] - rot[2, 0]) / (4.0 * qw) if qw > 1e-6 else 0.0
                    qz = (rot[1, 0] - rot[0, 1]) / (4.0 * qw) if qw > 1e-6 else 0.0
                    orientation = (float(qx), float(qy), float(qz), float(qw))

                    ee_pose = CartesianPose(position=position, orientation=orientation)
                else:
                    ee_pose = None

                # Store tuple: (joint_names, joint_positions, ee_pose)
                s.values.append((joint_names, positions, ee_pose))

            elif schema.name == "GripperState":
                # ABC-130k GripperState contains just gripper aperture
                # position field is a single value (0-1 range for gripper)
                if hasattr(msg, "position") and len(msg.position) > 0:
                    gripper_value = float(msg.position[0])
                else:
                    gripper_value = 0.0

                s.values.append(gripper_value)

            elif schema.name == "foxglove.CompressedVideo":
                # Compressed video frame
                s.values.append(CompressedImage(msg.format, bytes(msg.data)))

    for t in topics:
        if t not in streams:
            raise ConversionError(f"{path.name}: topic {t} has no messages")

    return streams


def _build_message_types(summary) -> dict[str, type]:
    """Build protobuf message types from MCAP schema definitions."""
    types = {}

    for schema_id, schema in summary.schemas.items():
        if schema.encoding != "protobuf":
            continue

        try:
            # Parse FileDescriptorSet from schema data
            fds = FileDescriptorSet()
            fds.ParseFromString(schema.data)

            # Build message types from descriptors
            messages = GetMessages(fds.file)

            # Find the message type matching this schema name
            for msg_name, msg_type in messages.items():
                # Schema name might be "RobotState" and msg_name might be "robot.RobotState"
                if msg_name.endswith(schema.name) or msg_name == schema.name:
                    types[schema.name] = msg_type
                    break
                # For foxglove.CompressedVideo
                if schema.name == "foxglove.CompressedVideo" and "CompressedVideo" in msg_name:
                    types[schema.name] = msg_type
                    break
        except Exception as e:
            # If we can't parse a schema, that's okay - we just won't support it
            continue

    return types
