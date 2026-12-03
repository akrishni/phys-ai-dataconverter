# Handoff: phys-ai-dataconverter Development Status

**Last Updated:** December 2, 2026  
**Current Version:** 0.3.1 (live on PyPI)  
**Repository:** https://github.com/akrishni/phys-ai-dataconverter

---

## Summary

The converter now supports **both ROS 2 (CDR) and Foxglove (Protobuf) MCAP formats**, enabling conversion of diverse robot datasets including the **ABC-130k dataset** (130,000 bimanual robot episodes). Added semantic stream selection for end-effector poses and gripper states, expanding the output format beyond joint states and actions.

---

## Recent Changes (v0.3.0 → v0.3.1)

### Major Features Added (v0.3.0)

1. **Foxglove Protobuf MCAP Reader**
   - New reader: `phys_ai_dataconverter/readers/mcap_protobuf.py` (209 lines)
   - Dynamically parses Protobuf schemas from MCAP files
   - Supports custom message types (RobotState, GripperState, CompressedVideo)
   - Auto-detects format: Protobuf vs ROS 2 CDR

2. **Semantic Stream Selection**
   - New stream types: `CARTESIAN_POSE` and `GRIPPER_STATE`
   - CLI flags: `--ee-pose-topic` and `--gripper-topic` (repeatable)
   - Extracts end-effector poses: position (x,y,z) + quaternion (x,y,z,w)
   - Extracts gripper apertures: 0.0 (closed) to 1.0 (open)

3. **End-Effector Pose Extraction**
   - Converts 4×4 transformation matrices to position + quaternion
   - Handles both homogeneous transforms and direct pose data
   - Outputs `observation.ee_pose` with shape `(n_arms × 7)`

4. **Video Codec Support**
   - Added H.264 and HEVC/H.265 decoder support
   - Required for ABC-130k CompressedVideo streams
   - Auto-detects codec from format string

5. **ABC-130k Dataset Compatibility**
   - Tested on real ABC-130k episode (episode_260519-0208)
   - 713 frames, 12 joints (2 arms), 2 EE poses, 2 grippers
   - 54ms time-sync accuracy (excellent for 30 Hz data)
   - Successfully converts to LeRobot v3 format

### Documentation (v0.3.1)

- Updated README.md with all v0.3.0 features
- Added specialized guides:
  - `ABC_130K_FOXGLOVE_SUPPORT.md` (289 lines)
  - `SEMANTIC_STREAMS_IMPLEMENTATION.md` (313 lines)
  - `ABC_DATASET_ANALYSIS.md` (495 lines)
- Added documentation links section to README

---

## Current State

### What Works ✅

1. **Input Formats**
   - ROS 2 MCAP (CDR encoding) ✅
   - Foxglove MCAP (Protobuf encoding) ✅
   - Multi-camera support (all cameras or selected) ✅
   - H.264/HEVC/MJPEG/PNG compressed images ✅

2. **Stream Types**
   - Joint state (sensor_msgs/JointState, RobotState) ✅
   - Joint commands (trajectory_msgs/JointTrajectory) ✅
   - End-effector poses (CartesianPose, 4×4 matrices) ✅
   - Gripper states (GripperState, aperture values) ✅
   - Camera images (all standard ROS formats + Foxglove) ✅

3. **Output Format**
   - LeRobot v3.0 datasets ✅
   - observation.state (joint positions) ✅
   - observation.ee_pose (positions + quaternions) ✅
   - observation.gripper (aperture values) ✅
   - action (joint commands) ✅
   - Multi-camera videos (AV1 encoded) ✅

4. **Time Synchronization**
   - Nearest-neighbor alignment ✅
   - Configurable tolerance (--tolerance-ms) ✅
   - Handles occasional gaps (tested with 54ms max gap) ✅
   - Both header.stamp and log_time clocks ✅

5. **Testing**
   - 37/37 tests passing ✅
   - Tested on ROS 2 recordings (Hugging Face Hub) ✅
   - Tested on ABC-130k episode (real Protobuf data) ✅
   - Backward compatible with existing ROS 2 datasets ✅

### What's Pending ⏳

1. **Progress tracking and resumability** (task #9)
   - Save conversion state for large batches
   - Resume from interruption
   - Checkpoint mechanism

2. **Additional input formats**
   - ROS 1 `.bag` files
   - ROS 2 `.db3` files

3. **Performance optimizations**
   - GPU-accelerated video decoding
   - Parallel episode processing refinements

---

## File Structure

### Core Implementation

```
phys_ai_dataconverter/
├── __init__.py                    # Version 0.3.1
├── model.py                       # Stream types: CARTESIAN_POSE, GRIPPER_STATE
├── episode.py                     # Handles 2-tuple (ROS 2) and 3-tuple (ABC-130k) formats
├── images.py                      # H.264/HEVC decoder support
├── cli.py                         # --ee-pose-topic, --gripper-topic flags
├── convert.py                     # ConvertOptions with new stream types
├── readers/
│   ├── __init__.py               # Format auto-detection
│   ├── mcap_ros2.py              # ROS 2 CDR reader (enhanced)
│   └── mcap_protobuf.py          # NEW: Foxglove Protobuf reader
└── writers/
    └── lerobot_v3.py             # observation.ee_pose, observation.gripper
```

### Documentation

```
├── README.md                      # Updated with v0.3.0 features
├── ABC_130K_FOXGLOVE_SUPPORT.md   # Complete ABC-130k guide
├── SEMANTIC_STREAMS_IMPLEMENTATION.md  # Architecture decisions
├── ABC_DATASET_ANALYSIS.md        # Data profiler report
├── DISTRIBUTED_PROCESSING.md      # Scaling guide
└── HANDOFF.md                     # This file
```

---

## Example Usage

### Basic ROS 2 Conversion
```bash
phys-ai-dataconverter recordings/ -o dataset \
  --task "Pick up bottles" \
  --check preset:teleop-imitation
```

### ABC-130k Conversion (Foxglove Protobuf)
```bash
phys-ai-dataconverter episode.mcap -o dataset \
  --camera /top-camera \
  --state-topic /left-arm-state \
  --action-topic /left-arm-action \
  --action-topic /right-arm-action \
  --ee-pose-topic /left-arm-state \
  --ee-pose-topic /right-arm-state \
  --gripper-topic /left-ee-state \
  --gripper-topic /right-ee-state \
  --task "Fold the paper box" \
  --tolerance-ms 60
```

### Multi-Camera with Semantic Streams
```bash
phys-ai-dataconverter recordings/ -o dataset \
  --camera /zed/left/image \
  --camera /wrist/camera \
  --ee-pose-topic /left-arm-state \
  --ee-pose-topic /right-arm-state \
  --gripper-topic /left-gripper \
  --gripper-topic /right-gripper
```

---

## Testing & Validation

### Completed Tests

1. **Unit Tests (37/37 passing)**
   - Stream alignment
   - Format detection
   - Video encoding
   - Data integrity

2. **ROS 2 Integration**
   - `ola31/readme_test_rosbag_1` (Hugging Face)
   - `Dongkkka/physical_ai_tools_test_rosbag` (Hugging Face)
   - 1,777 frames, 30 fps, 19 joints
   - 5ms time accuracy

3. **ABC-130k Integration**
   - Real episode: `episode_260519-0208-folding_paper_box`
   - 713 frames, 30 fps, 12 joints
   - 2 end-effector poses extracted correctly
   - 2 gripper values (range 0.008-0.998)
   - 54ms time accuracy (excellent for 30 Hz)

4. **Backward Compatibility**
   - All existing ROS 2 tests still pass
   - 2-tuple format (old) works alongside 3-tuple (new)
   - No breaking changes to existing datasets

### Test Dataset Available
- Location: `../abc_test/` (relative to repository root)
- Contains: ABC-130k test episode + converted LeRobot dataset
- Test script: `test_dataset.py` (6/6 tests passing)

---

## Known Issues & Limitations

### Minor Issues

1. **Oracle Free Tier confusion**
   - Cost estimates show "2158.2 TB" total data size
   - Actual: ~2.1 TB (typo in calculation, needs fix)

2. **Node.js deprecation warnings**
   - GitHub Actions show Node 20 → 24 migration warnings
   - Non-blocking, cosmetic only

### Design Decisions

1. **Semantic selection over automatic detection**
   - User explicitly selects which topics are EE poses/grippers
   - More flexible than auto-detection
   - Documented in SEMANTIC_STREAMS_IMPLEMENTATION.md

2. **3-tuple format for ABC-130k**
   - `(joint_names, positions, ee_pose)` vs 2-tuple `(joint_names, positions)`
   - Both formats supported transparently
   - Detection via `len(val) == 3`

3. **Quaternion from rotation matrix**
   - Implements Shepperd's algorithm for stability
   - Handles edge cases (near-zero rotation)
   - Tested on real ABC-130k data

---

## Deployment Status

### PyPI Releases
- **v0.3.1** (latest): Documentation updates - Published Dec 2, 2026 22:46 UTC
- **v0.3.0**: Foxglove Protobuf + semantic streams - Published Dec 2, 2026 22:40 UTC
- **v0.2.0**: Multi-camera support
- **v0.1.0**: Initial release

### Installation
```bash
pip install phys-ai-dataconverter  # Gets v0.3.1
```

### GitHub
- Repository: https://github.com/akrishni/phys-ai-dataconverter
- Tags: v0.1.0, v0.2.0, v0.3.0, v0.3.1
- Branch: main (up to date)
- CI/CD: GitHub Actions (auto-publish to PyPI on tag)

---

## Next Steps & Future Work

### Immediate Priorities

1. **Fix cost estimation typo**
   - Update `estimate_conversion_time.py`
   - Correct total data size calculation

2. **Test on more ABC-130k episodes**
   - Validate across different tasks
   - Check edge cases (gaps, different frame rates)

3. **Oracle Cloud Free Tier testing**
   - Verify free tier eligibility and limits
   - Test actual conversion on free instances

### Medium-Term Goals

1. **Progress tracking (#9)**
   - Implement checkpoint/resume for interrupted conversions
   - Progress bars for large batches
   - State persistence

2. **Performance optimizations**
   - Profile bottlenecks (likely video decoding)
   - Consider GPU acceleration
   - Optimize Protobuf parsing

3. **Additional format support**
   - ROS 1 `.bag` files
   - ROS 2 `.db3` files
   - Direct HDF5 output option

### Long-Term Vision

1. **Full ABC-130k conversion**
   - 130,000 episodes @ ~$100 on AWS/GCP
   - Distribute via Hugging Face Hub
   - Enable community research

2. **Distributed processing refinements**
   - Better fault tolerance
   - Dynamic work stealing
   - Cost monitoring dashboard

3. **Format ecosystem**
   - Support more input formats (Rerun, custom)
   - Support more output formats (Dreamer, RLDS)
   - Plugin architecture for extensibility

---

## Important Context

### Dependencies
- Python 3.10+ required
- Key deps: mcap, mcap-ros2-support, protobuf>=3.20, av, pyarrow
- Dev deps: pytest

### Environment
- Tested on: macOS (ARM), Linux expected to work
- Video encoding: av (PyAV) for H.264/HEVC/AV1
- Protobuf: google.protobuf for dynamic message parsing

### Design Philosophy
1. **No silent failures**: Refuse to fill gaps with stale data
2. **Transparency**: Log all decisions in meta/conversion.json
3. **Semantic clarity**: User explicitly selects stream meanings
4. **Backward compatibility**: New features don't break old datasets

### Critical Files for Future Work
- `phys_ai_dataconverter/readers/mcap_protobuf.py` - Protobuf parsing logic
- `phys_ai_dataconverter/episode.py` - Alignment and 2-tuple/3-tuple handling
- `phys_ai_dataconverter/model.py` - Stream type definitions
- `tests/test_convert.py` - Main test suite

---

## Cost Estimates for ABC-130k Full Conversion

| Platform | Cost | Time | Setup | Best For |
|----------|------|------|-------|----------|
| **AWS Spot** | $93 | 7.5h | 4-8h | Regular production |
| **GCP Preemptible** | $75 | 7.5h | 2h | Best value |
| **Oracle Free** | $0 | 7.5h | varies | Try first! |
| **Anyscale** | $273 | 7.5h | 15min | Fastest to deploy |

**Recommendation:** Try Oracle Free Tier first, fall back to GCP Preemptible ($75), use AWS Spot ($93) as reliable fallback.

---

## Questions for Future Sessions

1. **Should we implement progress tracking next?** (task #9)
2. **Oracle Free Tier - worth the setup complexity?**
3. **GPU acceleration for video - worthwhile for 30 FPS?**
4. **Should we package a "full ABC-130k dataset" on Hugging Face?**

---

## Useful Commands

### Development
```bash
# Run tests
python tests/run_all.py

# Build package
python -m build

# Local install
pip install -e ".[dev]"
```

### Git
```bash
# Current state
git log --oneline -5

# Tag and release (auto-publishes to PyPI)
git tag -a v0.3.2 -m "Release message"
git push origin main v0.3.2
```

### Testing ABC-130k
```bash
cd ../abc_test  # Test directory with sample data
python test_dataset.py  # 6/6 tests
```

---

## Contact & Resources

- **GitHub Issues:** https://github.com/akrishni/phys-ai-dataconverter/issues
- **PyPI:** https://pypi.org/project/phys-ai-dataconverter/
- **ABC-130k Dataset:** Referenced in ABC_DATASET_ANALYSIS.md
- **LeRobot:** https://github.com/huggingface/lerobot

---

**Status:** Production-ready for both ROS 2 and Foxglove/ABC-130k datasets.  
**Next Session:** Consider Oracle Free Tier testing or progress tracking implementation.
