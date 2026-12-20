#!/bin/bash
# Run from the project root or from the standalone player's data directory.
set -euo pipefail
mkdir -p models/profile
cd models/profile
base=https://github.com/PINTO0309/High-Angle_Robust_Fast_Head_Pose_Estimation/releases/download/weights
fetch_profile() {
    local name=$1 hash=$2 url=$3
    if [[ -f "$name" ]] && echo "$hash  $name" | shasum -a 256 --status -c; then return; fi
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 --speed-limit 1024 --speed-time 90 "$url" -o "$name.part"
    echo "$hash  $name.part" | shasum -a 256 -c >&2
    mv "$name.part" "$name"
}
fetch_profile head.onnx 436adf904fbc53809b17ca792629c9fa6f1ea79009517ba4447bcb1f3c64232f "$base/deimv2_hgnetv2_n_wholebody49_boxes_only.onnx"
fetch_profile marks.onnx 5c09213ce5a3422c6f14814f56157b05cc0ecf1cd063749685c2d58744dd8e92 "$base/hrffa_hg0_ibug68_1x3x96x96.onnx"
pose=fbc02a662d0ca38b5e008cd24ce1fc4aeef82b4e649f5fc12842c798107962a1
if [[ ! -f pose.onnx ]] || ! echo "$pose  pose.onnx" | shasum -a 256 --status -c; then
    package=vitt_distill_064_ypr_unified_v19_r180_lr2e4
    fetch_profile pose.tgz c25b84e1d2890ad92279d716dc55854f74b1084148454a176383ed441b11b2a3 "$base/$package.tar.gz"
    tar -xOf pose.tgz "$package/hfhpe_vitt_ypr_kappa_1x3x64x64.onnx" >pose.onnx.part
    echo "$pose  pose.onnx.part" | shasum -a 256 -c >&2
    mv pose.onnx.part pose.onnx
    rm pose.tgz
fi
fetch_profile face.onnx 2b0e941e6f16cc048c20aee0c8e31f569118f65d702914540f7bfdc14048d78a https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec_int8.onnx
