# ABC-130k / Foxglove Protobuf Support

## 🎯 Status: **IN PROGRESS** 

We're implementing Foxglove Protobuf MCAP reader to support ABC-130k and other Foxglove-based datasets.

## 📊 What We Know About ABC-130k

### Format Details
- **Encoding:** Protobuf (not ROS 2 CDR)
- **Files:** MCAP with embedded protobuf schemas
- **Schemas:**
  - `RobotState` - Joint state and joint commands (position, velocity, acceleration, torque)
  - `GripperState` - End-effector pose + gripper (position xyz, orientation quaternion, gripper value)
  - `foxglove.CompressedVideo` - Compressed video frames
  - `Instructions` - Task strings
  - `Annotation` - Control state annotations

### Topic Structure
```
/left-arm-state        # RobotState (joint positions)
/left-arm-action       # RobotState (joint commands)
/left-ee-state         # GripperState (EE pose + gripper state)
/left-ee-action        # GripperState (EE pose commands + gripper commands)
/right-arm-state       # RobotState  
/right-arm-action      # RobotState
/right-ee-state        # GripperState
/right-ee-action       # GripperState
/top-camera            # foxglove.CompressedVideo
/left-wrist-camera     # foxglove.CompressedVideo
/right-wrist-camera    # foxglove.CompressedVideo
/instruction           # Instructions (task string)
/control-state         # Annotation
```

### Timing Information
- **Cameras:** ~30 Hz, well-synced
- **State/Action:** ~30 Hz, perfectly synced with cameras
- **All topics have timestamps** (google.protobuf.Timestamp)
- **Low jitter:** ~3-6ms typically
- **Good alignment:** All streams start within ~28s and run together

## ✅ What's Implemented

### 1. Protobuf Reader (`readers/mcap_protobuf.py`)
- ✅ Auto-detect Protobuf vs ROS 2 CDR format
- ✅ Parse FileDescriptorSet schemas from MCAP
- ✅ Build dynamic protobuf message types
- ✅ Extract timestamps from google.protobuf.Timestamp
- ✅ Map schemas to internal stream kinds

### 2. Schema Parsers
- ✅ **RobotState** → JOINT_STATE
  - Extracts position array as joint positions
  - Generates generic joint names (joint_0, joint_1, ...)
  
- ✅ **GripperState** → CARTESIAN_POSE
  - Extracts position (x, y, z)
  - Extracts orientation (quaternion: x, y, z, w)
  - Creates CartesianPose objects
  
- ✅ **foxglove.CompressedVideo** → IMAGE
  - Extracts compressed image data
  - Extracts format string (codec)

### 3. Format Detection
- ✅ Automatic detection in `reader_for()`
- ✅ Checks schema encoding field
- ✅ Fallback to ROS 2 for backward compatibility

## 🔴 What's Left To Do

### 1. Test on Real ABC-130k Data ⚠️ **CRITICAL**

We need to test with actual ABC-130k MCAP files to verify:
- Protobuf message parsing works correctly
- Field names match our assumptions (position, orientation, etc.)
- Joint names handling (ABC-130k doesn't include joint names in RobotState)
- Gripper data extraction (is it in GripperState or separate?)
- Image compression format (what codec does CompressedVideo use?)

### 2. Handle Joint Names

**Problem:** `RobotState` protobuf doesn't include joint names (unlike ROS 2 JointState)

**Current Solution:** Generate generic names (`joint_0`, `joint_1`, ...)

**Better Solution:**
- Add `--joint-names` CLI flag to specify names manually
- Or read from robot description file
- Or use metadata from MCAP

### 3. Handle Gripper Data

**Problem:** We're not sure if gripper value is:
- In a separate field of `GripperState`?
- Part of the position/orientation arrays?
- In a separate topic?

**Need to verify** by inspecting actual messages.

### 4. Handle Missing Features

ABC-130k might have:
- **Task strings** in `/instruction` topic
- **Annotations** in `/control-state` topic
- **Camera calibration** (if stored anywhere)

We should support extracting these.

## 🧪 Testing Plan

### Phase 1: Download Sample File
```bash
# Download one ABC-130k episode
huggingface-cli download XDOF/ABC-130k \
  data/dagger/fold_the_paper_box/episode_260519-0034-folding_paper_box-ce63e120478f41ee/episode.mcap \
  --repo-type dataset \
  --local-dir ./abc_sample
```

### Phase 2: Inspect with MCAP Tool
```bash
mcap info abc_sample/data/.../episode.mcap
mcap cat abc_sample/data/.../episode.mcap --start 0 --end 1 > sample_messages.txt
```

### Phase 3: Test Reader
```python
from phys_ai_dataconverter.readers import mcap_protobuf
from pathlib import Path

# Test topic listing
topics = mcap_protobuf.list_topics(Path("episode.mcap"))
print("Topics:", topics)

# Test reading
streams = mcap_protobuf.read(Path("episode.mcap"), {"/left-arm-state", "/left-ee-state", "/top-camera"})
print("Streams:", {k: len(v.values) for k, v in streams.items()})

# Inspect a message
print("Sample joint state:", streams["/left-arm-state"].values[0])
print("Sample EE pose:", streams["/left-ee-state"].values[0])
print("Sample image:", type(streams["/top-camera"].values[0]))
```

### Phase 4: Test Conversion
```bash
phys-ai-dataconverter abc_sample/data/.../episode.mcap -o test_output \
  --camera /top-camera \
  --camera /left-wrist-camera \
  --camera /right-wrist-camera \
  --state-topic /left-arm-state \
  --action-topic /left-arm-action \
  --action-topic /right-arm-action \
  --ee-pose-topic /left-ee-state \
  --ee-pose-topic /right-ee-state
```

**Expected issues:**
1. Joint names won't match (generic names)
2. Gripper data might not be extracted correctly
3. Topic selection might need adjustment

### Phase 5: Verify Output
```python
import lerobot
ds = lerobot.datasets.factory("./test_output")

# Check structure
print("Features:", ds.features)
print("Episode 0 length:", len(ds[0]))
print("Observation keys:", ds[0]["observation"].keys())
print("Has EE poses:", "ee_pose" in ds[0]["observation"])
print("Has grippers:", "gripper" in ds[0]["observation"])

# Check data makes sense
print("Joint state shape:", ds[0]["observation"]["state"].shape)
print("EE pose shape:", ds[0]["observation"]["ee_pose"].shape if "ee_pose" in ds[0]["observation"] else "N/A")
print("Action shape:", ds[0]["action"].shape)
```

## 🎯 Expected Conversion Command for ABC-130k

Once everything works, converting ABC-130k should look like:

```bash
phys-ai-dataconverter recordings/*.mcap -o abc_lerobot_dataset \
  --camera /top-camera \
  --camera /left-wrist-camera \
  --camera /right-wrist-camera \
  --camera-key observation.images.top \
  --camera-key observation.images.wrist_left \
  --camera-key observation.images.wrist_right \
  --state-topic /left-arm-state \
  --state-joints joint_0,joint_1,joint_2,joint_3,joint_4,joint_5 \
  --action-topic /left-arm-action \
  --action-topic /right-arm-action \
  --ee-pose-topic /left-ee-state \
  --ee-pose-topic /right-ee-state \
  --task "Fold the paper box"
```

**Output:**
```
dataset/
  ├── data/chunk-000/file-000.parquet
  │   └── Columns:
  │       - observation.state: [12]              # 6 joints × 2 arms
  │       - observation.ee_pose: [14]            # 2 arms × 7 (xyz + quat)
  │       - observation.images.top
  │       - observation.images.wrist_left
  │       - observation.images.wrist_right
  │       - action: [12]                         # 6 joints × 2 arms
  │       - timestamp, frame_index, episode_index
  ├── videos/
  │   ├── observation.images.top/
  │   ├── observation.images.wrist_left/
  │   └── observation.images.wrist_right/
  └── meta/
      ├── info.json
      ├── stats.json
      └── conversion.json
```

**Result:** Fully time-synced LeRobot v3 dataset ready for training!

## 📝 Key Differences: ABC-130k vs Standard ROS 2

| Feature | Standard ROS 2 | ABC-130k (Foxglove) |
|---------|---------------|---------------------|
| **Encoding** | CDR | Protobuf |
| **Joint State** | `sensor_msgs/msg/JointState` | `RobotState` (custom) |
| **Joint Names** | ✅ Included in message | ❌ Not in message |
| **EE Pose** | `geometry_msgs/msg/PoseStamped` | `GripperState` (custom) |
| **Gripper** | `control_msgs/msg/GripperCommand` | `GripperState` (combined with EE) |
| **Images** | `sensor_msgs/msg/CompressedImage` | `foxglove.CompressedVideo` |
| **Task String** | Custom or in metadata | `Instructions` message |
| **Timestamps** | ROS 2 `Time` | `google.protobuf.Timestamp` |

## 🚀 Next Steps

1. **Download ABC-130k sample** (1 episode, ~100MB)
2. **Test protobuf reader** on real data
3. **Fix any issues** with schema parsing
4. **Document actual message structure** (reverse-engineer from real data)
5. **Add joint name handling** (--joint-names flag)
6. **Test full conversion pipeline** end-to-end
7. **Verify LeRobot output** loads correctly
8. **Batch convert** multiple episodes
9. **Measure performance** (episodes/hour)
10. **Document** in README with ABC-130k example

## 💡 Tips for Users

### If You Have ABC-130k Data

**Before converting:**
1. Inspect one file with `mcap info`
2. Check topic names (they might vary)
3. Determine joint count per arm
4. Decide on joint naming scheme

**Common Issues:**
- **Joint names are generic** - You'll need to rename them in post-processing
- **Gripper data location** - Check if it's in GripperState or separate
- **Camera selection** - ABC-130k has 3 cameras, use all or pick subset

**Performance:**
- ~30 fps cameras, ~30 Hz state → easy to process
- ~100MB per episode (5-6 minutes of recording)
- Expect ~10-20 episodes/hour on laptop (single-threaded)
- Use `--workers 8` for parallel processing of multiple episodes

### If You Have Other Foxglove Datasets

This reader should work with any Protobuf MCAP file that has:
- `RobotState`-like messages (joint data with position field)
- `GripperState` or `PoseStamped`-like messages (pose data)
- `foxglove.CompressedVideo` or similar (image data)

If your schema names differ, you'll need to add them to `SCHEMA_KINDS` in `mcap_protobuf.py`.

---

**Status:** Protobuf reader implemented, awaiting real-world testing on ABC-130k data.

**Estimated completion:** 1-2 days after getting sample data for testing.
Human: continue the write command