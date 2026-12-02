/**
 * MATRIX HALO — Zero-Flicker Bucketed Matrix-Rain & Unified Border Motion Scheduler.
 *
 * Invariants:
 *  1. Motion is ON by default regardless of OS prefers-reduced-motion.
 *  2. Single shared rAF loop drives both Matrix Rain and Nodes 2.0 SVG border offsets.
 *  3. Backing canvas is allocated in 256px quantized buckets and clipped cleanly so
 *     dragging node borders never reallocates or resets drop positions.
 */

export const RAIN_CONFIG = Object.freeze({
  glyphs: "アカサタナハマヤラワイキシチニヒミリヰウクスツヌフムユルエケセテネヘメレヱオコソトノホモヨロヲ0123456789",
  cell: 16,
  font: "bold 14px monospace",
  columnPitch: 15,
  trailLength: 8,
  trailPitch: 14,
  headAlpha: 0.28,
  alphaStep: 0.032,
  minSpeed: 30,
  maxSpeed: 108,
  zoomGate: 0.35,
  maxDt: 0.05,
  maxDpr: 2,
  bucketStep: 256,
  minBucketW: 512,
  minBucketH: 1024,
});

const SCHEDULER_SYM = Symbol.for("matrix.halo.scheduler");
const MOTION_MODE_SYM = Symbol.for("matrix.halo.motion.mode");
const ATLAS_CACHE = new Map();

export function isVueNodesMode() {
  return Boolean(globalThis.LiteGraph?.vueNodesMode);
}

export function getMotionMode() {
  return globalThis[MOTION_MODE_SYM] || "on";
}

export function isMotionAllowed() {
  const mode = getMotionMode();
  if (mode === "off") return false;
  if (mode === "system") {
    return !globalThis.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  }
  return true;
}

export function setMotionMode(mode) {
  const valid = mode === "off" || mode === "system" ? mode : "on";
  globalThis[MOTION_MODE_SYM] = valid;
  const sched = globalThis[SCHEDULER_SYM];
  if (sched) {
    if (isMotionAllowed()) sched.wake();
    else sched.stop();
  }
}

function getAtlas(colorHex) {
  let atlas = ATLAS_CACHE.get(colorHex);
  if (atlas) return atlas;
  const { glyphs, cell, font } = RAIN_CONFIG;
  const canvas = document.createElement("canvas");
  canvas.width = glyphs.length * cell;
  canvas.height = cell;
  const ctx = canvas.getContext("2d");
  ctx.font = font;
  ctx.textBaseline = "top";
  ctx.fillStyle = colorHex;
  for (let i = 0; i < glyphs.length; i++) {
    ctx.fillText(glyphs[i], i * cell + 2, 1);
  }
  atlas = { canvas, count: glyphs.length, cell };
  ATLAS_CACHE.set(colorHex, atlas);
  return atlas;
}

export function getScheduler() {
  if (globalThis[SCHEDULER_SYM]) return globalThis[SCHEDULER_SYM];

  const clients = new Set();
  let rafId = null;
  let lastTs = null;

  const hasEligible = () => {
    if (document.hidden || !isMotionAllowed()) return false;
    for (const c of clients) {
      if (c.isEligible()) return true;
    }
    return false;
  };

  const stop = () => {
    if (rafId != null) cancelAnimationFrame(rafId);
    rafId = null;
    lastTs = null;
  };

  const tick = (ts) => {
    rafId = null;
    const now = Number.isFinite(ts) ? ts : performance.now();
    const dt = lastTs == null ? 0.016 : Math.min(RAIN_CONFIG.maxDt, Math.max(0, (now - lastTs) / 1000));
    lastTs = now;
    let activeCount = 0;
    const dirtyApps = new Set();
    for (const client of clients) {
      if (!client.isEligible()) continue;
      activeCount++;
      client.step(dt, now);
      if (client.needsClassicRedraw?.()) dirtyApps.add(client.app);
    }
    for (const app of dirtyApps) app?.canvas?.setDirty?.(true, true);
    if (activeCount > 0 && !document.hidden && isMotionAllowed()) {
      rafId = requestAnimationFrame(tick);
    } else {
      lastTs = null;
    }
  };

  const wake = () => {
    if (rafId == null && hasEligible()) {
      rafId = requestAnimationFrame(tick);
    }
  };

  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : wake()));
  for (const ev of ["wheel", "pointerup", "resize"]) {
    window.addEventListener(ev, wake, { passive: true, capture: true });
  }

  const scheduler = {
    register(client) {
      clients.add(client);
      client.step(0, performance.now());
      wake();
      return () => {
        clients.delete(client);
        if (!hasEligible()) stop();
      };
    },
    wake,
    stop,
  };
  globalThis[SCHEDULER_SYM] = scheduler;
  return scheduler;
}

function quantize(val, minBucket) {
  const step = RAIN_CONFIG.bucketStep;
  return Math.max(minBucket, Math.ceil(val / step) * step);
}

export function createNodeMotion({ app, node, getColor, alphaScale = 0.9, onBorderFrame = null }) {
  const canvas = document.createElement("canvas");
  canvas.className = "matrix-halo-rain";
  canvas.setAttribute("aria-hidden", "true");
  const ctx = canvas.getContext("2d");

  let viewW = 0;
  let viewH = 0;
  let bucketW = 0;
  let bucketH = 0;
  let dpr = 1;
  let drops = [];

  const ensureCols = (targetW, targetH, initial) => {
    const needed = Math.max(5, Math.floor((targetW - 10) / RAIN_CONFIG.columnPitch));
    while (drops.length < needed) {
      const i = drops.length;
      drops.push({
        x: 5 + i * RAIN_CONFIG.columnPitch,
        y: initial ? Math.random() * (targetH + 40) - 40 : -Math.random() * 80,
        speed: RAIN_CONFIG.minSpeed + Math.random() * (RAIN_CONFIG.maxSpeed - RAIN_CONFIG.minSpeed),
        phase: Math.floor(Math.random() * RAIN_CONFIG.glyphs.length),
      });
    }
  };

  const syncSize = (w, h) => {
    const targetW = Math.max(80, Math.round(w || 0));
    const targetH = Math.max(60, Math.round(h || 0));
    const initial = bucketW === 0;
    viewW = targetW;
    viewH = targetH;

    const nextDpr = Math.min(window.devicePixelRatio || 1, RAIN_CONFIG.maxDpr);
    const needGrowW = targetW > bucketW;
    const needGrowH = targetH > bucketH;

    if (initial || needGrowW || needGrowH || nextDpr !== dpr) {
      dpr = nextDpr;
      bucketW = Math.max(bucketW, quantize(targetW, RAIN_CONFIG.minBucketW));
      bucketH = Math.max(bucketH, quantize(targetH, RAIN_CONFIG.minBucketH));
      canvas.width = Math.round(bucketW * dpr);
      canvas.height = Math.round(bucketH * dpr);
      canvas.style.width = `${bucketW}px`;
      canvas.style.height = `${bucketH}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ensureCols(bucketW, bucketH, initial);
      drawRain(0);
    } else {
      ensureCols(viewW, viewH, false);
    }
  };

  const drawRain = (dt) => {
    if (!bucketW || !bucketH) {
      syncSize(node.size?.[0] || 428, node.size?.[1] || 440);
      return;
    }
    const atlas = getAtlas(getColor());
    const { cell, trailLength, trailPitch, headAlpha, alphaStep } = RAIN_CONFIG;
    const drawW = Math.min(viewW || bucketW, bucketW);
    const drawH = Math.min(viewH || bucketH, bucketH);
    const activeCols = Math.min(drops.length, Math.max(5, Math.floor((drawW - 10) / RAIN_CONFIG.columnPitch)));

    ctx.clearRect(0, 0, bucketW, bucketH);

    for (let i = 0; i < activeCols; i++) {
      const d = drops[i];
      if (dt > 0) {
        d.y += d.speed * dt;
        if (d.y - trailLength * trailPitch > drawH + 20) {
          d.y = -Math.random() * 44;
          d.phase = (d.phase + 5) % atlas.count;
        }
      }
      const headTick = Math.floor(d.y / 24);
      for (let k = 0; k < trailLength; k++) {
        const yy = d.y - k * trailPitch;
        if (yy < -cell || yy > drawH + cell) continue;
        const alpha = (headAlpha - k * alphaStep) * alphaScale;
        if (alpha <= 0.005) continue;
        ctx.globalAlpha = alpha;
        const gIdx = (((d.phase + k + headTick) % atlas.count) + atlas.count) % atlas.count;
        ctx.drawImage(atlas.canvas, gIdx * cell, 0, cell, cell, d.x, yy, cell, cell);
      }
    }
    ctx.globalAlpha = 1;
  };

  const isEligible = () => {
    if (node._matrixHaloRemoved || node.flags?.collapsed) return false;
    const scale = app?.canvas?.ds?.scale ?? 1;
    if (scale < RAIN_CONFIG.zoomGate) return false;
    if (!isVueNodesMode()) {
      const visible = app?.canvas?.visible_nodes;
      if (Array.isArray(visible) && !visible.includes(node)) return false;
    }
    return true;
  };

  const client = {
    app,
    isEligible,
    step(dt, now) {
      drawRain(dt);
      if (isVueNodesMode()) {
        onBorderFrame?.(now);
      }
    },
    needsClassicRedraw: () => !isVueNodesMode(),
  };

  const unregister = getScheduler().register(client);

  return {
    canvas,
    syncSize,
    compositeClassic(targetCtx, w, h) {
      syncSize(w, h);
      const sw = Math.min(canvas.width, Math.round(w * dpr));
      const sh = Math.min(canvas.height, Math.round(h * dpr));
      if (sw > 0 && sh > 0) {
        targetCtx.drawImage(canvas, 0, 0, sw, sh, 0, 0, w, h);
      }
    },
    redrawOnce: () => {
      drawRain(0);
      if (isVueNodesMode()) onBorderFrame?.(performance.now());
    },
    wake: () => getScheduler().wake(),
    destroy: () => {
      node._matrixHaloRemoved = true;
      unregister();
      canvas.remove();
    },
  };
}
