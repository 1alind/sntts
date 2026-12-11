#!/usr/bin/env python3
"""Local-first Arabic TTS server for Termux and desktop Python."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import threading
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "data" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
HOST = os.environ.get("SNTTS_HOST", "127.0.0.1")
PORT = int(os.environ.get("SNTTS_PORT", "8787"))
CUSTOM_COMMAND = os.environ.get("SNTTS_COMMAND", "").strip()
LOCK = threading.Lock()
MAX_BODY = 1_000_000


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):
        print("[sntts] " + (fmt % args))

    def send_json(self, status, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/status":
            engine = "custom" if CUSTOM_COMMAND else ("espeak-ng" if shutil.which("espeak-ng") else "unavailable")
            self.send_json(200, {
                "ok": True,
                "engine": engine,
                "custom_engine_configured": bool(CUSTOM_COMMAND),
                "espeak_available": bool(shutil.which("espeak-ng")),
                "output_count": len(list(OUTPUT_DIR.glob("*.wav"))),
                "host": HOST,
                "port": PORT,
            })
            return
        if path.startswith("/outputs/"):
            name = Path(path.removeprefix("/outputs/")).name
            target = OUTPUT_DIR / name
            if not name.endswith(".wav") or not target.is_file():
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(target.stat().st_size))
            self.send_header("Content-Disposition", f'inline; filename="{name}"')
            self.end_headers()
            with target.open("rb") as audio:
                shutil.copyfileobj(audio, self.wfile)
            return
        if path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/api/tts":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY:
                self.send_json(413, {"ok": False, "error": "حجم الطلب غير صالح."})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            text = str(payload.get("text", "")).strip()
            if not text:
                self.send_json(400, {"ok": False, "error": "اكتب النص أولاً."})
                return
            if len(text) > 12000:
                self.send_json(400, {"ok": False, "error": "الحد الأقصى 12000 حرف."})
                return
            speed = max(80, min(240, int(payload.get("speed", 145))))
            pitch = max(0, min(99, int(payload.get("pitch", 38))))
            emotion = str(payload.get("emotion", "neutral"))[:32]
            voice = str(payload.get("voice", "ar"))[:64]
        except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"ok": False, "error": "بيانات الطلب غير صحيحة."})
            return

        job_id = uuid.uuid4().hex
        text_path = OUTPUT_DIR / f"{job_id}.txt"
        output_path = OUTPUT_DIR / f"{job_id}.wav"
        text_path.write_text(text, encoding="utf-8")
        try:
            with LOCK:
                if CUSTOM_COMMAND:
                    values = {
                        "text_file": str(text_path),
                        "output_file": str(output_path),
                        "voice": voice,
                        "speed": str(speed),
                        "pitch": str(pitch),
                        "emotion": emotion,
                    }
                    command = [part.format(**values) for part in shlex.split(CUSTOM_COMMAND)]
                    if not command:
                        raise RuntimeError("SNTTS_COMMAND is empty.")
                    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=600)
                    if result.returncode != 0:
                        detail = (result.stderr or result.stdout or "Model command failed.")[-1200:]
                        raise RuntimeError(detail)
                    engine = "custom"
                else:
                    executable = shutil.which("espeak-ng")
                    if not executable:
                        raise RuntimeError("لم يتم العثور على محرك صوت. ثبّت espeak-ng أو اضبط SNTTS_COMMAND.")
                    result = subprocess.run(
                        [executable, "-v", voice or "ar", "-s", str(speed), "-p", str(pitch),
                         "-w", str(output_path), text],
                        capture_output=True, text=True, timeout=180
                    )
                    if result.returncode != 0:
                        detail = (result.stderr or result.stdout or "eSpeak NG failed.")[-1200:]
                        raise RuntimeError(detail)
                    engine = "espeak-ng"
            if not output_path.is_file() or output_path.stat().st_size < 44:
                raise RuntimeError("محرك الصوت لم ينشئ ملف WAV صالحاً.")
            self.send_json(200, {
                "ok": True,
                "audio_url": f"/outputs/{output_path.name}",
                "filename": output_path.name,
                "engine": engine,
                "bytes": output_path.stat().st_size,
            })
        except subprocess.TimeoutExpired:
            output_path.unlink(missing_ok=True)
            self.send_json(504, {"ok": False, "error": "انتهت مهلة توليد الصوت."})
        except Exception as exc:
            output_path.unlink(missing_ok=True)
            self.send_json(500, {"ok": False, "error": str(exc)})
        finally:
            text_path.unlink(missing_ok=True)


if __name__ == "__main__":
    print(f"SNTTS local server: http://{HOST}:{PORT}")
    print(f"Engine: {'custom command' if CUSTOM_COMMAND else ('eSpeak NG' if shutil.which('espeak-ng') else 'not installed')}")
    ThreadingHTTPServer((HOST, PORT), AppHandler).serve_forever()
