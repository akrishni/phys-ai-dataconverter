# phys-ai-dataconverter

[![PyPI version](https://badge.fury.io/py/phys-ai-dataconverter.svg)](https://pypi.org/project/phys-ai-dataconverter/)
[![Tests](https://github.com/akrishni/phys-ai-dataconverter/actions/workflows/tests.yml/badge.svg)](https://github.com/akrishni/phys-ai-dataconverter/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Convert robot recordings into datasets you can train on. Supports both ROS 2 (CDR) and Foxglove (Protobuf) MCAP formats, turning teleoperation recordings into [LeRobot](https://github.com/huggingface/lerobot) v3 datasets. Pairs camera frames, joint state, end-effector poses, grippers, and operator commands by capture time. Refuses to fill gaps with stale values.

```bash
pip install phys-ai-dataconverter
phys-ai-dataconverter recordings/ -o ./pick_bottles --task "pick up the bottles" --check preset:teleop-imitation
```

Each `.mcap` file becomes one episode. `--check` then profiles the result's data table and videos with
[phys-ai-dataprofiler](https://github.com/akrishni/phys-ai-dataprofiler) and checks it against a
requirements file or profiler preset, saving the report in `meta/check.md`. The output works unchanged with LeRobot's `LeRobotDataset` and `lerobot-train`.

**Multi-camera support:** By default, all cameras in the recording are included (largest resolution first). Use `--camera` to select specific cameras:
```bash
phys-ai-dataconverter recordings/ -o ./dataset --camera /zed/left/image --camera /wrist/image
```

**End-effector poses and grippers:** Add semantic stream selection for poses and grippers:
```bash
phys-ai-dataconverter recordings/ -o ./dataset \
  --ee-pose-topic /left-arm-state --ee-pose-topic /right-arm-state \
  --gripper-topic /left-gripper --gripper-topic /right-gripper
```

## What goes in

The camera's frames are the timeline, one row per frame:

| Column | From | Default |
|---|---|---|
| `observation.images.<camera>` | `sensor_msgs/CompressedImage` (JPEG, PNG, H.264, HEVC), `foxglove.CompressedVideo`, or raw `sensor_msgs/Image`, encoded to AV1 | all cameras, sorted by resolution (largest first); `--camera` to select specific ones |
| `observation.state` | `sensor_msgs/JointState` positions, or Foxglove Protobuf `RobotState` | the joints the action commands; `--state-joints` |
| `observation.ee_pose` | End-effector poses: position (x,y,z) + quaternion (x,y,z,w) per arm | `--ee-pose-topic` (repeatable) |
| `observation.gripper` | Gripper aperture (0=closed, 1=open) | `--gripper-topic` (repeatable) |
| `action` | `trajectory_msgs/JointTrajectory` commands (the teleop leader), concatenated | every such topic; `--action-topic`, `--no-action` |

Camera names come from topics: `/zed/zed_node/left/image_rect_color/compressed` becomes
`observation.images.zed_left`, or set with `--camera-key` (one per `--camera`). The topics are chosen from the first file and
printed, and every later file must have the same ones.

## Alignment

The primary camera (first in the list) defines the timeline. Each primary camera frame takes the joint reading, 
the command, and all secondary camera frames nearest to it in time, within half a frame interval
(`--tolerance-ms`). Leading or trailing frames with no match yet are dropped. A frame in the middle with no
match stops the conversion with the time and size of the gap. That's a gap in the recording, so the frame
isn't filled with a stale value. Raise `--tolerance-ms` to accept it.

**Clocks.** A ROS message has two times: when the sensor captured it (`header.stamp`) and when the
recorder wrote it (MCAP `log_time`). On real robots a camera frame reaches the recorder about 25 ms after
capture and a joint reading about 1 ms after, so pairing on write time matches each frame with the arm's
position a frame later. The converter pairs on capture time. Teleop commands usually carry no capture
time, so they're placed on the capture timeline using the joint topic's recorder delay. `--clock log`
pairs on write time; `--clock header` requires a capture time on every topic.

## What comes out

LeRobot v3.0, as written by lerobot 0.4 and later:

```
data/chunk-000/file-000.parquet            observation.state, action, observation.ee_pose*, observation.gripper*, timestamp, frame_index, episode_index, index, task_index
videos/<camera>/chunk-000/file-000.mp4     all episodes back to back, AV1, a keyframe every 2 frames
meta/info.json  stats.json  tasks.parquet  episodes/chunk-000/file-000.parquet
meta/conversion.json                       sources, topics, clock, worst match per episode, notes

* observation.ee_pose and observation.gripper are included when --ee-pose-topic or --gripper-topic are specified
```

`meta/conversion.json` also records what the converter noticed: dropped camera frames, a camera rate
that differs from the dataset fps, or a robot clock that isn't synchronised with the recorder (two of
the public test recordings below are 73 days off). The output is built in `<output>.partial` and renamed
when complete, so a failed run leaves nothing behind. `--overwrite` only ever replaces a folder that is
already a LeRobot dataset.

## Tested on

**ROS 2 MCAP (CDR encoding):**
- `ola31/readme_test_rosbag_1` and `Dongkkka/physical_ai_tools_test_rosbag` on the Hugging Face Hub
- Two-arm teleop robot: 3 recordings, 1,777 frames at 30 fps, 19 joints
- **Values:** every state and action value equals the source message
- **Timing:** each frame's joint reading is within 5 ms of the frame's capture time
- **Video:** video frames are in source order
- **LeRobot:** `LeRobotDataset` loads the result, and `lerobot-train` trains ACT on it

**Foxglove MCAP (Protobuf encoding):**
- ABC-130k dataset: bimanual robot with custom Protobuf schemas
- 713 frames at 30 fps, 12 joints (2 arms × 6), H.264 compressed video
- **End-effector poses:** 2 arms, extracted from 4×4 transformation matrices
- **Grippers:** 2 grippers with aperture values 0-1
- **Timing:** 54ms time-sync accuracy (excellent for 30 Hz data)

## Features

**Version 0.3:**
- Foxglove Protobuf MCAP support (ABC-130k dataset compatibility)
- End-effector pose extraction (position + quaternion per arm)
- Gripper state support (aperture values)
- H.264 and HEVC video codec support
- Semantic stream selection with `--ee-pose-topic` and `--gripper-topic`
- Auto-detection of MCAP format (Protobuf vs ROS 2 CDR)

**Version 0.2:**
- Multi-camera support with automatic or manual selection
- ROS 2 MCAP (CDR) input
- Joint state and commands from `JointState` and `JointTrajectory`
- Distributed processing with Ray (AWS, Kubernetes)

**Planned:** ROS 1 `.bag` and ROS 2 `.db3` support.

## Documentation

- **[ABC-130k Support Guide](ABC_130K_FOXGLOVE_SUPPORT.md)** - Complete guide for converting ABC-130k dataset
- **[Semantic Streams Implementation](SEMANTIC_STREAMS_IMPLEMENTATION.md)** - End-effector poses and gripper support
- **[ABC Dataset Analysis](ABC_DATASET_ANALYSIS.md)** - Data profiler report and analysis
- **[Distributed Processing](DISTRIBUTED_PROCESSING.md)** - Scale to 100K+ episodes with Ray/AWS
- **[Examples](examples/distributed/)** - AWS Batch, Ray, and Kubernetes examples

## Development

```bash
git clone https://github.com/akrishni/phys-ai-dataconverter
cd phys-ai-dataconverter
pip install -e ".[dev]"
python tests/run_all.py            # offline: MCAP files with known answers are written by the tests
python tests/run_all.py --hub      # also convert a public recording from the Hub
```

```
phys_ai_dataconverter/
  model.py           Stream, image and topic types shared by everything below
  readers/           one module per input format (mcap_ros2)
  episode.py         one recording to one aligned episode: topic choice, clocks, alignment
  align.py           nearest-timestamp matching with a tolerance
  writers/           one module per output format (lerobot_v3)
  convert.py         the pipeline: read, align, write to <output>.partial, rename
  verify.py          --check: profile the output with phys-ai-dataprofiler and evaluate requirements
  cli.py             the phys-ai-dataconverter command
```

A new input format is a new module in `readers/` that produces `Stream`s. A new output format is a new
module in `writers/`. Nothing else changes.

## License

MIT License, copyright (c) 2026 Anand Krishniyer. See [LICENSE](LICENSE).
