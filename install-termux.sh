#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
pkg update -y
pkg install -y nodejs python git clang cmake make rust libsndfile ffmpeg
npm install
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
echo
echo "Dependencies installed. Run: npm start"
echo "If PyTorch or llama-cpp-python wheels are unavailable on Android, see README for Debian/proot."
