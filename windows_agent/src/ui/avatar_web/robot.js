import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { applyTheme, buildRobot, THEMES } from "./robot_model.js";
import { RobotFace } from "./robot_face.js";
import { RobotMotion } from "./robot_motion.js";
import { SpeechPlayer } from "./speech_player.js";

const params = new URLSearchParams(location.search);
const DEMO = params.get("demo") === "1";
const NAME = params.get("name") || "ADA";
let themeName = THEMES[params.get("theme")] ? params.get("theme") : "ironman";
const SLEEP_AFTER_MS = 180000;

const COLORS = {
  idle: "#00e5ff", listening: "#34c759", thinking: "#bf5af2",
  executing: "#ff9f0a", speaking: "#00e5ff", error: "#ff453a", sleep: "#5ac8fa"
};
const LABELS = {
  idle: "Ctrl+0 to talk", listening: "Listening", thinking: "Thinking",
  executing: "Working on it", speaking: "Speaking", error: "Something went wrong", sleep: "Sleeping · Ctrl+0"
};
const FACE = {
  idle: { expression: "neutral", blush: true },
  listening: { expression: "wide", waves: true },
  thinking: { expression: "thinking", dots: true },
  executing: { expression: "focused" },
  speaking: { expression: "neutral", mouth: true, blush: true },
  error: { expression: "sad" },
  sleep: { expression: "sleep", zzz: true }
};

const $ = (id) => document.getElementById(id);
const stage = $("stage");
let bridge = null;
let ready = false;
let state = "idle";
let micLevel = 0;
let lastActivity = performance.now();
let moodUntil = 0;
let moodExpression = null;
let walkTimer = null;
let captionTimer = null;
let speechId = null;
let pendingChunks = 0;
let visible = true;
const pendingEvents = [];
const pendingCalls = [];

function emit(type, payload = {}) {
  const data = JSON.stringify(payload);
  if (bridge) bridge.onEvent(type, data);
  else pendingEvents.push([type, data]);
}

function connectBridge() {
  if (!(window.qt && window.qt.webChannelTransport && window.QWebChannel)) return;
  new QWebChannel(window.qt.webChannelTransport, (channel) => {
    bridge = channel.objects.py || null;
    while (bridge && pendingEvents.length) bridge.onEvent(...pendingEvents.shift());
  });
}

function setCaption(who, text, holdMs = 0) {
  const el = $("caption");
  clearTimeout(captionTimer);
  if (!text) { el.classList.remove("show"); return; }
  $("caption-who").textContent = who;
  $("caption-text").textContent = text;
  el.classList.add("show");
  if (holdMs > 0) captionTimer = setTimeout(() => el.classList.remove("show"), holdMs);
}

// ---------- three.js scene ----------
let renderer, scene, camera, face, J, motion, glowColor;
const speech = new SpeechPlayer(24000);

function setupScene() {
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  $("avatar").appendChild(renderer.domElement);

  scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

  camera = new THREE.PerspectiveCamera(26, 1, 0.1, 50);
  camera.position.set(0, 1.05, 5.0);
  camera.lookAt(0, 0.98, 0);

  scene.add(new THREE.HemisphereLight(0xdfe9ff, 0x1a1f33, 1.1));
  const key = new THREE.DirectionalLight(0xffffff, 2.2);
  key.position.set(1.6, 3, 3.2);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x00e5ff, 2.6);
  rim.position.set(-2.4, 2.2, -2.6);
  scene.add(rim);
  const rim2 = new THREE.DirectionalLight(0xbf5af2, 1.3);
  rim2.position.set(2.6, 1.2, -2.2);
  scene.add(rim2);

  face = new RobotFace();
  J = buildRobot(face.texture, themeName);
  scene.add(J.root);
  motion = new RobotMotion(J);
  glowColor = new THREE.Color(COLORS.idle);
}

function resize() {
  if (!renderer) return;
  const el = $("avatar");
  const w = el.clientWidth || 300, h = el.clientHeight || 500;
  renderer.setSize(w, h, false);
  renderer.domElement.style.width = w + "px";
  renderer.domElement.style.height = h + "px";
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);

function currentFaceState(now, level) {
  const s = state === "idle" && now - lastActivity > SLEEP_AFTER_MS ? "sleep" : state;
  const f = { ...(FACE[s] || FACE.idle), eyeStyle: J.theme.eyes };
  if (moodExpression && now < moodUntil) f.expression = moodExpression;
  return { s, f, color: COLORS[s] || COLORS.idle, level };
}

let last = performance.now();
let fpsCount = 0;
let acc = 0;
function frame(now) {
  requestAnimationFrame(frame);
  if (!visible) return;
  const dt = now - last;
  last = now;
  acc += dt;
  if (acc < 1000 / 40) return;
  const step = Math.min(acc, 100);
  acc = 0;
  const spLevel = speech.level();
  const level = state === "speaking" ? spLevel : state === "listening" ? micLevel : 0;
  const { s, f, color } = currentFaceState(now, level);
  stage.dataset.state = s;
  stage.style.setProperty("--level", level.toFixed(3));
  const look = motion.update(now, step, s, level);
  face.update(now, step, {
    ...f, color, level, gazeX: look.x, gazeY: look.y
  });
  glowColor.lerp(new THREE.Color(color), Math.min(1, step / 200));
  for (const m of J.glowMats) { m.color.copy(glowColor); m.emissive.copy(glowColor); }
  const pulse = s === "listening" ? 1.6 + micLevel * 3 : s === "speaking" ? 1.8 + spLevel * 2.5 : 1.6 + Math.sin(now / 600) * 0.5;
  for (const m of J.glowMats) m.emissiveIntensity = pulse;
  J.shadow.scale.setScalar(1 - (J.hips.position.y - motion.base["hips.y"]) * 2.5);
  renderer.render(scene, camera);
  fpsCount += 1;
}

// ---------- API ----------
function applyState(s, info) {
  state = s;
  lastActivity = performance.now();
  $("pill-text").textContent = (info && info.label) || LABELS[s] || s;
  if (s === "listening") motion.lookAt(0, -0.05, 4000);
}

function walk(dir, ms) {
  clearTimeout(walkTimer);
  lastActivity = performance.now();
  motion.targetRotY = dir === "left" ? -Math.PI / 2 : Math.PI / 2;
  motion.walking = true;
  walkTimer = setTimeout(() => {
    motion.walking = false;
    motion.targetRotY = 0;
    emit("walkEnd", { dir });
  }, ms);
}

const API = {
  setState: (s, info) => applyState(s, info || {}),
  level: (v) => { micLevel = Math.max(0, Math.min(1, Number(v) || 0)); },
  caption: (who, text, holdMs) => setCaption(who || NAME, text, holdMs || 0),
  hideCaption: () => setCaption("", ""),
  gesture: (name) => { lastActivity = performance.now(); motion.play(name); },
  mood: (expr, ms) => { moodExpression = expr; moodUntil = performance.now() + (ms || 2000); },
  look: (x, y, ms) => motion.lookAt(Number(x) || 0, Number(y) || 0, ms || 1200),
  walk,
  stopWalk: () => { clearTimeout(walkTimer); motion.walking = false; motion.targetRotY = 0; },
  speak(o) {
    if (state !== "speaking") applyState("speaking");
    if (speechId !== o.id) { speechId = o.id; pendingChunks = 0; }
    pendingChunks += 1;
    const text = o.text || "";
    speech.enqueue(o, () => {
      setCaption(NAME, text);
      emit("chunkStart", { id: o.id, seq: o.seq });
    }, () => {
      pendingChunks -= 1;
      emit("chunkEnd", { id: o.id, seq: o.seq });
      if (pendingChunks <= 0) setCaption(NAME, text, 4000);
      if (o.last && pendingChunks <= 0) emit("speechEnd", { id: o.id });
    });
  },
  stopSpeaking() {
    speech.stop();
    pendingChunks = 0;
    emit("speechEnd", { id: speechId || "stopped", interrupted: true });
  },
  setVolume: (v) => { speech.ensure(); speech.gain.gain.value = Math.max(0, Math.min(2, Number(v))); },
  setVisible(v) { visible = !!v; },
  setTheme(name) {
    if (!THEMES[name]) return;
    themeName = name;
    J.theme = applyTheme(J, name);
    stage.dataset.theme = name;
  },
  getTheme: () => themeName,
  isReady: () => ready
};

window.ADA = new Proxy(API, {
  get(target, prop) {
    const fn = target[prop];
    if (typeof fn !== "function") return fn;
    return (...args) => {
      if (!ready && prop !== "isReady") { pendingCalls.push([prop, args]); return; }
      try { return fn(...args); } catch (e) { console.error(e); emit("error", { where: String(prop), message: String(e) }); }
    };
  }
});

function setupDemo() {
  const d = $("demo");
  d.hidden = false;
  d.querySelectorAll("button[data-s]").forEach((b) => b.addEventListener("click", () => window.ADA.setState(b.dataset.s)));
  $("demo-speak").addEventListener("click", () => {
    const sr = 24000, n = sr * 3, pcm = new Int16Array(n);
    for (let i = 0; i < n; i++) pcm[i] = Math.sin(i / sr * 2 * Math.PI * 220) * 9000 * (0.5 + 0.5 * Math.sin(i / sr * Math.PI * 7));
    let bin = "";
    const bytes = new Uint8Array(pcm.buffer);
    for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
    window.ADA.speak({ id: "demo", seq: 0, pcm: btoa(bin), text: "Hi! I'm ADA, your desktop buddy.", last: true });
  });
  $("demo-walk-l").addEventListener("click", () => window.ADA.walk("left", 2500));
  $("demo-walk-r").addEventListener("click", () => window.ADA.walk("right", 2500));
  $("demo-wave").addEventListener("click", () => window.ADA.gesture("wave"));
  window._dbg = { motion, J, face, fps: () => fpsCount };
}

function setupPointer() {
  let down = null;
  let dragging = false;
  stage.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    down = { x: e.screenX, y: e.screenY };
    dragging = false;
  });
  window.addEventListener("mousemove", (e) => {
    if (!down || dragging) return;
    if (Math.abs(e.screenX - down.x) + Math.abs(e.screenY - down.y) > 5) {
      dragging = true;
      stage.classList.add("dragging");
      emit("dragStart", {});
    }
  });
  window.addEventListener("mouseup", (e) => {
    if (e.button !== 0 || !down) return;
    if (!dragging) emit("click", {});
    stage.classList.remove("dragging");
    down = null;
    dragging = false;
  });
  stage.addEventListener("dblclick", () => emit("dblclick", {}));
  stage.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    emit("menu", { x: e.screenX, y: e.screenY });
  });
}

function init() {
  connectBridge();
  setupPointer();
  try {
    setupScene();
    resize();
    ready = true;
    stage.dataset.theme = themeName;
    $("loader").classList.add("done");
    applyState("idle");
    requestAnimationFrame(frame);
    while (pendingCalls.length) {
      const [p, a] = pendingCalls.shift();
      window.ADA[p](...a);
    }
    emit("ready", { webgl: true });
  } catch (e) {
    console.error(e);
    $("loader-text").textContent = "3D view unavailable";
    emit("error", { where: "init", message: String((e && e.message) || e) });
  }
  if (DEMO) setupDemo();
}

init();
