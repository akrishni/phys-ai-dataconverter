# ABC-130k Dataset Analysis: Required Converter Features

## 📊 Dataset Overview

**ABC-130k** is the largest open bimanual robot teleoperation dataset:
- **130,703 episodes** across 195 tasks
- **3,591 hours** of recording time
- **23.3 TB** total size
- **Bimanual setup:** 2× 6-DoF YAM arms with parallel-jaw grippers
- **Format:** MCAP files (native multimodal format)

**Sources:**
- [XDOF/ABC-130k on HuggingFace](https://huggingface.co/datasets/XDOF/ABC-130k)
- [Kinetic Blocks Dataset Page](https://www.kineticblocks.com/open-data/abc-130k)
- [FiftyOne Documentation](https://docs.voxel51.com/dataset_zoo/datasets_hf/abc_130k.html)

---

## 🎥 Current vs. Required Features

### ✅ Already Supported (phys-ai-dataconverter v0.2.0)

| Feature | ABC-130k | Our Converter | Status |
|---------|----------|---------------|--------|
| **Input Format** | ROS 2 MCAP | ✅ ROS 2 MCAP | ✅ Supported |
| **Multi-Camera** | 3 cameras (1 top + 2 wrist) | ✅ Multiple cameras | ✅ Supported |
| **Joint States** | 6 joints × 2 arms = 12 joints | ✅ N joints | ✅ Supported |
| **Joint Commands** | Trajectory messages | ✅ JointTrajectory | ✅ Supported |
| **Video Codecs** | H.264, H.265 | ✅ Decode any codec | ✅ Supported |
| **Output Format** | LeRobot v3 | ✅ LeRobot v3 | ✅ Supported |
| **Timestamp Alignment** | Nearest-neighbor | ✅ Nearest within tolerance | ✅ Supported |

---

## ❌ Missing Features (Gaps for ABC-130k)

### 1. **End-Effector Poses** 🔴 HIGH PRIORITY

**ABC-130k includes:**
- World-frame 4×4 transformation matrices per arm
- Essential for task-space control
- Likely stored as `geometry_msgs/TransformStamped` or custom message

**Current converter:**
- ❌ Only handles joint states and joint commands
- ❌ No support for Cartesian poses

**Required:**
```python
# Add to model.py
CARTESIAN_POSE = "cartesian_pose"  # 4×4 transformation matrix or position + quaternion

# Add to episode.py
def pose_matrix(s: Stream, order: np.ndarray) -> np.ndarray:
    """Extract 4×4 transformation matrices from pose messages"""
    out = np.empty((len(order), 4, 4), dtype=np.float64)
    for row, i in enumerate(order):
        pose_msg = s.values[i]
        out[row] = extract_transform_matrix(pose_msg)
    return out
```

**Output format:**
```
observation.ee_pose_left: [4, 4] float32  # Left arm end-effector
observation.ee_pose_right: [4, 4] float32 # Right arm end-effector
```

---

### 2. **Gripper State/Action** 🔴 HIGH PRIORITY

**ABC-130k includes:**
- Gripper aperture: 0 (closed) to 1 (open)
- Continuous control value

**Current converter:**
- ❌ No gripper support
- Only handles joint positions

**Required:**
```python
# Add gripper to observation.state and action
# Could be part of joint state or separate topic

# Configuration
--gripper-topic /gripper/state        # For observation
--gripper-command-topic /gripper/cmd  # For action

# Output
observation.state: [12 joints + 2 grippers] = 14 dimensions
action: [12 joints + 2 grippers] = 14 dimensions
```

**Message types to support:**
- `control_msgs/GripperCommand`
- `sensor_msgs/JointState` (if gripper is part of it)
- Custom gripper messages

---

### 3. **Camera Calibration** 🟡 MEDIUM PRIORITY

**ABC-130k includes:**
- Camera intrinsics (focal length, principal point)
- Likely stored as `sensor_msgs/CameraInfo`

**Current converter:**
- ❌ No calibration extraction
- Only stores video frames

**Required:**
```python
# Add calibration extraction
--extract-calibration

# Store in metadata
meta/cameras.json:
{
  "observation.images.top": {
    "intrinsics": {
      "fx": 616.4, "fy": 616.4,
      "cx": 320.0, "cy": 240.0,
      "distortion": [k1, k2, p1, p2, k3]
    },
    "resolution": [640, 480]
  }
}
```

**Use case:** 
- 3D reconstruction
- Visual servoing
- Depth estimation
- Camera-aware policies

---

### 4. **Task Instructions (Language)** 🟡 MEDIUM PRIORITY

**ABC-130k includes:**
- Text-based task instructions per episode
- Example: "pick up the red cup and place it on the shelf"

**Current converter:**
- ✅ Has `--task` flag (but single task for all episodes)
- ❌ No per-episode task extraction from MCAP

**Required:**
```python
# Extract from MCAP metadata or dedicated topic
# Store in LeRobot's task column

# If in MCAP metadata:
--task-from-metadata

# If in a topic:
--task-topic /task/instruction

# Output: each episode can have different task
episode 0: "pick up red cup"
episode 1: "open drawer"
```

---

### 5. **Subtask Annotations** 🟢 LOW PRIORITY

**ABC-130k includes:**
- 42,980 episodes with subtask segment labels
- Stored in separate `annotation.mcap` files
- Example: "approach → grasp → lift → transport → place"

**Current converter:**
- ❌ No annotation support
- Single MCAP per episode

**Required:**
```python
# Support multiple MCAP files per episode
phys-ai-dataconverter recordings/*.mcap \
  --annotations annotations/*.mcap \
  -o dataset

# Store subtask labels per frame
data.parquet:
  - subtask: int64         # Subtask ID (0-N)
  - subtask_name: string   # "grasp", "lift", etc.
```

**Use case:**
- Hierarchical policies
- Subtask-conditioned training
- Curriculum learning

---

### 6. **Bimanual-Specific Features** 🟢 LOW PRIORITY

**ABC-130k structure:**
- 2 independent arms
- Separate state/action streams per arm

**Current converter:**
- ✅ Concatenates multiple action topics
- ❌ No semantic understanding of "left" vs "right" arm

**Potential enhancement:**
```python
# Explicit arm naming
--left-arm-joints j1_left,j2_left,...,j6_left
--right-arm-joints j1_right,j2_right,...,j6_right

# Output with structure
observation.state.left_arm: [6] float32
observation.state.right_arm: [6] float32
action.left_arm: [6] float32
action.right_arm: [6] float32
```

---

### 7. **Multiple Video Resolutions** 🟢 LOW PRIORITY

**ABC-130k variants:**
- RealSense: 640×480
- ZED-X: 1920×1200 (top), H.264 (wrists)

**Current converter:**
- ✅ Handles any resolution
- ❌ All cameras must have same resolution across episodes
- ❌ No resolution downsampling option

**Potential enhancement:**
```python
# Allow mixed resolutions
--allow-mixed-resolutions

# Or auto-resize
--target-resolution 640x480
--resize-method letterbox  # or crop, stretch
```

---

## 🎯 Priority Ranking for ABC-130k Support

### Must Have (Training Blockers)
1. **End-effector poses** - Many policies need Cartesian space
2. **Gripper state/action** - Can't train without gripper control

### Should Have (Training Quality)
3. **Camera calibration** - Improves 3D reasoning
4. **Per-episode task strings** - Better for multi-task learning

### Nice to Have (Advanced Features)
5. **Subtask annotations** - Hierarchical RL
6. **Bimanual structure** - Cleaner organization
7. **Resolution handling** - Convenience

---

## 🔧 Implementation Plan

### Phase 1: Core ABC Support (v0.3)
```python
# 1. End-effector poses
CARTESIAN_POSE = "cartesian_pose"
--ee-pose-topic /left/ee_pose --ee-pose-topic /right/ee_pose

# 2. Gripper support  
--gripper-state-topic /gripper/state
--gripper-command-topic /gripper/command

# Output additions:
observation.ee_pose: [2, 4, 4] float32  # 2 arms × 4×4 matrix
observation.gripper: [2] float32         # 2 grippers
action.ee_pose: [2, 4, 4] float32
action.gripper: [2] float32
```

### Phase 2: Metadata & Quality (v0.4)
```python
# 3. Camera calibration
--extract-calibration
# → meta/cameras.json

# 4. Per-episode tasks
--task-topic /task/instruction
# → Different task per episode in tasks.parquet
```

### Phase 3: Advanced Features (v0.5)
```python
# 5. Annotations
--annotations annotation_*.mcap
# → subtask columns in data

# 6. Resolution handling
--target-resolution 640x480
--resize-method letterbox
```

---

## 📋 Code Changes Required

### 1. Add Pose Support

**`model.py`:**
```python
CARTESIAN_POSE = "cartesian_pose"  # New stream kind

@dataclass(frozen=True)
class CartesianPose:
    position: tuple[float, float, float]  # xyz
    orientation: tuple[float, float, float, float]  # quaternion xyzw
    # Or: matrix: np.ndarray  # 4×4 transformation
```

**`readers/mcap_ros2.py`:**
```python
def parse_pose_message(msg):
    """Extract pose from geometry_msgs/PoseStamped"""
    return CartesianPose(
        position=(msg.position.x, msg.position.y, msg.position.z),
        orientation=(msg.orientation.x, msg.orientation.y, 
                    msg.orientation.z, msg.orientation.w)
    )
```

### 2. Add Gripper Support

**`cli.py`:**
```python
s.add_argument("--gripper-state-topic", action="append")
s.add_argument("--gripper-command-topic", action="append")
```

**`episode.py`:**
```python
def build(..., gripper_state_topics, gripper_command_topics):
    # Align gripper state/commands like joint state/commands
    gripper_state = align_gripper_state(...)
    gripper_action = align_gripper_commands(...)
    
    # Concatenate with joint state/action
    observation = np.concatenate([joint_state, gripper_state], axis=1)
    action = np.concatenate([joint_action, gripper_action], axis=1)
```

### 3. Camera Calibration

**`readers/mcap_ros2.py`:**
```python
def extract_camera_info(mcap_file, camera_topics):
    """Extract CameraInfo messages"""
    calibrations = {}
    for topic in camera_topics:
        # Find corresponding /camera_info topic
        info_topic = topic.replace("/image", "/camera_info")
        # Parse sensor_msgs/CameraInfo
        calibrations[topic] = parse_camera_info(...)
    return calibrations
```

**`writers/lerobot_v3.py`:**
```python
# Add to write()
(meta / "cameras.json").write_text(json.dumps(calibrations, indent=2))
```

---

## 💡 Example: Converting ABC-130k Style Data

**Current (works for joint-only data):**
```bash
phys-ai-dataconverter recordings/*.mcap -o dataset \
  --camera /top/image \
  --camera /wrist_left/image \
  --camera /wrist_right/image \
  --state-topic /joint_states \
  --action-topic /left/command \
  --action-topic /right/command
```

**Future (full ABC-130k support):**
```bash
phys-ai-dataconverter recordings/*.mcap -o dataset \
  --camera /top/image \
  --camera /wrist_left/image \
  --camera /wrist_right/image \
  --state-topic /joint_states \
  --action-topic /left/command \
  --action-topic /right/command \
  --ee-pose-topic /left/ee_pose \        # NEW
  --ee-pose-topic /right/ee_pose \       # NEW
  --gripper-state-topic /gripper/state \ # NEW
  --gripper-command-topic /gripper/cmd \ # NEW
  --extract-calibration \                 # NEW
  --task-topic /task/instruction          # NEW
```

---

## 🔍 Research Questions

To implement ABC-130k support, we need to answer:

1. **What are the actual topic names?**
   - Need to inspect an actual ABC-130k MCAP file
   - Use `mcap info episode.mcap` to list topics

2. **What message types are used?**
   - Standard ROS 2 messages or custom?
   - Need message definitions

3. **How is gripper encoded?**
   - Separate topic or part of joint state?
   - Continuous (0-1) or discrete (open/closed)?

4. **Where are task strings stored?**
   - In MCAP metadata?
   - In a dedicated topic?
   - External manifest file?

5. **Annotation format?**
   - What's in `annotation.mcap`?
   - Message types for subtask labels?

---

## 📊 Comparison: Current Support

| Feature | ABC-130k | Our Converter | Gap |
|---------|----------|---------------|-----|
| Input format | MCAP | ✅ | None |
| Multi-camera | 3 cameras | ✅ | None |
| Joint state | 12 joints | ✅ | None |
| Joint commands | Trajectories | ✅ | None |
| **EE poses** | 4×4 matrices | ❌ | **Need to add** |
| **Gripper** | 0-1 aperture | ❌ | **Need to add** |
| Calibration | Intrinsics | ❌ | Nice to have |
| Task strings | Per episode | ⚠️ | Partial (single task) |
| Annotations | Subtasks | ❌ | Nice to have |

---

## ✅ Actionable Next Steps

### Immediate (Understand ABC-130k)
1. Download one ABC-130k episode MCAP file
2. Run `mcap info episode.mcap` to see topic structure
3. Inspect message definitions
4. Document actual topic names and types

### Short-term (v0.3 - Core Support)
1. Implement end-effector pose extraction
2. Implement gripper state/action support
3. Test on ABC-130k episodes
4. Update documentation

### Medium-term (v0.4 - Quality)
1. Camera calibration extraction
2. Per-episode task strings
3. Resolution handling improvements

### Long-term (v0.5 - Advanced)
1. Subtask annotation support
2. Bimanual-aware organization
3. Multi-MCAP episode support

---

## 🎯 Key Takeaway

**ABC-130k is ~70% compatible** with our current converter:
- ✅ MCAP format, multi-camera, joint data work now
- ❌ Need end-effector poses & gripper support (critical)
- ⚠️ Camera calibration & per-episode tasks (nice to have)

**To make ABC-130k fully training-ready, focus on:**
1. **End-effector poses** (task-space control)
2. **Gripper state/action** (manipulation)

These two additions would unlock the full ABC-130k dataset! 🚀

---

## Sources

- [XDOF/ABC-130k on HuggingFace](https://huggingface.co/datasets/XDOF/ABC-130k)
- [ABC-130k at Kinetic Blocks](https://www.kineticblocks.com/open-data/abc-130k)
- [FiftyOne ABC-130k Documentation](https://docs.voxel51.com/dataset_zoo/datasets_hf/abc_130k.html)
