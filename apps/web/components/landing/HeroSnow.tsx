"use client";

import * as React from "react";
import s from "./landing.module.css";

type Flake = { x: number; y: number; s: number; vy: number; ph: number };
type Puff = { x: number; y: number; vx: number; vy: number; s: number; life: number };
type Ledge = { key: string; x0: number; y: number; d: Float32Array; max: number; dark: boolean };

const COL = 4;
const GROUND_MAX = 34;
const BASE = 30;
const STEP = 2;
const RADIUS = 26;
const SETTLE = 0.55;

const rnd = (a: number, b: number) => a + Math.random() * (b - a);

function makeLedge(key: string, x0: number, y: number, width: number, max: number, dark = false): Ledge {
  const n = Math.max(2, Math.ceil(width / STEP));
  const d = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const edge = Math.min(i, n - 1 - i) < 2 ? 0.5 : 1;
    d[i] = max * 0.4 * edge * rnd(0.7, 1.1);
  }
  return { key, x0, y, d, max, dark };
}

function textLedges(h1: HTMLElement, ox: number, oy: number): Ledge[] {
  const r = h1.getBoundingClientRect();
  const w = Math.ceil(r.width);
  const h = Math.ceil(r.height);
  if (!w || !h) return [];
  const mask = document.createElement("canvas");
  mask.width = w;
  mask.height = h;
  const ctx = mask.getContext("2d", { willReadFrequently: true });
  if (!ctx) return [];
  const range = document.createRange();
  const walker = document.createTreeWalker(h1, NodeFilter.SHOW_TEXT);
  const out: Ledge[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const el = node.parentElement as HTMLElement;
    const st = getComputedStyle(el);
    ctx.font = `${st.fontStyle} ${st.fontWeight} ${st.fontSize} ${st.fontFamily}`;
    ctx.fillStyle = st.color;
    ctx.textBaseline = "alphabetic";
    const text = node.textContent ?? "";
    let baseline = 0;
    for (let i = 0; i < text.length; i++) {
      if (!text[i].trim()) continue;
      range.setStart(node, i);
      range.setEnd(node, i + 1);
      const b = range.getBoundingClientRect();
      const m = ctx.measureText(text[i]);
      baseline = b.top + m.fontBoundingBoxAscent;
      ctx.fillText(text[i], b.left - r.left, baseline - r.top);
    }
    if (el.classList.contains(s.underline) && text.trim()) {
      const box = el.getBoundingClientRect();
      const y = baseline + (parseFloat(st.textUnderlineOffset) || 0);
      out.push(makeLedge("underline", box.left - r.left + ox, y - r.top + oy, box.width, 6));
    }
  }
  const data = ctx.getImageData(0, 0, w, h).data;
  const filled = (x: number, y: number) => data[(y * w + x) * 4 + 3] > 128;
  type Run = { x0: number; last: number; y0: number; top: number };
  let active: Run[] = [];
  const done: Run[] = [];
  for (let x = 0; x < w; x++) {
    const next: Run[] = [];
    for (let y = 2; y < h; y++) {
      if (!filled(x, y) || filled(x, y - 2)) continue;
      const i = active.findIndex((run) => Math.abs(y - run.y0) <= 1);
      if (i >= 0) {
        const run = active.splice(i, 1)[0];
        run.last = x;
        run.top = Math.min(run.top, y);
        next.push(run);
      } else next.push({ x0: x, last: x, y0: y, top: y });
      y += 2;
    }
    done.push(...active);
    active = next;
  }
  done.push(...active);
  for (const run of done) {
    const width = run.last - run.x0 + 1;
    if (width >= 6) out.push(makeLedge(`t${run.x0}:${run.top}:${width}`, run.x0 + ox, run.top + oy, width, 6));
  }
  return out;
}

function startSnow(cv: HTMLCanvasElement) {
  const sec = cv.parentElement as HTMLElement;
  const ctx = cv.getContext("2d");
  if (!ctx) return () => undefined;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let W = 0;
  let H = 0;
  let pile: number[] = [];
  let ledges: Ledge[] = [];
  const flakes: Flake[] = [];
  const puffs: Puff[] = [];
  let raf = 0;
  let last = 0;
  let visible = true;
  let pending = 0;
  const mouse = { x: -999, y: -999, px: -999, py: -999, press: false };

  const newFlake = (anywhere: boolean): Flake => ({
    x: rnd(0, W),
    y: anywhere ? rnd(0, H - BASE) : rnd(-12, 0),
    s: [3, 4, 4, 5, 6][Math.floor(Math.random() * 5)],
    vy: rnd(0.45, 1.05),
    ph: rnd(0, 6.28),
  });

  const rebuild = () => {
    pending = 0;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const sr = sec.getBoundingClientRect();
    const w = sec.clientWidth;
    const h = sec.clientHeight;
    if (!w || !h) return;
    if (w !== W || !pile.length) {
      const n = Math.ceil(w / COL);
      const old = pile;
      pile = Array.from({ length: n }, (_, i) =>
        old.length
          ? old[Math.min(old.length - 1, Math.floor((i * old.length) / n))]
          : 6 + Math.max(0, 1 - Math.min(i, n - i) / (n * 0.22)) * 16 + Math.sin(i * 0.21) * 3 + Math.sin(i * 0.07) * 4
      );
    }
    W = w;
    H = h;
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const next: Ledge[] = [];
    const rel = (el: Element) => {
      const b = el.getBoundingClientRect();
      return { x: b.left - sr.left, y: b.top - sr.top, w: b.width };
    };
    const h1 = sec.querySelector(`.${s.h1}`) as HTMLElement | null;
    if (h1) {
      const b = rel(h1);
      next.push(...textLedges(h1, b.x, b.y));
    }
    const img = sec.querySelector(`.${s.heroImg}`);
    if (img) {
      const b = rel(img);
      next.push(makeLedge("box", b.x, b.y, b.w, 12));
    }
    const card = sec.querySelector(`.${s.heroCard}`);
    if (card) {
      const b = rel(card);
      next.push(makeLedge("card", b.x, b.y, b.w, 5));
    }
    sec.querySelectorAll(`.${s.tile}`).forEach((tile, i) => {
      const b = rel(tile);
      next.push(makeLedge(`tile${i}`, b.x, b.y, b.w, 5, tile.classList.contains(s.tileDark)));
    });
    const old = new Map(ledges.map((l) => [l.key, l]));
    ledges = next.map((l) => {
      const prev = old.get(l.key);
      return prev && prev.d.length === l.d.length ? { ...l, d: prev.d } : l;
    });
    if (!still) {
      const want = Math.round(w / 11);
      while (flakes.length < want) flakes.push(newFlake(true));
      flakes.length = want;
    }
    draw();
  };

  const schedule = () => {
    if (!pending) pending = requestAnimationFrame(rebuild);
  };

  const ledgeAt = (l: Ledge, x: number) => {
    const i = Math.floor((x - l.x0) / STEP);
    return i >= 0 && i < l.d.length ? i : -1;
  };

  const mound = (l: Ledge, i: number, size: number) => {
    for (let k = -2; k <= 2; k++) {
      const j = i + k;
      if (j >= 0 && j < l.d.length) l.d[j] = Math.min(l.max, l.d[j] + size * 0.8 * (1 - Math.abs(k) / 3));
    }
  };

  const smooth = (l: Ledge) => {
    const d = l.d;
    for (let i = 0; i < d.length - 1; i++) {
      const diff = d[i] - d[i + 1];
      if (Math.abs(diff) > 2) {
        d[i] -= diff * 0.2;
        d[i + 1] += diff * 0.2;
      }
    }
    d[0] = Math.min(d[0], d[1] * 0.6);
    d[d.length - 1] = Math.min(d[d.length - 1], d[d.length - 2] * 0.6);
  };

  const puff = (x: number, y: number, dx: number) => {
    if (puffs.length < 300) puffs.push({ x, y, vx: dx * 0.06 + rnd(-0.6, 0.6), vy: -rnd(0.6, 1.2), s: Math.random() < 0.5 ? 2 : 3, life: 1 });
  };

  const clear = () => {
    const dx = mouse.x - mouse.px;
    const dy = mouse.y - mouse.py;
    const speed = Math.min(40, Math.hypot(dx, dy));
    mouse.px = mouse.x;
    mouse.py = mouse.y;
    if (speed < 0.5 && !mouse.press) return;
    const amount = 0.6 + Math.max(speed, mouse.press ? 6 : 0) * 0.15;
    mouse.press = false;
    for (const l of ledges) {
      if (mouse.x < l.x0 - RADIUS || mouse.x > l.x0 + l.d.length * STEP + RADIUS || Math.abs(mouse.y - l.y) > RADIUS + l.max) continue;
      for (let i = 0; i < l.d.length; i++) {
        if (l.d[i] <= 0.2) continue;
        const cx = l.x0 + i * STEP + 1;
        const dist = Math.hypot(cx - mouse.x, l.y - l.d[i] / 2 - mouse.y);
        if (dist > RADIUS) continue;
        const take = Math.min(l.d[i], (1 - dist / RADIUS) * amount);
        l.d[i] -= take;
        if (Math.random() < take * 0.5) puff(cx, l.y - l.d[i], dx);
      }
    }
    const ground = H - BASE;
    if (mouse.y < ground - GROUND_MAX - RADIUS || mouse.y > H + 10) return;
    const c = Math.floor(mouse.x / COL);
    const reach = Math.ceil(RADIUS / COL);
    for (let k = -reach; k <= reach; k++) {
      const i = c + k;
      if (i < 0 || i >= pile.length || pile[i] <= 0.5) continue;
      const take = Math.min(pile[i], (1 - Math.abs(k) / (reach + 1)) * (1 + speed * 0.12));
      pile[i] -= take;
      if (Math.random() < take * 0.35) puff(i * COL + rnd(0, COL), ground - pile[i], dx);
    }
  };

  function draw() {
    if (!ctx) return;
    ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      const x = Math.round(f.x);
      const y = Math.round(f.y);
      ctx.fillStyle = "rgba(122, 160, 196, 0.45)";
      ctx.fillRect(x + 1, y + 1, f.s, f.s);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(x, y, f.s, f.s);
    }
    const ground = H - BASE;
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, ground, W, BASE);
    for (let i = 0; i < pile.length; i++) {
      const h = Math.round(pile[i] / 2) * 2;
      if (h > 0) ctx.fillRect(i * COL, ground - h, COL, h + BASE);
    }
    for (let i = 0; i < pile.length; i++) {
      const h = Math.round(pile[i] / 2) * 2;
      ctx.fillStyle = "#9CC0E0";
      ctx.fillRect(i * COL, ground - h - 2, COL, 2);
      ctx.fillStyle = "#E8F1F8";
      ctx.fillRect(i * COL, ground - h, COL, 3);
    }
    for (const l of ledges) {
      for (let i = 0; i < l.d.length; i++) {
        const h = Math.round(l.d[i] / 2) * 2;
        if (h <= 0) continue;
        const x = Math.round(l.x0) + i * STEP;
        const y = Math.round(l.y);
        if (!l.dark) {
          ctx.fillStyle = "#9CC0E0";
          ctx.fillRect(x, y - h - 1, STEP, 1);
        }
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(x, y - h, STEP, h);
      }
    }
    for (const p of puffs) {
      ctx.globalAlpha = Math.max(0, p.life);
      ctx.fillStyle = "rgba(122, 160, 196, 0.45)";
      ctx.fillRect(Math.round(p.x) + 1, Math.round(p.y) + 1, p.s, p.s);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(Math.round(p.x), Math.round(p.y), p.s, p.s);
    }
    ctx.globalAlpha = 1;
  }

  const step = (t: number) => {
    raf = requestAnimationFrame(step);
    if (!visible || document.hidden) {
      last = t;
      return;
    }
    const k = Math.min(3, (t - (last || t)) / 16.67);
    last = t;
    clear();
    const ground = H - BASE;
    for (const f of flakes) {
      const prevBottom = f.y + f.s;
      f.ph += 0.02 * k;
      f.x += Math.sin(f.ph) * 0.35 * k;
      f.y += f.vy * k;
      if (f.x < -10) f.x = W + 5;
      else if (f.x > W + 10) f.x = -5;
      const bottom = f.y + f.s;
      const cx = f.x + f.s / 2;
      let settled = false;
      for (const l of ledges) {
        const i = ledgeAt(l, cx);
        if (i < 0) continue;
        const surface = l.y - l.d[i];
        if (prevBottom < surface && bottom >= surface && Math.random() < SETTLE) {
          mound(l, i, f.s);
          settled = true;
          break;
        }
      }
      if (!settled) {
        const c = Math.min(pile.length - 1, Math.max(0, Math.floor(f.x / COL)));
        if (bottom >= ground - pile[c]) {
          if (Math.random() < 0.7) {
            for (let j = -3; j <= 3; j++) {
              const i = c + j;
              if (i >= 0 && i < pile.length && pile[i] < GROUND_MAX) pile[i] = Math.min(GROUND_MAX, pile[i] + f.s * 0.9 * (1 - Math.abs(j) / 4));
            }
          }
          settled = true;
        }
      }
      if (settled) Object.assign(f, newFlake(false));
    }
    for (let i = puffs.length - 1; i >= 0; i--) {
      const p = puffs[i];
      p.vy += 0.1 * k;
      p.x += p.vx * k;
      p.y += p.vy * k;
      p.life -= 0.017 * k;
      if (p.life <= 0 || p.y > H) puffs.splice(i, 1);
    }
    for (const l of ledges) smooth(l);
    for (let i = 0; i < pile.length - 1; i++) {
      const diff = pile[i] - pile[i + 1];
      if (Math.abs(diff) > 3) {
        pile[i] -= diff * 0.2;
        pile[i + 1] += diff * 0.2;
      }
    }
    draw();
  };

  const point = (e: PointerEvent) => {
    const r = sec.getBoundingClientRect();
    mouse.x = e.clientX - r.left;
    mouse.y = e.clientY - r.top;
    if (mouse.px < -900) {
      mouse.px = mouse.x;
      mouse.py = mouse.y;
    }
  };
  const down = (e: PointerEvent) => {
    point(e);
    mouse.press = true;
  };
  const leave = () => {
    mouse.x = mouse.y = mouse.px = mouse.py = -999;
  };

  rebuild();
  const ro = new ResizeObserver(schedule);
  ro.observe(sec);
  sec.querySelectorAll(`.${s.h1}, .${s.heroCard}`).forEach((el) => ro.observe(el));
  const io = new IntersectionObserver((entries) => {
    visible = entries[0].isIntersecting;
  });
  io.observe(sec);
  document.fonts?.ready.then(schedule);
  if (!still) {
    sec.addEventListener("pointermove", point);
    sec.addEventListener("pointerdown", down);
    sec.addEventListener("pointerleave", leave);
    raf = requestAnimationFrame(step);
  }
  return () => {
    cancelAnimationFrame(raf);
    cancelAnimationFrame(pending);
    ro.disconnect();
    io.disconnect();
    sec.removeEventListener("pointermove", point);
    sec.removeEventListener("pointerdown", down);
    sec.removeEventListener("pointerleave", leave);
  };
}

export default function HeroSnow() {
  const ref = React.useRef<HTMLCanvasElement>(null);
  React.useEffect(() => (ref.current ? startSnow(ref.current) : undefined), []);
  return <canvas ref={ref} className={s.snow} style={{ zIndex: 3 }} aria-hidden="true" />;
}
