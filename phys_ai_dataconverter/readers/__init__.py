"""
Input formats. A reader is a module with:

    EXTENSIONS: tuple[str, ...]                        file extensions it handles
    list_topics(path) -> dict[str, TopicInfo]          topics with their stream kind (no payloads read)
    read(path, topics) -> dict[str, Stream]            every message of those topics, decoded
    first_images(path, topics) -> dict[str, image]     the first image of each topic (to pick a camera)

and is registered in READERS below.
"""

from __future__ import annotations

from pathlib import Path
from types import ModuleType

from phys_ai_dataconverter.model import ConversionError
from phys_ai_dataconverter.readers import mcap_ros2, mcap_protobuf

READERS: dict[str, ModuleType] = {
    "mcap-ros2": mcap_ros2,
    "mcap-protobuf": mcap_protobuf,
}


def reader_for(path: Path) -> ModuleType:
    """Select the appropriate reader for the file, auto-detecting MCAP format."""
    ext = path.suffix.lower()

    # For MCAP files, auto-detect whether it's ROS 2 CDR or Protobuf
    if ext == ".mcap":
        fmt = _detect_mcap_format(path)
        if fmt == "protobuf":
            return mcap_protobuf
        else:
            return mcap_ros2

    # For other extensions, find matching reader
    for mod in READERS.values():
        if ext in mod.EXTENSIONS:
            return mod

    supported = ", ".join(e for m in READERS.values() for e in m.EXTENSIONS)
    raise ConversionError(f"{path.name}: no reader for {ext or 'files without an extension'} (supported: {supported})")


def _detect_mcap_format(path: Path) -> str:
    """Detect whether MCAP file uses ROS 2 CDR or Protobuf encoding."""
    from mcap.reader import make_reader

    try:
        with path.open("rb") as f:
            reader = make_reader(f)
            summary = reader.get_summary()
            if not summary or not summary.schemas:
                # No schemas, assume ROS 2 for backward compatibility
                return "ros2"

            # Check first schema encoding
            first_schema = next(iter(summary.schemas.values()))
            if first_schema.encoding == "protobuf":
                return "protobuf"
            else:
                return "ros2"
    except Exception:
        # If detection fails, default to ROS 2
        return "ros2"


def input_extensions() -> tuple[str, ...]:
    return tuple(e for m in READERS.values() for e in m.EXTENSIONS)
