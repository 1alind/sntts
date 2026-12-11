#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
proot-distro login debian -- bash -lc '
set -e
apt update
apt install -y ca-certificates curl build-essential cmake python3 python3-venv python3-dev ffmpeg libsndfile1 pkg-config
curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
apt install -y nodejs
cd /root/sntts
npm install
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
CMAKE_BUILD_PARALLEL_LEVEL=2 CMAKE_ARGS="-DGGML_NATIVE=OFF -DGGML_OPENMP=OFF" python -m pip install -r requirements.txt
'
echo
echo "Setup finished. Start the app with:"
echo "proot-distro login debian -- bash -lc 'cd /root/sntts && . .venv/bin/activate && PYTHON=python node server.js'"
