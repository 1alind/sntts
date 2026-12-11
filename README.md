# SNTTS
A Node.js local web app for Arabic expressive text-to-speech using **Audar-TTS-V1-Flash GGUF Q4_K_M + NeuCodec**.

## Architecture
- Node.js + Express serves the RTL web app and local HTTP API.
- A persistent Python worker loads Audar Flash GGUF and NeuCodec once, then handles synthesis jobs.
- Model weights download from Hugging Face on first run and are cached under `data/huggingface`.
- Audio outputs stay in `data/outputs`; uploaded reference samples are temporary and deleted after each request.

The Node.js server is the application/server layer. The official Audar GGUF inference example uses llama-cpp-python and NeuCodec/PyTorch for speech-codec encoding/decoding, so the model worker remains Python. This avoids replacing the actual model with a different TTS engine.

## Requirements
- Node.js 20+
- Python 3.10+
- A supported Linux environment for PyTorch, llama-cpp-python, and NeuCodec
- Internet for the first model download; later synthesis can run offline
- Enough free RAM and storage for the model and codec

## Install on Termux
Run:
```bash
bash install-termux.sh
npm start
```
Open `http://127.0.0.1:8787`.

**Android note:** PyTorch and llama-cpp-python do not provide reliable pip wheels for every Android/Termux environment. If their installation fails, use a Debian userspace with proot-distro, install Node.js and Python inside Debian, then run the same app there. The app itself remains Node.js. Do not assume model inference works until the worker reports ready.

## Voice input
Upload a clean WAV voice reference (about 5–15 seconds) and enter its exact transcript. The model uses zero-shot reference conditioning. Use a voice you own or have permission to use. The model output is 24 kHz WAV.

## Expression tags
Insert supported inline tags in the text: `[whispers]`, `[excited]`, `[laughs]`, `[curious]`, `[sighs]`, `[exhales]`, `[sarcastic]`, `[mischievously]`.

## Run
```bash
npm start
```
Environment:
- `HOST` default `127.0.0.1`
- `PORT` default `8787`
- `PYTHON` default `python`

Avoid binding to `0.0.0.0` on untrusted networks. This app has no authentication.

## API
- `GET /api/status`
- `POST /api/tts` multipart fields: `text`, `ref_text`, `reference` (WAV file)
- Generated audio: `/outputs/<filename>.wav`
