#!/usr/bin/env bash
set -e
sudo apt-get install -y ffmpeg python3-venv python3-dev build-essential pkg-config libcairo2-dev libpango1.0-dev fonts-noto-core
HOME_DIR="$HOME/.cache/video-maker"
mkdir -p "$HOME_DIR"
python3 -m venv "$HOME_DIR/venv"
"$HOME_DIR/venv/bin/pip" install "manim>=0.18,<0.20" kokoro-onnx soundfile piper-tts
BASE=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -f "$HOME_DIR/$f" ] || { curl -L --fail -o "$HOME_DIR/$f.part" "$BASE/$f" && mv "$HOME_DIR/$f.part" "$HOME_DIR/$f"; }
done
echo "Ready."
