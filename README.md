# SNTTS

A local-first Arabic text-to-speech web app designed to run on Android through Termux.

## What is included

- Responsive Arabic RTL interface.
- Local HTTP server and audio generation API.
- Offline eSpeak NG fallback for a basic Arabic voice.
- Pluggable SNTTS/model command adapter for a higher-quality voice engine.
- WAV output saved locally in `data/outputs/`.

> The fallback voice is for testing the complete pipeline. It is not a neural, expressive voice. A suitable Arabic SNTTS model/runner must be installed and configured for natural, deep, expressive narration.

## Run on Android (Termux)

```bash
pkg update -y
pkg install python espeak-ng -y
git clone https://github.com/1alind/sntts.git
cd sntts
python server.py
```

Open **http://127.0.0.1:8787** in your phone browser.

To access it from another device on the same Wi-Fi:

```bash
SNTTS_HOST=0.0.0.0 python server.py
```

Then open `http://PHONE_IP:8787` on the other device. Only expose this server on a trusted network.

## Configure an SNTTS-compatible runner

Set `SNTTS_COMMAND` to a command whose arguments can contain these placeholders:

- `{text_file}` - UTF-8 file containing the Arabic input.
- `{output_file}` - destination WAV path.
- `{voice}`, `{speed}`, `{pitch}`, `{emotion}`.

Example shape (replace this with the actual command supported by your installed model):

```bash
export SNTTS_COMMAND='python inference.py --input {text_file} --output {output_file}'
python server.py
```

The runner must create a WAV file at `{output_file}`. If no command is configured, the server uses eSpeak NG when available.

## API

- `GET /api/status` - server and engine status.
- `POST /api/tts` - JSON body: `{"text":"مرحبا","voice":"ar","speed":145,"pitch":38,"emotion":"neutral"}`.
- `GET /outputs/<filename>` - generated WAV.

This is a local application. It does not send text or audio to a cloud service.
