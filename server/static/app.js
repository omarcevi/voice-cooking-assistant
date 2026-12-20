import { LiveCamera } from "./camera.js";

const $ = (id) => document.getElementById(id);
const endBtn = $("end"), micBtn = $("mic"), statusEl = $("status"), dotsEl = $("dots");
const sheetEl = $("sheet"), metaEl = $("sheet-meta"), titleEl = $("sheet-title"), nextEl = $("sheet-next");
const choicesEl = $("choices"), allergenEl = $("allergen"), routeEl = $("route"), stationsEl = $("stations");
const captionsEl = $("captions"), timersEl = $("timers");
const photoInput = $("photo"), photoLabel = $("photo-label");
const camBtn = $("camera"), camText = $("camera-text"), flipBtn = $("flip"), camBox = $("camera-box");

const TEXT = {
  idle: "Başlamak için dokun",
  connecting: "Bağlanıyor…",
  listening: "Dinliyorum…",
  speaking: "Konuşuyor · sözünü kesebilirsin",
  ended: "Konuşma bitti. Yeniden başlamak için dokun",
  muted: "Mikrofon kapalı · açmak için dokun",
  micDenied: "Mikrofon izni verilmedi. Tarayıcı ayarlarından izin verip tekrar dene.",
  noMic: "Mikrofon bulunamadı.",
  closed: "Bağlantı kapandı. Yeniden başlamak için dokun",
  busy: "Demo şu an dolu, bir dakika sonra tekrar dene.",
  camDenied: "Kamera izni verilmedi; sesli sohbet devam ediyor.",
  noCam: "Kamera bulunamadı; sesli sohbet devam ediyor.",
  badImage: "Fotoğraf gönderilemedi.",
};

let ws = null, ctx = null, micStream = null, captureNode = null, playNode = null;
let micMeter = null, outMeter = null;
let state = "idle", muted = false;

function setState(next, text) {
  state = next;
  micBtn.dataset.state = next;
  dotsEl.dataset.state = next;
  const live = next !== "idle" && next !== "ended";
  if (!live) muted = false;
  micBtn.dataset.live = String(live);
  // The big key mutes while a session runs; only the end key ends it.
  if (live) micBtn.setAttribute("aria-pressed", String(muted));
  else micBtn.removeAttribute("aria-pressed");
  micBtn.setAttribute("aria-label", !live ? "Konuşmayı başlat" : muted ? "Mikrofonu aç" : "Mikrofonu kapat");
  endBtn.hidden = !live;
  statusEl.textContent = text ?? (muted && next === "listening" ? TEXT.muted : TEXT[next]) ?? "";
  const open = next === "listening" || next === "speaking";
  camBtn.disabled = !open;
  photoInput.disabled = !open;
  photoLabel.setAttribute("aria-disabled", String(!open));
}

// ---------- the sheet: invitation, suggestions, or the current step ----------
let recipe = null, step = 0;
const ALLERGEN_TR = { dairy: "süt ürünleri", egg: "yumurta", gluten: "gluten", nuts: "kuruyemiş" };
// find_recipe names missing ingredients by their English keys (sous_chef/recipes.json).
const INGREDIENT_TR = {
  "black pepper": "karabiber", bread: "ekmek", bulgur: "bulgur", butter: "tereyağı", carrot: "havuç",
  chicken: "tavuk", chickpeas: "nohut", cinnamon: "tarçın", cucumber: "salatalık", cumin: "kimyon",
  dill: "dereotu", "dried beans": "kuru fasulye", "dried mint": "kuru nane", egg: "yumurta",
  eggplant: "patlıcan", "fine bulgur": "ince bulgur", flour: "un", garlic: "sarımsak",
  "green beans": "taze fasulye", "green pepper": "biber", "kasar cheese": "kaşar peyniri", lemon: "limon",
  milk: "süt", "minced meat": "kıyma", oil: "sıvı yağ", "olive oil": "zeytinyağı", onion: "soğan",
  orzo: "şehriye", parsley: "maydanoz", pasta: "makarna", "pepper flakes": "pul biber",
  "pepper paste": "biber salçası", "pine nuts": "çam fıstığı", "pomegranate molasses": "nar ekşisi",
  potato: "patates", "red lentil": "kırmızı mercimek", rice: "pirinç", "rice flour": "pirinç unu",
  salt: "tuz", semolina: "irmik", spinach: "ıspanak", "spring onion": "yeşil soğan", sucuk: "sucuk",
  sugar: "şeker", tomato: "domates", "tomato paste": "domates salçası", vinegar: "sirke", water: "su",
  "white cheese": "beyaz peynir", yogurt: "yoğurt", yufka: "yufka", zucchini: "kabak",
};
const tr = (key) => INGREDIENT_TR[key] ?? key;

function freshen() {
  sheetEl.classList.remove("fresh");
  void sheetEl.offsetWidth; // restart the arrival animation
  sheetEl.classList.add("fresh");
}

function showChoices(result) {
  const found = result?.recipes ?? [];
  if (!found.length || recipe) return;
  const shown = found.slice(0, 3);
  const ready = shown.filter((r) => !r.missing?.length).length;
  metaEl.textContent = "Sous Chef";
  titleEl.textContent = ready ? `${ready} tarif hazır` : "Bir iki malzeme eksik";
  nextEl.textContent = ready
    ? "Birini söyle ya da dokun."
    : "Elindekilerle tam uyan tarif yok. Bunlar az eksikle olur:";
  choicesEl.replaceChildren(...shown.map((r) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "choice";
    b.innerHTML = `<span><b></b><small></small><em></em></span><span class="mins"></span>`;
    b.querySelector("b").textContent = r.name;
    b.querySelector("small").textContent = r.summary;
    const miss = b.querySelector("em");
    if (r.missing?.length) miss.textContent = `Eksik: ${r.missing.map(tr).join(", ")}`;
    else miss.remove();
    b.querySelector(".mins").textContent = `${r.minutes} dk`;
    b.onclick = () => send({ type: "text", text: `${r.name} yapalım.` });
    return b;
  }));
  choicesEl.hidden = false;
  freshen();
}

function showRecipe(result) {
  if (!result?.steps?.length) return;
  recipe = { name: result.name, minutes: result.minutes, steps: result.steps, words: result.steps.map(words) };
  choicesEl.hidden = true;
  const allergens = result.contains_allergens ?? [];
  allergenEl.hidden = false;
  allergenEl.innerHTML = allergens.length
    ? `<b>İçerir:</b> ${allergens.map((a) => escape(ALLERGEN_TR[a] ?? a)).join(", ")} · etiketleri kontrol et.`
    : "Alerjen listesi rehberdir; etiketleri kontrol et.";
  stationsEl.replaceChildren(...recipe.steps.map((_, i) => {
    const li = document.createElement("li");
    li.innerHTML = `<button class="station" type="button"><svg viewBox="0 0 12 12"><path d="M2.5 6.2l2.3 2.3 4.7-4.9"/></svg></button>`;
    const btn = li.firstChild;
    btn.setAttribute("aria-label", `Adım ${i + 1}: ${recipe.steps[i]}`);
    btn.onclick = () => goTo(i);
    return li;
  }));
  routeEl.hidden = false;
  goTo(0);
}

function goTo(i) {
  if (!recipe) return;
  step = Math.max(0, Math.min(recipe.steps.length - 1, i));
  const n = recipe.steps.length;
  metaEl.innerHTML = `<b></b><span></span>`;
  metaEl.firstChild.textContent = recipe.name;
  metaEl.lastChild.textContent = `Adım ${step + 1} / ${n} · ${recipe.minutes} dk`;
  titleEl.textContent = recipe.steps[step];
  nextEl.textContent = step + 1 < n ? `Sonra: ${recipe.steps[step + 1]}` : "Son adım. Afiyet olsun!";
  [...stationsEl.children].forEach((li, k) => {
    li.className = k < step ? "done" : k === step ? "now" : "";
    li.firstChild.setAttribute("aria-current", k === step ? "step" : "false");
  });
  freshen();
}

// The agent reads steps aloud in its own words: move to the step it is talking about.
const fold = (s) => s.toLocaleLowerCase("tr").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ı/g, "i");
function words(s) { return new Set(fold(s).split(/[^a-z0-9]+/).filter((w) => w.length >= 4).map((w) => w.slice(0, 5))); }
function followAgent(text) {
  if (!recipe) return;
  const said = words(text);
  if (said.size < 2) return;
  let best = -1, bestScore = 0;
  recipe.words.forEach((w, i) => {
    let hit = 0;
    w.forEach((x) => { if (said.has(x)) hit++; });
    const score = hit / Math.max(3, w.size) + (i === step + 1 ? 0.1 : 0);
    if (hit >= 2 && score > bestScore) { best = i; bestScore = score; }
  });
  if (best >= 0 && best !== step && bestScore >= 0.4) goTo(best);
}

// ---------- captions: the last few lines of the conversation ----------
const live = { user: null, agent: null };
function addCap(role, text) {
  const el = document.createElement("p");
  el.className = `cap ${role}`;
  el.textContent = text;
  const atBottom = captionsEl.scrollHeight - captionsEl.scrollTop - captionsEl.clientHeight < 48;
  captionsEl.append(el);
  if (atBottom) captionsEl.scrollTop = captionsEl.scrollHeight; // don't yank you down while you scroll back
  return el;
}
// Everything is spoken, but the model sometimes wraps words in markdown (_x_, *x*).
const plain = (s) => s.replace(/[_*`]+/g, "");
function onTranscript({ role, text, final }) {
  text = plain(text);
  if (!live[role]) live[role] = addCap(role, "");
  const el = live[role];
  if (final) { el.textContent = text; live[role] = null; if (role === "agent") followAgent(text); }
  else el.textContent += text;
  const c = captionsEl;
  if (c.scrollHeight - c.scrollTop - c.clientHeight < 120) c.scrollTop = c.scrollHeight;
}

// ---------- timers ----------
let beepCtx = null;
function ring() {
  beepCtx ??= ctx ?? new AudioContext();
  const t = beepCtx.currentTime;
  for (let i = 0; i < 3; i++) {
    const o = beepCtx.createOscillator(), g = beepCtx.createGain();
    o.frequency.value = 880; g.gain.value = 0.2;
    o.connect(g).connect(beepCtx.destination);
    o.start(t + i * 0.4); o.stop(t + i * 0.4 + 0.25);
  }
  navigator.vibrate?.([300, 150, 300]);
}
function addTimer({ label, seconds }) {
  const end = Date.now() + seconds * 1000;
  const el = document.createElement("div");
  el.className = "timer";
  el.innerHTML = `<span class="label"></span><span class="time"></span>` +
    `<button type="button" aria-label="Zamanlayıcıyı kapat"><svg class="ico"><use href="#i-close"/></svg></button>`;
  const labelEl = el.querySelector(".label"), timeEl = el.querySelector(".time");
  labelEl.textContent = label;
  let rings = 0;
  const tick = () => {
    const left = Math.max(0, Math.round((end - Date.now()) / 1000));
    timeEl.textContent = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`;
    if (left === 0) {
      if (!el.classList.contains("ringing")) {
        labelEl.textContent = `${label} · süre doldu`;
        timerDone(label);
      }
      el.classList.add("ringing");
      if (rings++ % 3 === 0 && rings < 30) ring();
    }
  };
  tick();
  const id = setInterval(tick, 1000);
  el.querySelector("button").onclick = () => { clearInterval(id); el.remove(); };
  timersEl.append(el);
}

// The agent can't see the clock, so the page tells it; it then says what to do next.
function timerDone(label) {
  if (ws?.readyState !== WebSocket.OPEN) return;
  addCap("note", `Süre doldu: ${label}`);
  send({ type: "text", text: `[Otomatik bildirim: "${label}" zamanlayıcısı doldu.]` });
}

// ---------- audio ----------
function meter(node) {
  const a = ctx.createAnalyser();
  a.fftSize = 256; a.smoothingTimeConstant = 0.6;
  node.connect(a);
  return { a, buf: new Uint8Array(a.frequencyBinCount) };
}
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
function animateDots() {
  const m = state === "listening" ? micMeter : state === "speaking" ? outMeter : null;
  if (m) m.a.getByteFrequencyData(m.buf);
  const bars = dotsEl.children;
  for (let i = 0; i < 4; i++) {
    let level = 0;
    if (m && !reduceMotion.matches) {
      const from = 2 + i * 6, to = from + 10; // four voice bands
      let sum = 0;
      for (let k = from; k < to; k++) sum += m.buf[k];
      level = Math.min(1, (sum / (to - from) / 255) * 1.8);
    }
    bars[i].style.setProperty("--l", level.toFixed(2));
  }
  if (ctx) requestAnimationFrame(animateDots);
}

async function startAudio() {
  ctx = new AudioContext({ latencyHint: "interactive" });
  await ctx.audioWorklet.addModule("/static/audio-worklets.js");
  await ctx.resume(); // iPhone: must run inside the tap
  micStream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  const src = ctx.createMediaStreamSource(micStream);
  captureNode = new AudioWorkletNode(ctx, "capture-processor");
  captureNode.port.onmessage = (e) => { if (ws?.readyState === WebSocket.OPEN) ws.send(e.data); };
  src.connect(captureNode);
  // Keep the capture node pulled without making it audible.
  const mute = ctx.createGain(); mute.gain.value = 0;
  captureNode.connect(mute).connect(ctx.destination);

  playNode = new AudioWorkletNode(ctx, "playback-processor", { outputChannelCount: [1] });
  playNode.connect(ctx.destination);
  playNode.port.onmessage = (e) => {
    if (state === "listening" || state === "speaking") setState(e.data.playing ? "speaking" : "listening");
  };
  micMeter = meter(src);
  outMeter = meter(playNode);
  requestAnimationFrame(animateDots);
}

function stopAudio() {
  micStream?.getTracks().forEach((t) => t.stop());
  micStream = null;
  ctx?.close();
  ctx = captureNode = playNode = micMeter = outMeter = null;
  [...dotsEl.children].forEach((b) => b.style.setProperty("--l", "0"));
}

// ---------- session ----------
async function start() {
  setState("connecting");
  try {
    await startAudio();
  } catch (err) {
    stopAudio();
    setState("idle", err.name === "NotAllowedError" ? TEXT.micDenied : TEXT.noMic);
    return;
  }
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  ws.onmessage = (e) => {
    if (e.data instanceof ArrayBuffer) { playNode?.port.postMessage(e.data, [e.data]); return; }
    const msg = JSON.parse(e.data);
    switch (msg.type) {
      case "ready":
        setState("listening");
        if (recipe) send({ type: "text", text: resumeNote() }); // a new session knows nothing yet
        break;
      case "busy": end(TEXT.busy); break;
      case "ended": end(msg.message || TEXT.ended); break;
      case "interrupted":
        playNode?.port.postMessage("clear"); // drop queued agent audio at once
        live.agent = null;
        setState("listening");
        break;
      case "transcript": onTranscript(msg); break;
      case "tool_result":
        if (msg.name === "set_timer" && msg.result?.status === "started") addTimer(msg.result);
        else if (msg.name === "find_recipe") showChoices(msg.result);
        else if (msg.name === "get_recipe") showRecipe(msg.result);
        break;
      case "error":
        addCap("note", msg.message === "bad_image" ? TEXT.badImage : `Hata: ${msg.message}`);
        break;
    }
  };
  ws.onclose = () => { if (state !== "idle" && state !== "ended") end(TEXT.closed); };
}

function end(text) {
  camera.stop();
  if (ws && ws.readyState === WebSocket.OPEN) {
    try { ws.send(JSON.stringify({ type: "end" })); } catch {}
    ws.close();
  }
  ws = null;
  stopAudio();
  setState("ended", text ?? TEXT.ended);
}

micBtn.onclick = () => {
  if (state === "idle" || state === "ended") start();
  else if (state !== "connecting") setMuted(!muted);
};
endBtn.onclick = () => end();

// Muting keeps the session: the track sends silence, so the model's turn detection still ends your turn.
function setMuted(next) {
  muted = next;
  micStream?.getAudioTracks().forEach((t) => { t.enabled = !muted; });
  setState(state);
}

// Each session starts blank on the model side. If a recipe is on screen, tell the agent where we are.
function resumeNote() {
  const n = recipe.steps.length;
  return `Yeniden bağlandım. ${recipe.name} yapıyoruz, ${step + 1}. adımdayız (${n} adımdan): "${recipe.steps[step]}". Buradan devam edelim.`;
}

function send(obj) { if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj)); }
function escape(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

// ---------- photo ----------
async function toJpeg(file, maxSide = 1024, quality = 0.8) {
  const bmp = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
  const c = document.createElement("canvas");
  c.width = Math.round(bmp.width * scale); c.height = Math.round(bmp.height * scale);
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", quality);
}
photoInput.onchange = async () => {
  const file = photoInput.files?.[0];
  photoInput.value = "";
  if (!file) return;
  try {
    const url = await toJpeg(file);
    send({ type: "image", mime_type: "image/jpeg", data: url.split(",")[1] });
    const el = addCap("user", "Fotoğraf gönderildi");
    const img = new Image(); img.src = url; img.alt = "Gönderilen fotoğraf";
    el.append(img);
  } catch {
    addCap("note", TEXT.badImage);
  }
};

// ---------- live camera ----------
const camera = new LiveCamera({
  video: $("preview"),
  send,
  onState: ({ on, canFlip }) => {
    camBox.hidden = !on;
    flipBtn.hidden = !canFlip;
    camBtn.setAttribute("aria-pressed", String(on));
    camText.textContent = on ? "Kamerayı kapat" : "Kamerayı aç";
    camBtn.title = on ? "Kamerayı kapat" : "Kamera";
  },
});
camBtn.onclick = async () => {
  if (camera.on) { camera.stop(); return; }
  try {
    await camera.start();
  } catch (err) {
    camera.stop();
    addCap("note", err.name === "NotAllowedError" ? TEXT.camDenied : TEXT.noCam);
  }
};
flipBtn.onclick = () => camera.flip().catch(() => addCap("note", TEXT.noCam));

setState("idle");

// For checking the layout without a live session: open /?preview and call these from the console.
if (new URLSearchParams(location.search).has("preview")) {
  window.sousChef = { showChoices, showRecipe, goTo, addTimer, addCap, setState };
}
