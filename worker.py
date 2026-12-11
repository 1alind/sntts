#!/usr/bin/env python3
"""Persistent Audar-TTS-V1-Flash GGUF + NeuCodec inference worker."""
import json, re, sys, traceback
import librosa, soundfile as sf, torch
from huggingface_hub import hf_hub_download
from llama_cpp import Llama
from neucodec import NeuCodec

MODEL_REPO = "audarai/Audar-TTS-V1-Flash"
MODEL_FILE = "Audar-TTS-V1-Flash-Q4_K_M.gguf"
OUT_SR, MAX_TOKENS = 24000, 2048
llm = codec = None

def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()

def load():
    global llm, codec
    emit({"type": "log", "message": "Downloading model weights if needed..."})
    model_path = hf_hub_download(MODEL_REPO, MODEL_FILE)
    emit({"type": "log", "message": "Loading GGUF model on CPU..."})
    llm = Llama(model_path=model_path, n_ctx=4096, n_gpu_layers=0, verbose=False)
    emit({"type": "log", "message": "Loading NeuCodec..."})
    codec = NeuCodec.from_pretrained("neuphonic/neucodec").eval()
    emit({"type": "ready"})

def run_job(job):
    text, ref_text = str(job["text"]).strip(), str(job["ref_text"]).strip()
    if not text or not ref_text: raise ValueError("النص وتفريغ العينة الصوتية مطلوبان.")
    ref_wav, _ = librosa.load(job["ref_path"], sr=16000, mono=True)
    duration = len(ref_wav) / 16000
    if duration < 4 or duration > 20: raise ValueError("يجب أن تكون العينة بين 4 و20 ثانية.")
    ref_tensor = torch.from_numpy(ref_wav.astype("float32"))[None, None, :]
    ref_codes = codec.encode_code(ref_tensor).squeeze().tolist()
    ref = "".join("<|speech_%d|>" % int(code) for code in ref_codes)
    prompt = ("user: Convert the text to speech:"
      "<|REF_TEXT_START|>" + ref_text + "<|REF_TEXT_END|>"
      "<|REF_SPEECH_START|>" + ref + "<|REF_SPEECH_END|>"
      "<|TARGET_TEXT_START|>" + text + "<|TARGET_TEXT_END|>"
      "\nassistant:<|TARGET_CODES_START|>")
    stop_token = llm.tokenize(b"<|TARGET_CODES_END|>", add_bos=False, special=True)[0]
    tokens = llm.tokenize(prompt.encode("utf-8"), add_bos=False, special=True)
    generated = []
    for token in llm.generate(tokens, temp=0.85, top_k=40, top_p=0.9, repeat_penalty=1.1):
        if token == stop_token or len(generated) >= MAX_TOKENS: break
        generated.append(token)
    decoded = "".join(llm.detokenize([token], special=True).decode("utf-8", "ignore") for token in generated)
    codes = [int(value) for value in re.findall(r"<\|speech_(\d+)\|>", decoded)]
    if not codes: raise RuntimeError("لم ينتج النموذج رموزاً صوتية. جرّب عينة أوضح ونصاً أقصر.")
    waveform = codec.decode_code(torch.tensor(codes)[None, None, :]).detach().cpu().numpy()[0, 0, :]
    sf.write(job["output_path"], waveform, OUT_SR)
    return {"seconds": round(len(waveform) / OUT_SR, 2)}

def main():
    try: load()
    except Exception as exc:
        emit({"type": "boot_error", "error": str(exc)})
        traceback.print_exc(file=sys.stderr)
        return
    for line in sys.stdin:
        try:
            job = json.loads(line)
            emit({"type": "result", "id": job["id"], "ok": True, **run_job(job)})
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            try: emit({"type": "result", "id": job.get("id"), "ok": False, "error": str(exc)})
            except Exception: pass

if __name__ == "__main__": main()
