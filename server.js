const express = require("express");
const multer = require("multer");
const path = require("path");
const fs = require("fs");
const { spawn } = require("child_process");
const readline = require("readline");
const crypto = require("crypto");

const ROOT = __dirname, DATA = path.join(ROOT, "data");
const UPLOADS = path.join(DATA, "references"), OUTPUTS = path.join(DATA, "outputs");
for (const dir of [UPLOADS, OUTPUTS]) fs.mkdirSync(dir, { recursive: true });
const app = express(), PORT = Number(process.env.PORT || 8787);
const HOST = process.env.HOST || "127.0.0.1", PYTHON = process.env.PYTHON || "python3";
app.use(express.json({ limit: "1mb" }));
app.use("/outputs", express.static(OUTPUTS, { fallthrough: false, setHeaders(res) { res.setHeader("Content-Type", "audio/wav"); } }));
app.use(express.static(path.join(ROOT, "public")));
const upload = multer({ dest: UPLOADS, limits: { fileSize: 25 * 1024 * 1024 },
  fileFilter(_req, file, cb) { if (path.extname(file.originalname).toLowerCase() !== ".wav") return cb(new Error("ارفع عينة بصيغة WAV.")); cb(null, true); }
});
let worker = null, workerReady = false, workerError = "";
const pending = new Map();
function startWorker() {
  if (worker) return;
  worker = spawn(PYTHON, [path.join(ROOT, "worker.py")], { cwd: ROOT,
    env: { ...process.env, HF_HOME: process.env.HF_HOME || path.join(DATA, "huggingface") }, stdio: ["pipe", "pipe", "pipe"] });
  const lines = readline.createInterface({ input: worker.stdout });
  lines.on("line", line => {
    let msg; try { msg = JSON.parse(line); } catch { console.error("[worker]", line); return; }
    if (msg.type === "ready") { workerReady = true; workerError = ""; console.log("[worker] model ready"); return; }
    if (msg.type === "boot_error") { workerError = msg.error || "تعذر تحميل النموذج"; console.error(workerError); return; }
    const job = pending.get(msg.id); if (!job) return;
    pending.delete(msg.id); clearTimeout(job.timer);
    if (msg.ok) job.resolve(msg); else job.reject(new Error(msg.error || "فشل توليد الصوت"));
  });
  worker.stderr.on("data", data => console.error("[model]", data.toString().trim()));
  worker.on("exit", code => {
    worker = null; workerReady = false;
    for (const [id, job] of pending) { clearTimeout(job.timer); job.reject(new Error("توقف عامل النموذج. راجع سجل Termux.")); pending.delete(id); }
    console.error("[worker] exited", code);
  });
}
function synthesize(payload) {
  return new Promise((resolve, reject) => {
    if (!worker || !workerReady) return reject(new Error(workerError || "النموذج ما زال يُحمّل. انتظر اكتمال التحميل."));
    const id = crypto.randomUUID(), timer = setTimeout(() => { pending.delete(id); reject(new Error("انتهت مهلة التوليد بعد 15 دقيقة.")); }, 900000);
    pending.set(id, { resolve, reject, timer });
    worker.stdin.write(JSON.stringify({ ...payload, id }) + "\n", err => {
      if (err) { clearTimeout(timer); pending.delete(id); reject(err); }
    });
  });
}
app.get("/api/status", (_req, res) => res.json({ ok: true, app: "SNTTS Node.js",
  engine: "Audar-TTS-V1-Flash GGUF + NeuCodec", worker_running: !!worker, model_ready: workerReady, error: workerError || null }));
app.post("/api/tts", upload.single("reference"), async (req, res) => {
  const referencePath = req.file?.path;
  try {
    const text = String(req.body.text || "").trim(), refText = String(req.body.ref_text || "").trim();
    if (!text) return res.status(400).json({ ok: false, error: "اكتب النص أولاً." });
    if (text.length > 6000) return res.status(400).json({ ok: false, error: "الحد الأقصى 6000 حرف لكل عملية." });
    if (!referencePath) return res.status(400).json({ ok: false, error: "ارفع عينة WAV لصوت رجولي تملك حق استخدامه، مدتها 5 إلى 15 ثانية." });
    if (!refText) return res.status(400).json({ ok: false, error: "اكتب تفريغ الكلام الموجود في العينة الصوتية." });
    const output = path.join(OUTPUTS, crypto.randomUUID() + ".wav");
    const result = await synthesize({ text, ref_text: refText, ref_path: referencePath, output_path: output });
    res.json({ ok: true, audio_url: "/outputs/" + path.basename(output), filename: path.basename(output), seconds: result.seconds, sample_rate: 24000 });
  } catch (err) { res.status(500).json({ ok: false, error: err.message }); }
  finally { if (referencePath) fs.promises.unlink(referencePath).catch(() => {}); }
});
app.use((err, _req, res, _next) => res.status(400).json({ ok: false, error: err.message || "طلب غير صالح." }));
startWorker();
const server = app.listen(PORT, HOST, () => console.log("SNTTS at http://" + HOST + ":" + PORT));
function shutdown() { server.close(); if (worker) worker.kill("SIGTERM"); }
process.on("SIGINT", shutdown); process.on("SIGTERM", shutdown);
