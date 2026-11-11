import * as THREE from "three";

const W = 512, H = 300;
const EYE_Y = 128, EYE_DX = 92, EYE_W = 70, EYE_H = 100;

function roundRect(g, x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}

export class RobotFace {
  constructor() {
    this.canvas = document.createElement("canvas");
    this.canvas.width = W;
    this.canvas.height = H;
    this.g = this.canvas.getContext("2d");
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.anisotropy = 4;
    this.color = "#00e5ff";
    this.expression = "neutral";
    this.gaze = { x: 0, y: 0 };
    this.blink = 0;
    this.nextBlink = 2000;
    this.level = 0;
  }

  update(t, dt, s) {
    const g = this.g;
    this.color = s.color;
    this.expression = s.expression;
    this.eyeStyle = s.eyeStyle || "anime";
    this.gaze.x += (s.gazeX - this.gaze.x) * Math.min(1, dt / 120);
    this.gaze.y += (s.gazeY - this.gaze.y) * Math.min(1, dt / 120);
    this.level += (s.level - this.level) * Math.min(1, dt / 50);
    this.updateBlink(dt);

    g.clearRect(0, 0, W, H);
    g.save();
    g.shadowColor = this.color;
    g.shadowBlur = 22;
    g.fillStyle = this.color;
    g.strokeStyle = this.color;
    g.lineCap = "round";
    g.lineJoin = "round";
    const fn = this["draw_" + this.expression] || this.draw_neutral;
    fn.call(this, g, t);
    g.restore();
    if (s.blush) this.drawBlush(g);
    if (s.mouth) this.drawMouth(g, t);
    if (s.waves) this.drawWaves(g, t);
    if (s.dots) this.drawDots(g, t);
    if (s.zzz) this.drawZzz(g, t);
    this.texture.needsUpdate = true;
  }

  updateBlink(dt) {
    this.nextBlink -= dt;
    if (this.nextBlink <= 0) {
      this.blink = 1;
      this.nextBlink = 2200 + Math.random() * 3800;
    }
    this.blink = Math.max(0, this.blink - dt / 140);
  }

  eyeCenters() {
    const ox = this.gaze.x * 26, oy = this.gaze.y * 16;
    return [[W / 2 - EYE_DX + ox, EYE_Y + oy], [W / 2 + EYE_DX + ox, EYE_Y + oy]];
  }

  drawEye(g, cx, cy, w, h, highlight = true) {
    const open = 1 - Math.sin(Math.min(1, this.blink) * Math.PI) * 0.92;
    if (this.eyeStyle === "lens") return this.drawLens(g, cx, cy, w, h, open);
    if (this.eyeStyle === "slit") return this.drawSlit(g, cx, cy, w, h, open);
    const hh = Math.max(8, h * open);
    const grad = g.createLinearGradient(0, cy - hh / 2, 0, cy + hh / 2);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.35, this.color);
    grad.addColorStop(1, this.color);
    g.fillStyle = grad;
    roundRect(g, cx - w / 2, cy - hh / 2, w, hh, w / 2);
    g.fill();
    if (highlight && open > 0.5) {
      g.save();
      g.shadowBlur = 0;
      g.fillStyle = "rgba(255,255,255,0.95)";
      g.beginPath();
      g.ellipse(cx - w * 0.18, cy - hh * 0.2, w * 0.16, hh * 0.12, -0.4, 0, Math.PI * 2);
      g.fill();
      g.beginPath();
      g.arc(cx + w * 0.16, cy + hh * 0.18, w * 0.07, 0, Math.PI * 2);
      g.fill();
      g.restore();
    }
  }

  // Armour-style eyes: glowing slits, inner corners tilted down.
  drawSlit(g, cx, cy, w, h, open) {
    const s = cx < W / 2 ? 1 : -1;
    const sw = w * 1.3, sh = Math.max(6, h * 0.5 * open);
    g.save();
    g.translate(cx, cy);
    g.rotate(0.14 * s);
    const grad = g.createLinearGradient(0, -sh / 2, 0, sh / 2);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.55, this.color);
    grad.addColorStop(1, this.color);
    g.fillStyle = grad;
    roundRect(g, -sw / 2, -sh / 2, sw, sh, sh * 0.45);
    g.fill();
    g.restore();
  }

  // Web-suit eyes: big white teardrop lenses rimmed in the state colour.
  drawLens(g, cx, cy, w, h, open) {
    const s = cx < W / 2 ? 1 : -1;
    const lw = w * 1.45, lh = h * 1.05;
    g.save();
    g.translate(cx + s * 6, cy);
    g.scale(s, Math.max(0.08, open));
    g.beginPath();
    g.moveTo(lw * 0.42, lh * 0.36);
    g.bezierCurveTo(lw * 0.05, lh * 0.52, -lw * 0.52, lh * 0.22, -lw * 0.5, -lh * 0.12);
    g.bezierCurveTo(-lw * 0.48, -lh * 0.5, lw * 0.12, -lh * 0.56, lw * 0.42, lh * 0.36);
    g.closePath();
    const grad = g.createLinearGradient(0, -lh / 2, 0, lh / 2);
    grad.addColorStop(0, "#ffffff");
    grad.addColorStop(0.72, "#ffffff");
    grad.addColorStop(1, this.color);
    g.fillStyle = grad;
    g.fill();
    g.lineWidth = 7;
    g.strokeStyle = this.color;
    g.stroke();
    g.restore();
  }

  draw_neutral(g) {
    for (const [x, y] of this.eyeCenters()) this.drawEye(g, x, y, EYE_W, EYE_H);
  }

  draw_wide(g) {
    for (const [x, y] of this.eyeCenters()) this.drawEye(g, x, y, EYE_W * 1.12, EYE_H * 1.12);
  }

  draw_happy(g) {
    g.lineWidth = 17;
    for (const [x, y] of this.eyeCenters()) {
      g.beginPath();
      g.arc(x, y + 22, 36, Math.PI * 1.12, Math.PI * 1.88);
      g.stroke();
    }
  }

  draw_focused(g) {
    for (const [x, y] of this.eyeCenters()) {
      this.drawEye(g, x, y + 6, EYE_W * 1.05, EYE_H * 0.5, false);
    }
    g.lineWidth = 8;
    const [[lx, ly], [rx, ry]] = this.eyeCenters();
    g.beginPath(); g.moveTo(lx - 38, ly - 44); g.lineTo(lx + 30, ly - 32); g.stroke();
    g.beginPath(); g.moveTo(rx + 38, ry - 44); g.lineTo(rx - 30, ry - 32); g.stroke();
  }

  draw_thinking(g) {
    const [[lx, ly], [rx, ry]] = this.eyeCenters();
    this.drawEye(g, lx, ly, EYE_W * 0.95, EYE_H * 0.95);
    this.drawEye(g, rx, ry - 4, EYE_W * 0.95, EYE_H * 0.7);
  }

  draw_sad(g) {
    g.lineWidth = 15;
    for (const [x, y] of this.eyeCenters()) {
      g.beginPath();
      g.arc(x, y - 6, 34, Math.PI * 0.15, Math.PI * 0.85);
      g.stroke();
    }
  }

  draw_sleep(g) {
    g.lineWidth = 13;
    for (const [x, y] of this.eyeCenters()) {
      g.beginPath();
      g.arc(x, y - 10, 30, Math.PI * 0.2, Math.PI * 0.8);
      g.stroke();
    }
  }

  draw_wink(g) {
    const [[lx, ly], [rx, ry]] = this.eyeCenters();
    this.drawEye(g, lx, ly, EYE_W, EYE_H);
    g.lineWidth = 16;
    g.beginPath();
    g.arc(rx, ry + 20, 34, Math.PI * 1.15, Math.PI * 1.85);
    g.stroke();
  }

  drawBlush(g) {
    g.save();
    g.fillStyle = "rgba(255, 110, 170, 0.55)";
    g.shadowColor = "rgba(255, 110, 170, 0.9)";
    g.shadowBlur = 18;
    for (const x of [W / 2 - EYE_DX - 52, W / 2 + EYE_DX + 52]) {
      g.beginPath();
      g.ellipse(x, EYE_Y + 70, 30, 13, 0, 0, Math.PI * 2);
      g.fill();
    }
    g.restore();
  }

  drawMouth(g, t) {
    const lv = this.level;
    const w = 46 + lv * 34;
    const h = 7 + lv * 46;
    g.save();
    g.shadowColor = this.color;
    g.shadowBlur = 16;
    g.fillStyle = this.color;
    roundRect(g, W / 2 - w / 2, 236 - h / 2, w, h, Math.min(w, h) / 2);
    g.fill();
    g.restore();
  }

  drawWaves(g, t) {
    g.save();
    g.shadowColor = this.color;
    g.shadowBlur = 12;
    g.fillStyle = this.color;
    const n = 9;
    for (let i = 0; i < n; i++) {
      const k = Math.sin(t / 140 + i * 0.9) * 0.5 + 0.5;
      const h = 6 + (this.level * 52 + 6) * k * (1 - Math.abs(i - (n - 1) / 2) / n);
      roundRect(g, W / 2 - (n * 14) / 2 + i * 14, 240 - h / 2, 8, h, 4);
      g.fill();
    }
    g.restore();
  }

  drawDots(g, t) {
    g.save();
    g.shadowColor = this.color;
    g.shadowBlur = 12;
    g.fillStyle = this.color;
    for (let i = 0; i < 3; i++) {
      const a = (Math.sin(t / 180 - i * 0.8) + 1) / 2;
      g.globalAlpha = 0.35 + a * 0.65;
      g.beginPath();
      g.arc(W / 2 - 30 + i * 30, 240 - a * 8, 8, 0, Math.PI * 2);
      g.fill();
    }
    g.restore();
  }

  drawZzz(g, t) {
    g.save();
    g.fillStyle = this.color;
    g.shadowColor = this.color;
    g.shadowBlur = 10;
    g.font = "bold 34px Segoe UI, sans-serif";
    for (let i = 0; i < 3; i++) {
      const p = ((t / 2200) + i / 3) % 1;
      g.globalAlpha = Math.sin(p * Math.PI);
      g.font = `bold ${22 + i * 8}px Segoe UI, sans-serif`;
      g.fillText("z", W / 2 + 120 + p * 40, 90 - p * 60);
    }
    g.restore();
  }
}
