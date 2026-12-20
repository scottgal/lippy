# Profile and occlusion pilot

This standalone CPU experiment tests whether a clip merits a second look. It does not decode speech, assign speakers or change the player. All test thresholds are exploratory.

## Inputs and reproduction

The [reference edit](https://x.com/gaudali/status/2133963730170118227/video/1) is a presentation with a box drawn over the footage. Its quoted words are unsuitable as ground truth. From a local 720×1280 copy, isolate the upper panel, exclude text and inset, and approximate normal speed from the displayed 0.5× label. The box, compression, reflections and missing pixels remain.

Use the project Python environment and place the following research models under models/profile. Review the original model terms before use. No weights are committed.

| Local name | Source |
|---|---|
| yn.onnx | [OpenCV YuNet 2023mar](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) |
| head.onnx | [DEIMv2 HGNetV2 N Wholebody49](https://github.com/PINTO0309/High-Angle_Robust_Fast_Head_Pose_Estimation/releases/download/weights/deimv2_hgnetv2_n_wholebody49_boxes_only.onnx) |
| pose.onnx | hfhpe_vitt_ypr_kappa_1x3x64x64.onnx from [HFHPE ViT-T joint archive](https://github.com/PINTO0309/High-Angle_Robust_Fast_Head_Pose_Estimation/releases/download/weights/vitt_distill_064_ypr_unified_v19_r180_lr2e4.tar.gz) |
| marks.onnx | [HRFFA HG0 96](https://github.com/PINTO0309/High-Angle_Robust_Fast_Head_Pose_Estimation/releases/download/weights/hrffa_hg0_ibug68_1x3x96x96.onnx) |

```sh
ffmpeg -i edit.mp4 -vf "crop=720:508:0:106,setpts=PTS/2,fps=25" -an -crf 14 upper.mp4
.venv/bin/python scripts/profile_trial.py upper.mp4
.venv/bin/python scripts/profile_trial.py --stride 5 data/samples/video/{roman-000,canada-002,starmer-004}.mp4
.venv/bin/python scripts/profile_trial.py --stride 5 --block 385 183 185 82 data/samples/video/roman-000.mp4
```

Each line of output records a clip and its frame observations. The default limit is 250 source frames. The mask coordinates apply only to the local 960×540 Roman excerpt. The detector reports the largest head for diagnostics, leaving all multi-head frames unresolved. Its mouth score is the highest class-19 score inside that head box. A score of 0.4 is a trial cutoff, with no probabilistic interpretation.

## Results

| Clip | Frames sampled | YuNet detected a face | Head detected | Mouth score ≥ 0.4 | Frontal candidates |
|---|---:|---:|---:|---:|---:|
| Upper panel | 250 | 246 | 240 | 136 | 2 |
| Roman | 46 | 46 | 46 | 46 | 46 |
| Roman with black rectangle | 46 | 46 | 46 | 0 | 0 |
| Canada, two masked people | 50 | 50 | 50 | 0 | 0 |
| Chequers, two people | 50 | 50 | 50 | 50 | 0 |

On the upper panel, 221 of 240 head detections had estimated absolute yaw ≥60°. The preliminary rule assigned 124 frames to profile review, 101 to uncertain mouth visibility, 23 unresolved and two to frontal review. Those two occurred at frames 158 and 193 in the turn. Neither had a consecutive frontal neighbour. The same covered Roman mouth received at least 15 of 20 visible lip labels from HRFFA in nine frames. Require independent checks and temporal consistency.

The initial full comparison took 29.3 seconds for 10 seconds of footage on the local Mac during concurrent testing. For an interactive prototype, sample pose at 5 Hz when the standard reader struggles. Clear captions immediately on lost visibility and reacquire a consistent track before decoding. Evaluate on labelled time spans, unseen speakers and unrelated clips before selecting thresholds. Check false words per hidden minute, abstention, WER on visible speech and wall time. Never treat detector coverage as transcription accuracy.

[Profile lip reading](https://www.bmva-archive.org.uk/bmvc/2017/papers/paper155/paper155.pdf) supports testing a recogniser trained on multiple angles. [LUVLi](https://openaccess.thecvf.com/content_CVPR_2020/papers/Kumar_LUVLi_Face_Alignment_Estimating_Landmarks_Location_Uncertainty_and_Visibility_Likelihood_CVPR_2020_paper.pdf) distinguishes self-occlusion from external occlusion. The [HFHPE](https://github.com/PINTO0309/High-Angle_Robust_Fast_Head_Pose_Estimation) and [HRFFA](https://github.com/PINTO0309/High-Angle_Robust_Fast_FaceAlignment) model authors flag training and evaluation overlap. Their benchmark tables cannot establish reliability on new footage.

## Adaptive player check

The 0.2.0 player samples every fifth frame at 25 fps, including on clear clips. It requires six consecutive acceptable samples before passing a stretch to Auto-AVSR. The enlarged mouth is for inspection only. These are development checks on silent H.264 clips re-encoded at CRF 14, separate from the frame-level pilot above.

| Clip | Observations | Frames passed to decoder (end exclusive) | Words returned |
|---|---:|---|---:|
| Upper panel | 50 | None | 0 |
| Roman | 48 | 0–240 | 28 |
| Roman covered throughout | 48 | None | 0 |
| Roman covered from 3 to 6 seconds | 48 | 0–75 and 150–240 | 20 |

The clear clip retained the baseline words, timing, alternatives and strengths. The upper panel had 21 side views, 21 unclear mouths, six uncertain poses and two missed tracks. No transcript was recovered. This trial tests abstention and timing only. It cannot establish accuracy on other recordings.

Run `.venv/bin/python scripts/check_visibility.py` with the Roman fixture and player models installed to repeat the three controls. Temporary clips are deleted after the run.
