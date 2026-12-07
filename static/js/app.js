const $ = (id) => document.getElementById(id);
const KEYS = ["ollama_url","ollama_model","language","tts_engine","voice","caption_theme","font_family","font_size","text_color",
  "box_color","box_opacity","border_color","border_width","corner_radius","animation","transition",
  "transition_duration","yt_privacy","yt_schedule"];
let CFG = null, busy = false;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function api(url, opts) {
  const r = await fetch(url, opts);
  let data = {};
  try { data = await r.json(); } catch (e) {}
  if (!r.ok) throw new Error(data.error || `Request failed (${r.status})`);
  return data;
}

/* ---------- state / theme ---------- */
const HUD = {
  idle: "Idle - enter a topic to begin", processing: "Processing - building your Short...",
  success: "Success - your Short is ready", error: "Error - see the log for details",
};
function setState(s) { document.body.dataset.state = s; $("hudLabel").textContent = HUD[s]; }
function setError() { document.body.classList.add("error"); setState("error"); }
function clearError() { document.body.classList.remove("error"); }   // any successful action
function okAction() { clearError(); if (!busy) setState("idle"); }

/* ---------- log ---------- */
function addLog(l) {
  const term = $("term");
  if (term.querySelector(".dim")) term.innerHTML = "";
  const line = document.createElement("div");
  const t = document.createElement("span"); t.className = "t"; t.textContent = `[${l.t}] `;
  const m = document.createElement("span"); m.className = l.level; m.textContent = l.msg;
  line.append(t, m); term.appendChild(line); term.scrollTop = term.scrollHeight;
}
function localLog(msg, level = "info") {
  addLog({ t: new Date().toTimeString().slice(0, 8), level, msg });
}

/* ---------- settings ---------- */
function gather() {
  const s = {};
  KEYS.forEach((k) => { const el = $(k); s[k] = el.type === "number" || el.type === "range" ? Number(el.value) : el.value; });
  s.upload_youtube = $("upload_youtube").checked;
  s.yt_schedule = $("yt_schedule").value ? new Date($("yt_schedule").value).toISOString() : "";
  return s;
}
function save() {
  const s = gather(); s._v = 2; s.yt_schedule = $("yt_schedule").value; s.upload_youtube = $("upload_youtube").checked;
  localStorage.setItem("shortsForge", JSON.stringify(s));
}
function applyTheme(name) {
  const t = CFG.themes[name]; if (!t) return;
  ["text_color", "box_color", "border_color", "corner_radius"].forEach((k) => ($(k).value = t[k]));
}
function preview() {
  const p = $("capPreview"), hex = $("box_color").value;
  const rgb = [1, 3, 5].map((i) => parseInt(hex.substr(i, 2), 16)).join(",");
  p.style.fontFamily = `"${$("font_family").value}", sans-serif`;
  p.style.fontSize = Math.max(12, Number($("font_size").value) / 3.2) + "px";
  p.style.color = $("text_color").value;
  p.style.background = `rgba(${rgb},${$("box_opacity").value})`;
  p.style.border = `${Number($("border_width").value) / 2}px solid ${$("border_color").value}`;
  p.style.borderRadius = Number($("corner_radius").value) / 2 + "px";
}
function fillSelect(id, obj, labelFn) {
  $(id).innerHTML = "";
  (Array.isArray(obj) ? obj.map((x) => [x, x]) : Object.entries(obj)).forEach(([k, v]) => {
    const o = document.createElement("option"); o.value = k; o.textContent = labelFn ? labelFn(v) : v; $(id).appendChild(o);
  });
}
async function loadVoices(keep) {
  const r = await api("/api/voices?engine=" + $("tts_engine").value + "&lang=" + $("language").value);
  $("voice").innerHTML = "";
  if (!r.voices.length) {
    const o = document.createElement("option"); o.value = ""; o.textContent = r.error ? "No voices (see log)" : "Default voice"; $("voice").appendChild(o);
    if (r.error) localLog(r.error, "warn");
  }
  r.voices.forEach((v) => { const o = document.createElement("option"); o.value = v.id; o.textContent = v.name; $("voice").appendChild(o); });
  if (keep) $("voice").value = keep;
}

/* ---------- health pills ---------- */
async function health() {
  try {
    const h = await api("/api/health?ollama_url=" + encodeURIComponent($("ollama_url").value));
    const items = [["FFmpeg", h.ffmpeg], ["Ollama", h.ollama], ["Pixabay key", h.pixabay_key],
      ["Piper", h.piper], ["YouTube config", h.youtube_configured]];
    $("pills").innerHTML = items.map(([n, ok]) => `<span class="pill ${ok ? "ok" : "bad"}">${n}: ${ok ? "ok" : "missing"}</span>`).join("");
    $("modelList").innerHTML = h.ollama_models.map((m) => `<option value="${m}">`).join("");
  } catch (e) { localLog("Backend unreachable: " + e.message, "error"); }
}

/* ---------- storage ---------- */
async function usage() {
  const u = await api("/api/disk-usage"); $("uCache").textContent = u.cache; $("uShorts").textContent = u.shorts;
}
async function clearStore(kind, label) {
  if (!confirm(`${label}? This cannot be undone.`)) return;
  try {
    const r = await api("/api/" + kind, { method: "POST" });
    localLog(`${label}: freed ${r.freed}`, "success");
    $("uCache").textContent = r.cache; $("uShorts").textContent = r.shorts;
    if (kind === "clear-shorts") { loadShorts(); $("resultPanel").hidden = true; }
    okAction();
  } catch (e) { localLog(e.message, "error"); setError(); }
}

/* ---------- shorts list ---------- */
async function loadShorts() {
  const list = await api("/api/shorts"), box = $("shorts");
  if (!list.length) { box.innerHTML = '<p class="dim">Nothing yet.</p>'; return list; }
  box.innerHTML = "";
  list.forEach((s) => {
    const d = document.createElement("div"); d.className = "short";
    const v = document.createElement("video"); v.src = s.url; v.controls = true; v.preload = "metadata";
    const info = document.createElement("div");
    const h = document.createElement("h4"); h.textContent = s.title;
    const sub = document.createElement("div"); sub.className = "dim"; sub.textContent = `${s.duration ?? "?"}s - ${s.size}`;
    const row = document.createElement("div"); row.className = "row wrap";
    const dl = document.createElement("a"); dl.className = "btn ghost"; dl.href = s.url + "?download=1"; dl.textContent = "Download";
    row.appendChild(dl);
    if (s.youtube) {
      const a = document.createElement("a"); a.className = "btn"; a.href = s.youtube.url; a.target = "_blank"; a.textContent = "On YouTube"; row.appendChild(a);
    } else {
      const b = document.createElement("button"); b.className = "ghost"; b.textContent = "Upload to YouTube";
      b.onclick = () => uploadExisting(s.filename); row.appendChild(b);
    }
    info.append(h, sub, row); d.append(v, info); box.appendChild(d);
  });
  return list;
}

/* ---------- jobs ---------- */
async function follow(jobId, startSince = 0) {
  let since = startSince, fails = 0;
  while (true) {
    try {
      const j = await api(`/api/job/${jobId}?since=${since}`);
      fails = 0; j.logs.forEach(addLog); since = j.next; $("bar").style.width = j.progress + "%";
      if (j.status === "success" || j.status === "error") return j;
    } catch (e) {
      if (++fails > 5) throw e;
    }
    await sleep(1000);
  }
}
function setBusy(b) { busy = b; $("genBtn").disabled = b; $("genBtn").textContent = b ? "Working..." : "Generate Short"; }

async function generate() {
  const topic = $("topic").value.trim();
  if (topic.length < 3) { $("topic").focus(); return; }
  save(); setBusy(true); setState("processing"); $("term").innerHTML = ""; $("bar").style.width = "0";
  try {
    const { job_id } = await api("/api/generate", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, settings: gather() }) });
    const j = await follow(job_id);
    if (j.status === "success") { clearError(); setState("success"); showResult(j.result); loadShorts(); usage(); }
    else setError();
  } catch (e) { localLog(e.message, "error"); setError(); }
  setBusy(false);
}
function showResult(r, scroll = true) {
  $("resultPanel").hidden = false;
  $("resVideo").src = r.url + "?t=" + Date.now(); $("resTitle").textContent = r.title; $("resDesc").textContent = r.description;
  $("resTags").textContent = (r.tags || []).map((t) => "#" + t.replace(/\s+/g, "")).join(" ");
  $("resDownload").href = r.url + "?download=1";
  const y = $("resYt"); y.hidden = !r.youtube; if (r.youtube) y.href = r.youtube.url;
  if (scroll) $("resultPanel").scrollIntoView({ behavior: "smooth" });
}
async function uploadExisting(filename) {
  const s = gather(); setBusy(true); setState("processing");
  try {
    const { job_id } = await api("/api/youtube/upload", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, privacy: s.yt_privacy, schedule: s.yt_schedule }) });
    const j = await follow(job_id);
    if (j.status === "success") { clearError(); setState("success"); loadShorts(); } else setError();
  } catch (e) { localLog(e.message, "error"); setError(); }
  setBusy(false);
}

/* ---------- restore after refresh ---------- */
function finishJob(j) {
  if (j.status === "success") {
    clearError(); setState("success");
    if (j.result && j.result.url) showResult(j.result);
    loadShorts(); usage();
  } else setError();
}
function showShort(s) {
  showResult({ url: s.url, title: s.title, description: s.description || "", tags: s.tags || [], youtube: s.youtube }, false);
}
async function restore() {
  let list = [], job = null;
  try { list = await loadShorts(); } catch (e) {}
  try { job = (await api("/api/last-job")).job; } catch (e) {}
  if (job) {
    $("term").innerHTML = ""; job.logs.forEach(addLog); $("bar").style.width = job.progress + "%";
    if (job.status === "running" || job.status === "queued") {
      setBusy(true); setState("processing");
      try { finishJob(await follow(job.id, job.next)); } catch (e) { localLog(e.message, "error"); setError(); }
      setBusy(false); return;
    }
    if (job.status === "error") setError();
  }
  if (list.length && !(job && job.status === "error")) showShort(list[0]);
}

/* ---------- YouTube ---------- */
async function ytStatus() {
  try {
    const s = await api("/api/youtube/status");
    $("ytStatus").textContent = !s.configured ? "client_secret.json missing" : s.connected ? "Connected: " + s.channel : "Not connected";
    $("ytConnect").hidden = s.connected; $("ytLogout").hidden = !s.connected;
  } catch (e) {}
}

/* ---------- init ---------- */
async function init() {
  CFG = await api("/api/config");
  fillSelect("caption_theme", CFG.themes, (t) => t.label);
  fillSelect("animation", CFG.animations); fillSelect("transition", CFG.transitions, (t) => t === "random" ? "Random mix (recommended)" : t === "none" ? "None (hard cut)" : t);
  const saved = JSON.parse(localStorage.getItem("shortsForge") || "null") || {};
  if (saved._v !== 2) {   // one-time: switch to the new random transitions
    saved.transition = "random"; saved.transition_duration = 0.6; saved._v = 2;
    localStorage.setItem("shortsForge", JSON.stringify(saved));
  }
  const s = { ...CFG.defaults, ...saved };
  KEYS.forEach((k) => { if (s[k] !== undefined && s[k] !== null) $(k).value = s[k]; });
  $("upload_youtube").checked = !!s.upload_youtube;
  await loadVoices(s.voice);
  KEYS.forEach((k) => $(k).addEventListener("input", () => { save(); preview(); }));
  $("upload_youtube").addEventListener("change", save);
  $("caption_theme").addEventListener("change", () => { applyTheme($("caption_theme").value); save(); preview(); });
  $("tts_engine").addEventListener("change", () => loadVoices().then(save));
  $("language").addEventListener("change", async () => {
    const l = $("language").value;
    if (l !== "en" && $("tts_engine").value === "piper") {
      $("tts_engine").value = "edge"; localLog("Urdu/Hindi ke liye voice engine 'Edge TTS' select kar diya.", "warn");
    }
    if (l !== "en" && /^llama3\.2/.test($("ollama_model").value))
      localLog("Tip: Urdu/Hindi ke liye behtar model use karein: 'ollama pull qwen2.5:7b', phir Model box mein qwen2.5:7b likhein.", "warn");
    await loadVoices(); save();
  });
  $("ollama_url").addEventListener("change", health);
  $("genBtn").onclick = generate;
  $("topic").addEventListener("keydown", (e) => { if (e.key === "Enter" && !busy) generate(); });
  $("clearLog").onclick = () => { $("term").innerHTML = '<span class="dim">Log cleared.</span>'; };
  $("clearCache").onclick = () => clearStore("clear-cache", "Clear cache");
  $("clearShorts").onclick = () => clearStore("clear-shorts", "Clear all finished Shorts");
  $("ytConnect").onclick = () => window.open("/api/youtube/auth", "ytauth", "width=520,height=680");
  $("ytLogout").onclick = async () => { await api("/api/youtube/logout", { method: "POST" }); ytStatus(); };
  window.addEventListener("message", (e) => { if (e.data === "yt-connected") { ytStatus(); clearError(); localLog("YouTube connected.", "success"); } });
  $("topic").value = localStorage.getItem("shortsForgeTopic") || "";
  $("topic").addEventListener("input", () => localStorage.setItem("shortsForgeTopic", $("topic").value));
  preview(); setState("idle");
  health(); usage(); ytStatus(); restore();
}
init().catch((e) => { localLog("Failed to initialise: " + e.message, "error"); setError(); });
