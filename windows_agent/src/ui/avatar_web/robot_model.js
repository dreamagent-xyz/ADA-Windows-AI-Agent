import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

const VISOR = { phiLen: 1.5, thetaStart: 1.02, thetaLen: 1.02 };
const PHI_START = Math.PI / 2 - VISOR.phiLen / 2;
const SLOTS = ["shell", "limb", "accent", "glove", "crest", "dark", "joint", "bezel", "visor", "trim"];

const RED = 0xb3131c, GOLD = 0xd9a441, WEB_RED = 0xc4161f, BLUE = 0x1f47a8;
const gold = { color: GOLD, metalness: 0.92, roughness: 0.22, clearcoat: 1, clearcoatRoughness: 0.1 };
const cloth = (color, map = null) => ({ color, metalness: 0.05, roughness: 0.5, clearcoat: 0.35, clearcoatRoughness: 0.4, map });

export const THEMES = {
  ironman: {
    eyes: "slit", eyeGlow: 1.1, reactor: true, emblem: false,
    mats: {
      shell: { color: RED, metalness: 0.6, roughness: 0.24, clearcoat: 1, clearcoatRoughness: 0.08 },
      limb: gold, accent: gold, glove: gold, crest: gold, trim: gold,
      dark: { color: 0x2a2d35, metalness: 0.8, roughness: 0.3 },
      joint: { color: 0x40434c, metalness: 0.85, roughness: 0.32 },
      bezel: { color: 0x3a0c10, metalness: 0.6, roughness: 0.3 },
      visor: { color: GOLD, metalness: 0.88, roughness: 0.22, clearcoat: 1 }
    }
  },
  spiderman: {
    eyes: "lens", eyeGlow: 1.6, reactor: false, emblem: true,
    mats: {
      shell: cloth(WEB_RED, "web"), glove: cloth(WEB_RED, "web"), crest: cloth(WEB_RED, "web"),
      limb: cloth(BLUE), accent: cloth(BLUE), dark: cloth(BLUE),
      joint: cloth(0x172f6e), trim: cloth(0x111111),
      bezel: cloth(WEB_RED, "bezelWeb"), visor: cloth(WEB_RED, "visorWeb")
    }
  }
};

function makeWebTexture() {
  const c = document.createElement("canvas");
  c.width = 1024; c.height = 512;
  const g = c.getContext("2d");
  g.fillStyle = "#ffffff";
  g.fillRect(0, 0, 1024, 512);
  g.strokeStyle = "#2a0306";
  g.lineWidth = 5;
  g.lineCap = "round";
  const cols = 12, rows = 7, dx = 1024 / cols, dy = 512 / rows;
  for (let i = 0; i <= cols; i++) { g.beginPath(); g.moveTo(i * dx, 0); g.lineTo(i * dx, 512); g.stroke(); }
  for (let j = 1; j < rows; j++) {
    for (let i = 0; i < cols; i++) {
      g.beginPath();
      g.moveTo(i * dx, j * dy);
      g.quadraticCurveTo(i * dx + dx / 2, j * dy + dy * 0.3, (i + 1) * dx, j * dy);
      g.stroke();
    }
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
}

function partialWeb(base, phiStart, phiLen, thetaStart, thetaLen) {
  const t = base.clone();  // line the web up with the skull underneath
  t.repeat.set(phiLen / (2 * Math.PI), thetaLen / Math.PI);
  t.offset.set(phiStart / (2 * Math.PI), (Math.PI - thetaStart - thetaLen) / Math.PI);
  t.needsUpdate = true;
  return t;
}

function makeEmblem() {
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const g = c.getContext("2d");
  g.fillStyle = g.strokeStyle = "#0b0b0f";
  g.lineCap = g.lineJoin = "round";
  g.beginPath(); g.ellipse(128, 156, 20, 36, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.ellipse(128, 106, 15, 19, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(128, 82, 10, 0, Math.PI * 2); g.fill();
  g.lineWidth = 8;
  const legs = [[[40, 70], [70, 40]], [[30, 108], [60, 94]], [[34, 150], [62, 128]], [[52, 206], [72, 160]]];
  for (const s of [1, -1]) {
    for (const [[ex, ey], [kx, ky]] of legs) {
      g.beginPath();
      g.moveTo(128 + s * 10, 108);
      g.lineTo(128 + s * (128 - kx), ky);
      g.lineTo(128 + s * (128 - ex), ey);
      g.stroke();
    }
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function makeMaterials(faceTexture) {
  const M = {};
  for (const k of SLOTS) M[k] = new THREE.MeshPhysicalMaterial({ color: 0xffffff });
  M.visor.emissive = new THREE.Color(0xffffff);
  M.visor.emissiveMap = faceTexture;
  M.visor.emissiveIntensity = 1.6;
  M.glow = new THREE.MeshStandardMaterial({ color: 0x00e5ff, emissive: 0x00e5ff, emissiveIntensity: 2.2, roughness: 0.4 });
  return M;
}

export function applyTheme(J, name) {
  const theme = THEMES[name] || THEMES.ironman;
  for (const k of SLOTS) {
    const m = J.mats[k], p = theme.mats[k];
    const map = p.map ? J.tex[p.map] : null;
    m.color.setHex(p.color);
    m.metalness = p.metalness;
    m.roughness = p.roughness;
    m.clearcoat = p.clearcoat ?? 0.6;
    m.clearcoatRoughness = p.clearcoatRoughness ?? 0.15;
    if (m.map !== map) { m.map = map; m.needsUpdate = true; }
  }
  J.reactor.visible = theme.reactor;
  J.emblem.visible = theme.emblem;
  J.mats.visor.emissiveIntensity = theme.eyeGlow;
  return theme;
}

function capsule(r, len) {
  return new THREE.CapsuleGeometry(r, len, 12, 32);
}

function addMesh(parent, geo, mat, pos = [0, 0, 0], scale = [1, 1, 1], rot = [0, 0, 0]) {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(...pos);
  m.scale.set(...scale);
  m.rotation.set(...rot);
  parent.add(m);
  return m;
}

function addGroup(parent, name, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.name = name;
  g.position.set(x, y, z);
  parent.add(g);
  return g;
}

function buildLeg(hips, side, M, J) {
  const s = side > 0 ? "L" : "R";
  const hip = addGroup(hips, "hip" + s, 0.1 * side, -0.04, 0);
  addMesh(hip, new THREE.SphereGeometry(0.074, 32, 24), M.joint);
  addMesh(hip, capsule(0.06, 0.19), M.limb, [0, -0.17, 0]);
  const knee = addGroup(hip, "knee" + s, 0, -0.33, 0);
  addMesh(knee, new THREE.SphereGeometry(0.066, 32, 24), M.joint);
  addMesh(knee, capsule(0.072, 0.16), M.shell, [0, -0.15, 0]);
  addMesh(knee, new THREE.SphereGeometry(0.052, 24, 16), M.accent, [0, -0.02, 0.05], [1, 1, 0.55]);
  const ankle = addGroup(knee, "ankle" + s, 0, -0.31, 0);
  addMesh(ankle, new RoundedBoxGeometry(0.135, 0.09, 0.235, 4, 0.04), M.shell, [0, -0.055, 0.035]);
  addMesh(ankle, new RoundedBoxGeometry(0.14, 0.022, 0.24, 2, 0.01), M.glow, [0, -0.098, 0.035]);
  J["hip" + s] = hip; J["knee" + s] = knee; J["ankle" + s] = ankle;
}

function buildArm(spine, side, M, J) {
  const s = side > 0 ? "L" : "R";
  const shoulder = addGroup(spine, "shoulder" + s, 0.245 * side, 0.335, 0);
  addMesh(shoulder, new THREE.SphereGeometry(0.088, 40, 28), M.shell, [0.01 * side, 0.01, 0], [1, 0.92, 1]);
  addMesh(shoulder, new THREE.TorusGeometry(0.07, 0.009, 12, 48), M.glow, [0.045 * side, 0, 0], [1, 1, 1], [0, Math.PI / 2, 0]);
  addMesh(shoulder, capsule(0.044, 0.13), M.joint, [0, -0.13, 0]);
  const elbow = addGroup(shoulder, "elbow" + s, 0, -0.245, 0);
  addMesh(elbow, new THREE.SphereGeometry(0.05, 24, 16), M.joint);
  addMesh(elbow, capsule(0.058, 0.12), M.shell, [0, -0.1, 0]);
  addMesh(elbow, new THREE.TorusGeometry(0.052, 0.008, 10, 40), M.glow, [0, -0.18, 0], [1, 1, 1], [Math.PI / 2, 0, 0]);
  const hand = addGroup(elbow, "hand" + s, 0, -0.235, 0);
  addMesh(hand, new THREE.SphereGeometry(0.058, 28, 20), M.glove, [0, -0.02, 0], [0.92, 1.12, 0.78]);
  addMesh(hand, capsule(0.018, 0.035), M.glove, [-0.045 * side, -0.005, 0.025], [1, 1, 1], [0.4, 0, 0.6 * side]);
  J["shoulder" + s] = shoulder; J["elbow" + s] = elbow; J["hand" + s] = hand;
}

function buildTorso(spine, M, J) {
  const profile = [
    [0.12, 0], [0.15, 0.05], [0.19, 0.15], [0.215, 0.25], [0.205, 0.32], [0.16, 0.38], [0.08, 0.415], [0.0, 0.42]
  ].map(([r, y]) => new THREE.Vector2(r, y));
  addMesh(spine, new THREE.LatheGeometry(profile, 64), M.shell, [0, 0, 0], [1, 1, 0.82]);
  addMesh(spine, new THREE.TorusGeometry(0.128, 0.022, 16, 64), M.dark, [0, 0.01, 0], [1, 0.82, 1], [Math.PI / 2, 0, 0]);
  const core = addGroup(spine, "core", 0, 0.245, 0.168);
  addMesh(core, new THREE.CircleGeometry(0.045, 48), M.glow);
  addMesh(core, new THREE.TorusGeometry(0.06, 0.011, 12, 56), M.trim);
  const emblemMat = new THREE.MeshBasicMaterial({ map: J.tex.emblem, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
  const emblem = addMesh(spine, new THREE.PlaneGeometry(0.17, 0.17), emblemMat, [0, 0.25, 0.182], [1, 1, 1], [-0.12, 0, 0]);
  addMesh(spine, new RoundedBoxGeometry(0.2, 0.22, 0.09, 4, 0.04), M.dark, [0, 0.25, -0.15]);
  addMesh(spine, new THREE.CylinderGeometry(0.03, 0.03, 0.16, 20), M.glow, [0, 0.25, -0.197], [1, 1, 0.4]);
  J.core = core; J.reactor = core; J.emblem = emblem;
}

function buildHead(neck, M, J) {
  addMesh(neck, new THREE.CylinderGeometry(0.048, 0.06, 0.08, 32), M.joint, [0, 0.02, 0]);
  const head = addGroup(neck, "head", 0, 0.06, 0);
  const skull = addGroup(head, "skull", 0, 0.245, 0);
  skull.scale.set(1.08, 0.93, 0.97);
  addMesh(skull, new THREE.SphereGeometry(0.3, 72, 48), M.shell);
  addMesh(skull, new THREE.SphereGeometry(0.3018, 72, 40, PHI_START - 0.07, VISOR.phiLen + 0.14, VISOR.thetaStart - 0.07, VISOR.thetaLen + 0.14), M.bezel);
  const visor = addMesh(skull, new THREE.SphereGeometry(0.3036, 96, 48, PHI_START, VISOR.phiLen, VISOR.thetaStart, VISOR.thetaLen), M.visor);

  const ears = [];
  for (const side of [1, -1]) {
    const pod = addGroup(head, "ear" + (side > 0 ? "L" : "R"), 0.322 * side, 0.235, -0.01);
    addMesh(pod, new THREE.CylinderGeometry(0.09, 0.095, 0.075, 48), M.shell, [0, 0, 0], [1, 1, 1], [0, 0, Math.PI / 2]);
    const ring = addMesh(pod, new THREE.TorusGeometry(0.062, 0.013, 12, 48), M.glow.clone(), [0.04 * side, 0, 0], [1, 1, 1], [0, Math.PI / 2, 0]);
    addMesh(pod, new THREE.CylinderGeometry(0.045, 0.045, 0.02, 36), M.dark, [0.042 * side, 0, 0], [1, 1, 1], [0, 0, Math.PI / 2]);
    ears.push(ring);
  }
  const antenna = addGroup(head, "antenna", 0.3, 0.33, -0.02);
  antenna.rotation.z = -0.35;
  addMesh(antenna, new THREE.CylinderGeometry(0.008, 0.012, 0.2, 12), M.dark, [0, 0.1, 0]);
  const tip = addMesh(antenna, new THREE.SphereGeometry(0.026, 20, 14), M.glow.clone(), [0, 0.21, 0]);
  addMesh(skull, new RoundedBoxGeometry(0.05, 0.16, 0.2, 3, 0.022), M.crest, [0, 0.285, -0.03], [1, 1, 1], [0.35, 0, 0]);

  J.head = head; J.skull = skull; J.visor = visor; J.ears = ears; J.antenna = antenna; J.antennaTip = tip;
}

function buildShadow(root) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const grad = g.createRadialGradient(64, 64, 4, 64, 64, 62);
  grad.addColorStop(0, "rgba(0,0,0,0.55)");
  grad.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const mat = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false });
  return addMesh(root, new THREE.PlaneGeometry(0.75, 0.42), mat, [0, 0.002, 0.02], [1, 1, 1], [-Math.PI / 2, 0, 0]);
}

export function buildRobot(faceTexture, themeName) {
  const M = makeMaterials(faceTexture);
  const web = makeWebTexture();
  const J = {
    mats: M,
    tex: {
      web,
      visorWeb: partialWeb(web, PHI_START, VISOR.phiLen, VISOR.thetaStart, VISOR.thetaLen),
      bezelWeb: partialWeb(web, PHI_START - 0.07, VISOR.phiLen + 0.14, VISOR.thetaStart - 0.07, VISOR.thetaLen + 0.14),
      emblem: makeEmblem()
    }
  };
  const root = new THREE.Group();
  root.name = "root";
  J.shadow = buildShadow(root);
  const body = addGroup(root, "body");
  const hips = addGroup(body, "hips", 0, 0.8, 0);
  addMesh(hips, new THREE.SphereGeometry(0.165, 48, 32), M.dark, [0, 0, 0], [1.15, 0.72, 0.92]);
  addMesh(hips, new THREE.TorusGeometry(0.168, 0.016, 14, 64), M.glow, [0, 0.045, 0], [1, 0.92, 1], [Math.PI / 2, 0, 0]);
  buildLeg(hips, 1, M, J);
  buildLeg(hips, -1, M, J);
  const spine = addGroup(hips, "spine", 0, 0.07, 0);
  buildTorso(spine, M, J);
  buildArm(spine, 1, M, J);
  buildArm(spine, -1, M, J);
  const neck = addGroup(spine, "neck", 0, 0.415, 0);
  buildHead(neck, M, J);
  J.root = root; J.body = body; J.hips = hips; J.spine = spine; J.neck = neck;
  J.glowMats = [M.glow, ...J.ears.map((e) => e.material), J.antennaTip.material];
  J.theme = applyTheme(J, themeName);
  return J;
}
