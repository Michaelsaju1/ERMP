// ERMP frontend: push-to-talk capture, /pipeline POST, render results.

const PANELS = {
  marine: {
    btn: document.getElementById("marine-btn"),
    source: document.getElementById("marine-source"),
    target: document.getElementById("marine-target"),
    conf: document.getElementById("marine-conf"),
  },
  civilian: {
    btn: document.getElementById("civilian-btn"),
    source: document.getElementById("civilian-source"),
    target: document.getElementById("civilian-target"),
    conf: document.getElementById("civilian-conf"),
  },
};

const player = document.getElementById("player");
const statusEl = document.getElementById("status");
const glossaryToggle = document.getElementById("glossary-toggle");

let mediaStream = null;
let mediaRecorder = null;
let chunks = [];
let activePanel = null;
let recordingStartedAt = 0;

async function ensureStream() {
  if (mediaStream) return mediaStream;
  mediaStream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      channelCount: 1,
    },
  });
  return mediaStream;
}

function pickMimeType() {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ];
  for (const c of candidates) {
    if (window.MediaRecorder && MediaRecorder.isTypeSupported(c)) return c;
  }
  return "";
}

async function startRecording(panelName) {
  if (activePanel) return;
  activePanel = panelName;
  PANELS[panelName].btn.classList.add("recording");
  try {
    const stream = await ensureStream();
    const mimeType = pickMimeType();
    mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    chunks = [];
    mediaRecorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) chunks.push(e.data);
    };
    mediaRecorder.start();
    recordingStartedAt = performance.now();
  } catch (err) {
    PANELS[panelName].btn.classList.remove("recording");
    activePanel = null;
    statusEl.textContent = "Mic error: " + err.message;
  }
}

async function stopRecording() {
  if (!activePanel || !mediaRecorder) return;
  const panelName = activePanel;
  const panel = PANELS[panelName];
  const elapsed = performance.now() - recordingStartedAt;

  await new Promise((resolve) => {
    mediaRecorder.onstop = resolve;
    try { mediaRecorder.stop(); } catch (_e) { resolve(); }
  });
  panel.btn.classList.remove("recording");
  activePanel = null;

  if (elapsed < 250) {
    statusEl.textContent = "Hold longer to record.";
    return;
  }

  const blob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
  if (blob.size < 1500) {
    panel.source.textContent = "(too quiet — try again)";
    return;
  }
  await sendAudio(blob, panelName);
}

async function sendAudio(blob, panelName) {
  const panel = PANELS[panelName];
  const btn = panel.btn;
  const srcLang = btn.dataset.src;
  const tgtLang = btn.dataset.tgt;

  panel.source.textContent = "…";
  panel.target.textContent = "…";
  panel.conf.className = "confidence-fill";
  statusEl.textContent = "Translating…";

  const fd = new FormData();
  fd.append("audio", blob, "recording.webm");
  fd.append("src_lang", srcLang);
  fd.append("tgt_lang", tgtLang);
  fd.append("use_glossary", glossaryToggle.checked ? "true" : "false");

  try {
    const t0 = performance.now();
    const res = await fetch("/pipeline", { method: "POST", body: fd });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const elapsed = ((performance.now() - t0) / 1000).toFixed(1);

    panel.source.textContent = data.transcript || "(nothing detected)";
    panel.target.textContent = data.translation || "—";
    panel.conf.className = `confidence-fill ${data.confidence}`;

    const hits = (data.glossary_hits || []).length;
    statusEl.textContent =
      `Done in ${elapsed}s` +
      (hits ? ` · ${hits} glossary override${hits === 1 ? "" : "s"}` : "");

    if (data.audio_b64) {
      player.src = `data:audio/wav;base64,${data.audio_b64}`;
      try { await player.play(); } catch (_e) {}
    }
  } catch (err) {
    panel.target.textContent = "(error)";
    statusEl.textContent = "Error: " + err.message;
  }
}

function wireButton(panelName) {
  const btn = PANELS[panelName].btn;
  btn.addEventListener("mousedown", (e) => {
    e.preventDefault();
    startRecording(panelName);
  });
  btn.addEventListener("mouseup", () => stopRecording());
  btn.addEventListener("mouseleave", () => {
    if (activePanel === panelName) stopRecording();
  });
  btn.addEventListener("touchstart", (e) => {
    e.preventDefault();
    startRecording(panelName);
  });
  btn.addEventListener("touchend", (e) => {
    e.preventDefault();
    stopRecording();
  });
}
wireButton("marine");
wireButton("civilian");

document.addEventListener("keydown", (e) => {
  if (e.repeat) return;
  if (e.code === "Space") {
    e.preventDefault();
    startRecording(e.shiftKey ? "civilian" : "marine");
  }
});
document.addEventListener("keyup", (e) => {
  if (e.code === "Space") {
    e.preventDefault();
    stopRecording();
  }
});

// Poll /health until models are loaded.
async function pollHealth() {
  try {
    const r = await fetch("/health");
    const d = await r.json();
    if (d.ready) {
      statusEl.textContent = `Ready · ${d.device.toUpperCase()}`;
      return;
    }
  } catch (_e) {}
  setTimeout(pollHealth, 1500);
}
pollHealth();
