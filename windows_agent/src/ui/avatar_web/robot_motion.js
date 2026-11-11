const JOINTS = [
  "hips.y", "spine.x", "spine.y", "spine.z", "head.x", "head.y", "head.z",
  "shoulderL.x", "shoulderL.y", "shoulderL.z", "elbowL.x", "elbowL.y", "handL.x",
  "shoulderR.x", "shoulderR.y", "shoulderR.z", "elbowR.x", "elbowR.y", "handR.x",
  "hipL.x", "kneeL.x", "ankleL.x", "hipR.x", "kneeR.x", "ankleR.x", "antenna.z", "body.y"
];

const ACTION_MS = { wave: 2200, celebrate: 1800, nod: 1100, shake: 1200, thumbsup: 1800, bow: 1600 };

export class RobotMotion {
  constructor(J) {
    this.J = J;
    this.cur = {};
    for (const k of JOINTS) this.cur[k] = this.read(k);
    this.base = { ...this.cur };
    this.walking = false;
    this.walkPhase = 0;
    this.action = null;
    this.actionStart = 0;
    this.lookTarget = { x: 0, y: 0, until: 0 };
    this.idleLook = { x: 0, y: 0, next: 0 };
    this.rotY = 0;
    this.targetRotY = 0;
  }

  read(k) {
    const [name, axis] = k.split(".");
    const o = this.J[name];
    return axis === "y" && name === "hips" ? o.position.y : o.rotation[axis];
  }

  write(k, v) {
    const [name, axis] = k.split(".");
    const o = this.J[name];
    if (axis === "y" && name === "hips") o.position.y = v;
    else o.rotation[axis] = v;
  }

  play(name) {
    if (!ACTION_MS[name]) return;
    this.action = name;
    this.actionStart = performance.now();
  }

  lookAt(x, y, ms = 1500) {
    this.lookTarget = { x: Math.max(-1, Math.min(1, x)), y: Math.max(-1, Math.min(1, y)), until: performance.now() + ms };
  }

  gaze(now) {
    if (now < this.lookTarget.until) return this.lookTarget;
    if (now > this.idleLook.next) {
      this.idleLook = { x: (Math.random() - 0.5) * 0.9, y: (Math.random() - 0.5) * 0.4, next: now + 2500 + Math.random() * 3500 };
      if (Math.random() < 0.45) this.idleLook.x = this.idleLook.y = 0;
    }
    return this.idleLook;
  }

  update(now, dt, state, level) {
    const p = { ...this.base };
    const t = now / 1000;
    const look = this.gaze(now);
    const side = (s) => (s === "L" ? 1 : -1);

    p["hips.y"] = this.base["hips.y"] + Math.sin(t * 1.7) * 0.006;
    p["spine.x"] = Math.sin(t * 1.7) * 0.02;
    p["spine.z"] = Math.sin(t * 0.6) * 0.015;
    p["head.y"] = look.x * 0.55;
    p["head.x"] = look.y * 0.3 + Math.sin(t * 1.1) * 0.02;
    p["head.z"] = Math.sin(t * 0.8) * 0.03;
    p["antenna.z"] = -0.35 + Math.sin(t * 3.1) * 0.06;
    for (const s of ["L", "R"]) {
      p["shoulder" + s + ".z"] = 0.16 * side(s) + Math.sin(t * 1.7 + (s === "L" ? 0 : 1)) * 0.02 * side(s);
      p["shoulder" + s + ".x"] = 0.05;
      p["elbow" + s + ".x"] = -0.22;
    }

    this.applyState(p, state, t, level, side);
    if (this.walking) this.applyWalk(p, dt, side);
    if (this.action) this.applyAction(p, now, t, side);

    const k = Math.min(1, dt / 110);
    for (const key of JOINTS) {
      this.cur[key] += (p[key] - this.cur[key]) * k;
      this.write(key, this.cur[key]);
    }
    this.rotY += (this.targetRotY - this.rotY) * Math.min(1, dt / 180);
    this.J.root.rotation.y = this.rotY;
    return look;
  }

  applyState(p, state, t, level, side) {
    if (state === "listening") {
      p["head.z"] = 0.17 + Math.sin(t * 2) * 0.02;
      p["head.x"] = -0.05;
      p["shoulderL.z"] = 1.9; p["shoulderL.x"] = -0.35; p["elbowL.x"] = -1.7; p["elbowL.y"] = 0.5;
      p["spine.z"] = -0.03;
      p["antenna.z"] = -0.35 + Math.sin(t * 9) * (0.05 + level * 0.25);
    } else if (state === "thinking") {
      p["head.x"] = -0.14; p["head.z"] = -0.12; p["head.y"] = -0.2;
      p["shoulderR.x"] = -1.05; p["shoulderR.z"] = -0.35; p["elbowR.x"] = -2.05; p["elbowR.y"] = -0.35;
      p["shoulderL.x"] = -0.35; p["elbowL.x"] = -1.2; p["shoulderL.z"] = 0.3;
    } else if (state === "executing") {
      for (const s of ["L", "R"]) {
        p["shoulder" + s + ".x"] = -0.85;
        p["shoulder" + s + ".z"] = 0.12 * side(s);
        p["elbow" + s + ".x"] = -0.9 + Math.sin(t * 16 + (s === "L" ? 0 : 1.7)) * 0.12;
      }
      p["head.x"] = 0.12;
      p["spine.x"] = 0.05;
    } else if (state === "speaking") {
      p["head.x"] += -level * 0.08 + Math.sin(t * 2.6) * 0.03;
      p["head.z"] = Math.sin(t * 1.4) * 0.06;
      for (const s of ["L", "R"]) {
        const ph = t * 1.6 + (s === "L" ? 0 : 1.9);
        p["shoulder" + s + ".x"] = -0.35 + Math.sin(ph) * 0.18;
        p["shoulder" + s + ".z"] = (0.22 + Math.sin(ph * 0.7) * 0.06) * side(s);
        p["elbow" + s + ".x"] = -0.75 + Math.cos(ph) * 0.25 - level * 0.2;
      }
    } else if (state === "error") {
      p["head.x"] = 0.3;
      p["spine.x"] = 0.12;
      for (const s of ["L", "R"]) p["shoulder" + s + ".z"] = 0.05 * side(s);
    } else if (state === "sleep") {
      p["head.x"] = 0.38; p["head.z"] = 0.12; p["head.y"] = 0;
      p["spine.x"] = 0.08 + Math.sin(t * 0.9) * 0.025;
      p["hips.y"] = this.base["hips.y"] - 0.02;
    }
  }

  applyWalk(p, dt, side) {
    this.walkPhase += (dt / 1000) * Math.PI * 2 * 1.55;
    for (const s of ["L", "R"]) {
      const q = this.walkPhase + (s === "L" ? 0 : Math.PI);
      const hip = -0.48 * Math.sin(q);
      const knee = 0.95 * Math.pow(Math.max(0, Math.cos(q)), 1.4);
      p["hip" + s + ".x"] = hip;
      p["knee" + s + ".x"] = knee;
      p["ankle" + s + ".x"] = -(hip + knee) * 0.55;
      p["shoulder" + s + ".x"] = 0.42 * Math.sin(q);
      p["elbow" + s + ".x"] = -0.35 - 0.2 * Math.max(0, -Math.sin(q));
      p["shoulder" + s + ".z"] = 0.1 * side(s);
    }
    p["hips.y"] = this.base["hips.y"] + 0.022 * (Math.abs(Math.cos(this.walkPhase)) - 0.6);
    p["spine.y"] = 0.09 * Math.sin(this.walkPhase);
    p["head.y"] = -this.targetRotY * 0.45;
    p["head.x"] = 0;
  }

  applyAction(p, now, t, side) {
    const el = now - this.actionStart;
    const dur = ACTION_MS[this.action];
    if (el > dur) { this.action = null; return; }
    const env = Math.min(1, el / 250, (dur - el) / 300);
    const mix = (key, v) => { p[key] = p[key] + (v - p[key]) * env; };
    switch (this.action) {
      case "wave":
        mix("shoulderR.z", -2.55); mix("shoulderR.x", -0.15);
        mix("elbowR.x", -0.25); mix("elbowR.y", -0.2);
        mix("handR.x", 0);
        p["shoulderR.z"] += Math.sin(el / 95) * 0.22 * env;
        mix("head.z", -0.1);
        break;
      case "celebrate":
        for (const s of ["L", "R"]) { mix("shoulder" + s + ".z", 2.5 * side(s)); mix("elbow" + s + ".x", -0.3); }
        p["hips.y"] += Math.max(0, Math.sin((el / dur) * Math.PI * 2)) * 0.09 * env;
        mix("head.x", -0.15);
        break;
      case "thumbsup":
        mix("shoulderR.x", -1.35); mix("shoulderR.z", -0.25); mix("elbowR.x", -1.1);
        mix("head.z", 0.12);
        break;
      case "nod":
        p["head.x"] += Math.sin((el / dur) * Math.PI * 4) * 0.22 * env;
        break;
      case "shake":
        p["head.y"] += Math.sin((el / dur) * Math.PI * 5) * 0.35 * env;
        break;
      case "bow":
        mix("spine.x", 0.45); mix("head.x", 0.2);
        break;
    }
  }
}
