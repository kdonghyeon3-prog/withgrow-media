#!/bin/sh
# 새 컨테이너에서 릴스 편집 준비 (한 번만): sh scripts/setup_edit.sh
# 잡음 줄이는 모델은 저장소에 안 넣어서(.gitignore) 새로 받아야 함. scipy 는 "dry"(울림 줄이기)에만 필요.
set -e
cd "$(dirname "$0")/.."
mkdir -p assets/audio
[ -s assets/audio/rnnoise-cb.rnnn ] || curl -sSfL -o assets/audio/rnnoise-cb.rnnn https://raw.githubusercontent.com/richardpl/arnndn-models/master/cb.rnnn
python3 -c 'import scipy, numpy, PIL' 2>/dev/null || pip install -q scipy numpy pillow
command -v ffmpeg >/dev/null || { echo 'ffmpeg 가 없음'; exit 1; }
echo '편집 준비 끝'
