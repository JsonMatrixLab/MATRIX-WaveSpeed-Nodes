/**
 * MATRIX HALO — Reusable Swiss Matte Shell for ComfyUI Classic 1.0 & Nodes 2.0.
 *
 * Shared across independent node packs via global Symbol registries so multiple packs
 * can coexist cleanly with one MutationObserver and one rAF motion loop.
 */

import { app } from "../../scripts/app.js";
import { createNodeMotion, isMotionAllowed, isVueNodesMode, setMotionMode } from "./halo_rain.mjs";

export const HALO_DEFAULTS = Object.freeze({
  minWidth: 404,
  defaultWidth: 432,
  promptMinHeight: 96,
  defaultExtraPrompt: 36,
  periodMs: 12000,
  periodRevMs: 15500,
  alphaScale: 0.90,
  accentHex: "#2abc60",
  rainHex: "#00e650",
  headerBg: "#0e0f10",
  bodyBg: "#090a0b",
  titleColor: "#f2f2f3",
  keyEndpoint: "/matrix-wavespeed/key",
});

const NODE_SPECS_SYM = Symbol.for("matrix.halo.node.specs");
const OBSERVER_SYM = Symbol.for("matrix.halo.vue.observer");
const SETTINGS_SYM = Symbol.for("matrix.halo.settings.registered");
const KEY_CACHE_SYM = Symbol.for("matrix.halo.key.cache");
const COLOR_SYM = Symbol.for("matrix.halo.v3.color");
const BGCOLOR_SYM = Symbol.for("matrix.halo.v3.bgcolor");
const HOOKED_SYM = Symbol.for("matrix.halo.v3.hooked");
const HUD_SYM = Symbol.for("matrix.halo.v3.hud");
const MOTION_SYM = Symbol.for("matrix.halo.v3.motion");
const BORDER_SYM = Symbol.for("matrix.halo.v3.border");
const BODY_RO_SYM = Symbol.for("matrix.halo.v3.bodyRo");

function getSpecMap() {
  return (globalThis[NODE_SPECS_SYM] ||= new Map());
}

function getKeyStore(endpoint) {
  const map = (globalThis[KEY_CACHE_SYM] ||= new Map());
  if (!map.has(endpoint)) {
    map.set(endpoint, { status: { configured: false, source: "none", masked: "" }, loaded: false });
  }
  return map.get(endpoint);
}

export async function fetchKeyStatus(endpoint = HALO_DEFAULTS.keyEndpoint) {
  const entry = getKeyStore(endpoint);
  try {
    const res = await fetch(endpoint, { cache: "no-store" });
    if (res.ok) {
      entry.status = await res.json();
      entry.loaded = true;
    }
  } catch { /* ignore transient */ }
  window.dispatchEvent(new CustomEvent("matrix:halo-key-changed", { detail: { endpoint, status: entry.status } }));
  return entry.status;
}

export async function saveKey(apiKey, endpoint = HALO_DEFAULTS.keyEndpoint) {
  const res = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ api_key: apiKey }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Save failed");
  const entry = getKeyStore(endpoint);
  entry.status = data;
  entry.loaded = true;
  window.dispatchEvent(new CustomEvent("matrix:halo-key-changed", { detail: { endpoint, status: data } }));
  return data;
}

export async function clearKey(endpoint = HALO_DEFAULTS.keyEndpoint) {
  const res = await fetch(endpoint, { method: "DELETE" });
  const entry = getKeyStore(endpoint);
  if (res.ok) {
    entry.status = await res.json();
    entry.loaded = true;
    window.dispatchEvent(new CustomEvent("matrix:halo-key-changed", { detail: { endpoint, status: entry.status } }));
  }
  return entry.status;
}

export function findWidget(node, name) {
  if (!Array.isArray(node?.widgets)) return null;
  return (
    node.widgets.find((w) => w?.name === name) ||
    node.widgets.find((w) => typeof w?.name === "string" && w.name.endsWith(`.${name}`)) ||
    null
  );
}

export function setCanonicalWidget(node, widget, value) {
  if (!widget || widget.value === value) return;
  widget.value = value;
  try {
    widget.callback?.(value, app?.canvas, node, [0, 0], null);
  } catch {
    try { widget.callback?.(value); } catch { /* ignore */ }
  }
  node.setDirtyCanvas?.(true, true);
}

export function hideCanonicalWidgetsForClassic(node) {
  if (!Array.isArray(node?.widgets)) return;
  for (const w of node.widgets) {
    if (!w || w.name === "matrix_halo_hud" || w._mhClassicHidden) continue;
    w._mhClassicHidden = true;
    w.computeSize = () => [0, -4];
    w.draw = () => {};
    if (w.element && w.type !== "matrix_halo_hud") {
      w.element.style.display = "none";
      w.element.style.pointerEvents = "none";
    }
  }
}

export function stopCanvasEvents(el) {
  for (const ev of ["keydown", "keyup", "keypress", "pointerdown", "mousedown", "wheel"]) {
    el.addEventListener(ev, (e) => e.stopPropagation());
  }
}

function injectStyles() {
  if (document.getElementById("matrix-halo-shell-style")) return;
  const style = document.createElement("style");
  style.id = "matrix-halo-shell-style";
  style.textContent = `
/* ============================================================================
 * MATRIX HALO — Swiss Matte Fluid Shell (Classic 1.0 + Nodes 2.0)
 * ============================================================================ */
.matrix-halo {
  --mh-header: ${HALO_DEFAULTS.headerBg};
  --mh-body: ${HALO_DEFAULTS.bodyBg};
  --mh-ink: #f2f2f3;
  --mh-muted: #8c8c8c;
  --mh-accent: ${HALO_DEFAULTS.accentHex};
  --min-node-width: var(--mh-min-w, ${HALO_DEFAULTS.minWidth}px) !important;
}

.matrix-halo .matrix-halo-card {
  position: relative !important;
  min-width: var(--mh-min-w, ${HALO_DEFAULTS.minWidth}px) !important;
  min-height: var(--mh-card-min-h, 430px) !important;
  background-color: var(--mh-header) !important;
  border-radius: 8px !important;
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.72) !important;
}
.matrix-halo .matrix-halo-body {
  position: relative !important;
  display: flex !important;
  flex-direction: column !important;
  background-color: var(--mh-body) !important;
  border-bottom-left-radius: 8px !important;
  border-bottom-right-radius: 8px !important;
  overflow: visible !important;
}
.matrix-halo .matrix-halo-rain-clip {
  position: absolute !important;
  inset: 0 !important;
  border-bottom-left-radius: 8px;
  border-bottom-right-radius: 8px;
  overflow: hidden !important;
  pointer-events: none !important;
  z-index: 0 !important;
}
.matrix-halo .matrix-halo-rain-clip > canvas.matrix-halo-rain {
  position: absolute !important;
  top: 0 !important;
  left: 0 !important;
  pointer-events: none !important;
}
.matrix-halo .matrix-halo-body > *:not(.matrix-halo-rain-clip) {
  position: relative;
  z-index: 3;
}
.matrix-halo .lg-node-header {
  position: relative;
  z-index: 3;
  color: var(--mh-ink) !important;
  font-family: "Geist", "Inter", "Segoe UI", system-ui, sans-serif !important;
  font-size: 12.5px !important;
  font-weight: 600 !important;
  letter-spacing: 0.02em;
  border-bottom: 1px solid #1d1e21;
}

.matrix-halo:has(.mh-hud) .lg-node-widgets > :not(:has(.mh-hud)) {
  display: none !important;
}
.matrix-halo:has(.mh-hud) .lg-node-widgets {
  display: flex !important;
  flex-direction: column !important;
  flex: 1 1 auto !important;
  min-height: var(--mh-hud-min-h, 312px) !important;
  padding: 6px 12px 12px !important;
  min-width: 0 !important;
}
.matrix-halo:has(.mh-hud) .lg-node-widgets *:has(.mh-hud) {
  display: flex !important;
  flex-direction: column !important;
  flex: 1 1 auto !important;
  width: 100% !important;
  height: 100% !important;
  min-height: 0 !important;
}

.matrix-halo-card > svg.matrix-halo-border {
  position: absolute;
  top: -1px;
  left: -1px;
  width: calc(100% + 2px);
  height: calc(100% + 2px);
  pointer-events: none;
  overflow: visible;
  z-index: 2;
}
.matrix-halo-border rect.mh-base {
  fill: none;
  stroke: #262928;
  stroke-width: 1.25;
}
.matrix-halo-border rect.mh-trace-a {
  fill: none;
  stroke: var(--mh-accent);
  stroke-width: 2;
  stroke-linecap: round;
  filter: drop-shadow(0 0 5px var(--mh-accent));
}
.matrix-halo-border rect.mh-trace-b {
  fill: none;
  stroke: var(--mh-accent);
  stroke-opacity: 0.56;
  stroke-width: 1.5;
  stroke-linecap: round;
  filter: drop-shadow(0 0 4px var(--mh-accent));
}

/* ============================================================================
 * Fluid Solid Matte HALO HUD
 * ============================================================================ */
.mh-hud {
  --mh-surface: #141415;
  --mh-surface-2: #1d1e20;
  --mh-hover: #252629;
  --mh-border: #2c2d30;
  --mh-ink: #f2f2f3;
  --mh-muted: #8c8c8c;
  --mh-accent: #2abc60;
  --mh-radius: 4px;

  box-sizing: border-box;
  width: 100%;
  height: 100%;
  min-height: var(--mh-hud-min-h, 312px);
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 2px 0 4px;
  overflow: hidden;
  color: var(--mh-ink);
  font-family: "Geist", "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  font-size: 12.5px;
  line-height: 1.35;
  user-select: none;
}

.mh-hud .mh-mono {
  font-family: "Cascadia Mono", Consolas, ui-monospace, monospace;
  font-variant-numeric: tabular-nums;
}

/* 1. API Key Bar — FIRST FIELD AT VERY TOP */
.mh-hud .mh-key-bar {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 7px;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: var(--mh-surface);
  min-width: 0;
}
.mh-hud .mh-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--mh-accent);
  flex: 0 0 auto;
}
.mh-hud .mh-dot.is-missing {
  background: #ff4539;
}
.mh-hud .mh-key-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--mh-muted);
  white-space: nowrap;
  flex: 0 0 auto;
}
.mh-hud .mh-key-input {
  flex: 1 1 auto;
  min-width: 0;
  width: 0;
  height: 26px;
  padding: 0 8px;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: #0c0d0e;
  color: var(--mh-ink);
  font-family: "Cascadia Mono", Consolas, ui-monospace, monospace;
  font-size: 12.5px;
  letter-spacing: 0.10em;
  outline: none;
}
.mh-hud .mh-key-input::placeholder {
  color: #5e6064;
  letter-spacing: 0.06em;
}
.mh-hud .mh-key-input:focus {
  border-color: var(--mh-accent);
}
.mh-hud .mh-key-btn {
  appearance: none;
  flex: 0 0 auto;
  height: 26px;
  padding: 0 10px;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: var(--mh-surface-2);
  color: var(--mh-ink);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 110ms ease, color 110ms ease, border-color 110ms ease;
}
.mh-hud .mh-key-btn:hover {
  background: #f2f2f3;
  color: #111111;
  border-color: #f2f2f3;
}
.mh-hud .mh-key-btn.is-ghost {
  background: transparent;
  color: var(--mh-muted);
}
.mh-hud .mh-key-btn.is-ghost:hover {
  background: #2b1414;
  border-color: #ff4539;
  color: #ff857c;
}

/* 2. Unified Solid Segmented Strips & Stacked Strips */
.mh-hud .mh-group {
  flex: 0 0 auto;
  display: grid;
  width: 100%;
  background: var(--mh-border);
  padding: 1px;
  gap: 1px;
  border-radius: var(--mh-radius);
  overflow: hidden;
  box-sizing: border-box;
  min-width: 0;
}
.mh-hud .mh-group-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.mh-hud .mh-group-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.mh-hud .mh-group-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.mh-hud .mh-group-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }

.mh-hud .mh-stack {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  width: 100%;
  background: var(--mh-border);
  padding: 1px;
  gap: 1px;
  border-radius: var(--mh-radius);
  overflow: hidden;
  box-sizing: border-box;
}
.mh-hud .mh-stack-row {
  display: grid;
  gap: 1px;
  width: 100%;
}

.mh-hud .mh-btn {
  appearance: none;
  box-sizing: border-box;
  height: 32px;
  padding: 0 6px;
  border: none;
  border-radius: 0;
  background: var(--mh-surface);
  color: var(--mh-muted);
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  transition: background-color 110ms ease, color 110ms ease;
}
.mh-hud .mh-btn:hover:not(:disabled) {
  background: var(--mh-hover);
  color: var(--mh-ink);
}
.mh-hud .mh-btn.is-active {
  background: #f2f2f3;
  color: #111111;
  font-weight: 600;
}
.mh-hud .mh-btn:disabled {
  opacity: 0.36;
  cursor: not-allowed;
}
.mh-hud .mh-solo {
  border: 1px solid var(--mh-border);
  border-radius: var(--mh-radius);
  padding: 0 10px;
}

/* 3. Fluid Hero Prompt Box */
.mh-hud .mh-prompt-shell {
  flex: 1 1 auto;
  min-height: ${HALO_DEFAULTS.promptMinHeight}px;
  display: flex;
  flex-direction: column;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: var(--mh-surface);
  overflow: hidden;
  transition: border-color 120ms ease;
}
.mh-hud .mh-prompt-shell:focus-within {
  border-color: var(--mh-accent);
}
.mh-hud .mh-prompt-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 10px 4px;
  border-bottom: 1px solid #1e1f22;
  background: #111213;
  font-size: 11.5px;
  color: var(--mh-muted);
}
.mh-hud .mh-prompt {
  flex: 1 1 auto;
  min-height: 64px;
  width: 100%;
  box-sizing: border-box;
  resize: none;
  border: none;
  padding: 8px 10px;
  background: var(--mh-surface);
  color: var(--mh-ink);
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.48;
  outline: none;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #36383c #141415;
}
.mh-hud .mh-prompt::-webkit-scrollbar { width: 6px; }
.mh-hud .mh-prompt::-webkit-scrollbar-track { background: #141415; }
.mh-hud .mh-prompt::-webkit-scrollbar-thumb { background: #36383c; border-radius: 3px; }
.mh-hud .mh-prompt::-webkit-scrollbar-thumb:hover { background: #4e5157; }

/* 4. Rows, Scrub-Slider, Seed Input */
.mh-hud .mh-row {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.mh-hud .mh-row > .mh-group {
  flex: 1 1 0;
  width: auto;
}
.mh-hud .mh-stepper {
  display: inline-flex;
  align-items: center;
  height: 32px;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: var(--mh-surface);
  overflow: hidden;
  flex: 1 1 auto;
  min-width: 0;
}
.mh-hud .mh-step-btn {
  appearance: none;
  border: none;
  background: var(--mh-surface-2);
  color: var(--mh-ink);
  width: 34px;
  height: 100%;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  flex: 0 0 auto;
  z-index: 2;
}
.mh-hud .mh-step-btn:hover { background: var(--mh-hover); }
.mh-hud .mh-scrub-track {
  position: relative;
  flex: 1 1 auto;
  height: 100%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: ew-resize;
  touch-action: none;
  overflow: hidden;
  user-select: none;
}
.mh-hud .mh-scrub-fill {
  position: absolute;
  top: 0;
  left: 0;
  bottom: 0;
  width: 0%;
  background: #222427;
  border-right: 1px solid #3c3f45;
  pointer-events: none;
  z-index: 0;
  transition: background-color 100ms ease;
}
.mh-hud .mh-scrub-track:hover .mh-scrub-fill,
.mh-hud .mh-scrub-track.is-scrubbing .mh-scrub-fill {
  background: #2a2d31;
  border-right-color: #f2f2f3;
}
.mh-hud .mh-step-val {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--mh-ink);
  white-space: nowrap;
  padding: 0 8px;
  pointer-events: none;
}
.mh-hud .mh-step-price {
  color: var(--mh-muted);
  font-weight: 500;
}
.mh-hud .mh-seed-box {
  display: inline-flex;
  align-items: center;
  height: 32px;
  flex: 1 1 auto;
  min-width: 0;
  border-radius: var(--mh-radius);
  border: 1px solid var(--mh-border);
  background: var(--mh-surface);
  overflow: hidden;
}
.mh-hud .mh-seed-label {
  padding: 0 8px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--mh-muted);
  white-space: nowrap;
  flex: 0 0 auto;
}
.mh-hud .mh-seed-input {
  flex: 1 1 auto;
  min-width: 0;
  width: 0;
  height: 100%;
  border: none;
  background: transparent;
  color: var(--mh-ink);
  font-family: "Cascadia Mono", Consolas, ui-monospace, monospace;
  font-size: 12px;
  padding: 0 6px;
  outline: none;
}
.mh-hud .mh-seed-rnd {
  appearance: none;
  border: none;
  border-left: 1px solid var(--mh-border);
  background: var(--mh-surface-2);
  color: var(--mh-ink);
  height: 100%;
  padding: 0 9px;
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  flex: 0 0 auto;
}
.mh-hud .mh-seed-rnd:hover {
  background: #f2f2f3;
  color: #111111;
}
`;
  document.head.append(style);
}

function updateVueBorderFrame(node, nowMs, cfg) {
  const refs = node[BORDER_SYM];
  if (!refs || !refs.traceA) return;
  const animate = isMotionAllowed() && !node.flags?.collapsed;
  const t = animate ? nowMs : 0;

  const offA = -((t / cfg.periodMs) * 100) % 100;
  refs.traceA.setAttribute("stroke-dashoffset", offA.toFixed(3));
  if (refs.traceB) {
    const offB = ((t / cfg.periodRevMs) * 100) % 100;
    refs.traceB.setAttribute("stroke-dashoffset", offB.toFixed(3));
  }
}

function drawClassicBorder(ctx, node, cfg) {
  const [w, h] = node.size || [cfg.defaultWidth, 440];
  const titleH = globalThis.LiteGraph?.NODE_TITLE_HEIGHT ?? 30;
  const collapsed = Boolean(node.flags?.collapsed);
  const topY = -titleH;
  const boxH = collapsed ? titleH : h + titleH;
  const animate = isMotionAllowed() && !collapsed;
  const t = animate ? performance.now() : 0;
  const r = 8;

  ctx.save();
  const rect = () => {
    ctx.beginPath();
    ctx.roundRect(-0.5, topY - 0.5, w + 1, boxH + 1, r);
  };

  rect();
  ctx.strokeStyle = "#262928";
  ctx.lineWidth = 1.25;
  ctx.stroke();

  const perim = 2 * (w + boxH);
  ctx.strokeStyle = cfg.accentHex;
  ctx.lineCap = "round";
  ctx.shadowColor = cfg.accentHex;

  const segA = Math.max(34, perim * 0.14);
  ctx.lineWidth = 2.0;
  ctx.shadowBlur = 5;
  ctx.setLineDash([segA, perim * 0.5 - segA]);
  ctx.lineDashOffset = -((t / cfg.periodMs) * perim);
  rect();
  ctx.stroke();

  ctx.globalAlpha = 0.56;
  ctx.lineWidth = 1.5;
  ctx.shadowBlur = 4;
  const segB = Math.max(24, perim * 0.10);
  ctx.setLineDash([segB, perim * 0.5 - segB]);
  ctx.lineDashOffset = (t / cfg.periodRevMs) * perim;
  rect();
  ctx.stroke();

  ctx.restore();
}

function buildBorderSvg() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("matrix-halo-border");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML =
    `<rect class="mh-base" x="1" y="1" width="calc(100% - 2px)" height="calc(100% - 2px)" rx="8"/>` +
    `<rect class="mh-trace-a" x="1" y="1" width="calc(100% - 2px)" height="calc(100% - 2px)" rx="8" pathLength="100" stroke-dasharray="14 36" stroke-dashoffset="0"/>` +
    `<rect class="mh-trace-b" x="1" y="1" width="calc(100% - 2px)" height="calc(100% - 2px)" rx="8" pathLength="100" stroke-dasharray="10 40" stroke-dashoffset="0"/>`;
  return svg;
}

function ensureNodeMotion(node, cfg) {
  if (node[MOTION_SYM]) return node[MOTION_SYM];
  const motion = createNodeMotion({
    app,
    node,
    getColor: () => cfg.rainHex,
    alphaScale: cfg.alphaScale,
    onBorderFrame: (now) => updateVueBorderFrame(node, now, cfg),
  });
  node[MOTION_SYM] = motion;
  return motion;
}

function buildApiKeyBar(endpoint) {
  const bar = document.createElement("div");
  bar.className = "mh-key-bar";
  let flashTimer = null;

  const dot = document.createElement("span");
  dot.className = "mh-dot";
  const label = document.createElement("span");
  label.className = "mh-key-label";
  label.textContent = "API Key";

  const input = document.createElement("input");
  input.type = "password";
  input.className = "mh-key-input";
  input.placeholder = "••••••••••••";
  input.autocomplete = "off";
  input.spellcheck = false;
  stopCanvasEvents(input);

  const saveBtn = document.createElement("button");
  saveBtn.type = "button";
  saveBtn.className = "mh-key-btn";
  saveBtn.textContent = "Save";

  const clrBtn = document.createElement("button");
  clrBtn.type = "button";
  clrBtn.className = "mh-key-btn is-ghost";
  clrBtn.textContent = "Clear";

  const doSave = async () => {
    const val = input.value.trim();
    if (!val) return;
    try {
      await saveKey(val, endpoint);
      input.value = "";
      clearTimeout(flashTimer);
      saveBtn.textContent = "Saved";
      flashTimer = setTimeout(() => { saveBtn.textContent = "Save"; }, 1400);
    } catch {
      clearTimeout(flashTimer);
      saveBtn.textContent = "Error";
      flashTimer = setTimeout(() => { saveBtn.textContent = "Save"; }, 1400);
    }
  };
  saveBtn.addEventListener("click", (e) => { e.stopPropagation(); doSave(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); doSave(); }
  });
  clrBtn.addEventListener("click", async (e) => {
    e.stopPropagation();
    await clearKey(endpoint);
    input.value = "";
  });

  bar.append(dot, label, input, saveBtn, clrBtn);

  const sync = () => {
    const status = getKeyStore(endpoint).status;
    dot.classList.toggle("is-missing", !status.configured);
    if (document.activeElement !== input) {
      input.placeholder = status.configured ? (status.masked || "••••••••••••") : "••••••••••••";
    }
  };

  return { el: bar, sync, cleanup: () => clearTimeout(flashTimer) };
}

function createControlKit(node, triggerSync, triggerLayout) {
  const syncers = [];

  const segmented = ({ widgetName, options, cols, mono = false, onAfterChange = null, isOptionDisabled = null }) => {
    const group = document.createElement("div");
    group.className = `mh-group mh-group-${cols}`;
    let renderedKey = null;
    const btns = new Map();

    const renderOptions = (list) => {
      const key = list.map((o) => (typeof o === "string" ? o : `${o.value}:${o.label}`)).join("|");
      if (renderedKey === key) return;
      renderedKey = key;
      group.innerHTML = "";
      btns.clear();
      const dynamicCols = list.length === 5 ? 5 : Math.min(cols, Math.max(1, list.length));
      group.className = `mh-group mh-group-${dynamicCols}`;

      for (const item of list) {
        const val = typeof item === "string" ? item : item.value;
        const lbl = typeof item === "string" ? (item === "auto" ? "Auto" : item) : item.label;
        const b = document.createElement("button");
        b.type = "button";
        b.className = mono ? "mh-btn mh-mono" : "mh-btn";
        b.textContent = lbl;
        b.addEventListener("click", (e) => {
          e.stopPropagation();
          if (b.disabled) return;
          const prevH = Number(node.size?.[1]) || 0;
          setCanonicalWidget(node, findWidget(node, widgetName), val);
          hideCanonicalWidgetsForClassic(node);
          onAfterChange?.(val);
          triggerSync();
          triggerLayout(false, prevH);
          setTimeout(() => {
            if (node._matrixHaloRemoved) return;
            hideCanonicalWidgetsForClassic(node);
            triggerSync();
            triggerLayout(false, prevH);
          }, 35);
        });
        btns.set(val, b);
        group.append(b);
      }
    };

    const sync = () => {
      const list = typeof options === "function" ? options(node) : options;
      renderOptions(list);
      const w = findWidget(node, widgetName);
      let cur = String(w?.value ?? "");
      const validValues = list.map((o) => (typeof o === "string" ? o : o.value));
      const enabledValues = validValues.filter((v) => !isOptionDisabled?.(v, node));
      if (enabledValues.length > 0 && !enabledValues.includes(cur)) {
        cur = enabledValues.includes("720p") ? "720p" : enabledValues[0];
        if (w) setCanonicalWidget(node, w, cur);
      } else if (validValues.length > 0 && !validValues.includes(cur)) {
        cur = validValues.includes("720p") ? "720p" : validValues[0];
        if (w) setCanonicalWidget(node, w, cur);
      }
      for (const [val, btn] of btns) {
        const disabled = Boolean(isOptionDisabled?.(val, node));
        btn.disabled = disabled;
        btn.classList.toggle("is-active", !disabled && val === cur);
      }
    };
    syncers.push(sync);
    return { el: group, sync };
  };

  const stackedSegmented = ({ widgetName, rows, onAfterChange = null }) => {
    const stack = document.createElement("div");
    stack.className = "mh-stack";
    const btns = new Map();

    for (const rowItems of rows) {
      const rowEl = document.createElement("div");
      rowEl.className = "mh-stack-row";
      rowEl.style.gridTemplateColumns = `repeat(${rowItems.length}, minmax(0, 1fr))`;
      for (const item of rowItems) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "mh-btn";
        b.textContent = item.label;
        b.addEventListener("click", (e) => {
          e.stopPropagation();
          const prevH = Number(node.size?.[1]) || 0;
          setCanonicalWidget(node, findWidget(node, widgetName), item.value);
          hideCanonicalWidgetsForClassic(node);
          onAfterChange?.(item.value);
          triggerSync();
          triggerLayout(false, prevH);
          setTimeout(() => {
            if (node._matrixHaloRemoved) return;
            hideCanonicalWidgetsForClassic(node);
            triggerSync();
            triggerLayout(false, prevH);
          }, 35);
        });
        btns.set(item.value, b);
        rowEl.append(b);
      }
      stack.append(rowEl);
    }

    const sync = () => {
      const cur = String(findWidget(node, widgetName)?.value ?? "");
      for (const [val, btn] of btns) {
        btn.classList.toggle("is-active", val === cur);
      }
    };
    syncers.push(sync);
    return { el: stack, sync };
  };

  const prompt = ({ widgetName = "prompt", maxChars = 15000, placeholder = "Describe scene, camera motion, lighting and sound..." }) => {
    const shell = document.createElement("div");
    shell.className = "mh-prompt-shell";

    const head = document.createElement("div");
    head.className = "mh-prompt-head";
    const title = document.createElement("span");
    title.textContent = "Prompt";
    const count = document.createElement("span");
    count.className = "mh-mono";
    head.append(title, count);

    const area = document.createElement("textarea");
    area.className = "mh-prompt";
    area.placeholder = placeholder;
    stopCanvasEvents(area);
    area.addEventListener("input", () => {
      setCanonicalWidget(node, findWidget(node, widgetName), area.value);
      count.textContent = `${area.value.length.toLocaleString()} / ${maxChars.toLocaleString()}`;
    });
    shell.append(head, area);

    const sync = () => {
      const val = String(findWidget(node, widgetName)?.value ?? "");
      if (document.activeElement !== area && area.value !== val) {
        area.value = val;
      }
      count.textContent = `${area.value.length.toLocaleString()} / ${maxChars.toLocaleString()}`;
    };
    syncers.push(sync);
    return { el: shell, area, sync };
  };

  const toggle = ({ widgetName, onLabel, offLabel, minWidth = "116px" }) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "mh-btn mh-solo";
    if (minWidth) btn.style.minWidth = minWidth;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const w = findWidget(node, widgetName);
      setCanonicalWidget(node, w, !Boolean(w?.value));
      triggerSync();
    });
    const sync = () => {
      const active = Boolean(findWidget(node, widgetName)?.value ?? true);
      btn.textContent = active ? onLabel : offLabel;
      btn.classList.toggle("is-active", active);
    };
    syncers.push(sync);
    return { el: btn, sync };
  };

  const scrubDuration = ({ widgetName = "duration", getRange, getPrice }) => {
    const stepper = document.createElement("div");
    stepper.className = "mh-stepper";

    const decBtn = document.createElement("button");
    decBtn.type = "button";
    decBtn.className = "mh-step-btn";
    decBtn.textContent = "−";

    const scrubTrack = document.createElement("div");
    scrubTrack.className = "mh-scrub-track";
    const scrubFill = document.createElement("div");
    scrubFill.className = "mh-scrub-fill";

    const valWrap = document.createElement("span");
    valWrap.className = "mh-step-val mh-mono";
    const secsEl = document.createElement("span");
    const priceEl = document.createElement("span");
    priceEl.className = "mh-step-price";
    valWrap.append(secsEl, priceEl);
    scrubTrack.append(scrubFill, valWrap);

    const incBtn = document.createElement("button");
    incBtn.type = "button";
    incBtn.className = "mh-step-btn";
    incBtn.textContent = "+";
    stepper.append(decBtn, scrubTrack, incBtn);

    const setVal = (raw) => {
      const [lo, hi] = getRange(node);
      const clamped = Math.max(lo, Math.min(hi, Math.round(raw)));
      setCanonicalWidget(node, findWidget(node, widgetName), clamped);
      triggerSync();
    };

    decBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const cur = Number(findWidget(node, widgetName)?.value ?? 5);
      setVal((Number.isFinite(cur) ? cur : 5) - 1);
    });
    incBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const cur = Number(findWidget(node, widgetName)?.value ?? 5);
      setVal((Number.isFinite(cur) ? cur : 5) + 1);
    });

    let scrubbing = false;
    const scrubFromClientX = (clientX) => {
      const rect = scrubTrack.getBoundingClientRect();
      if (!(rect.width > 0)) return;
      const [lo, hi] = getRange(node);
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
      setVal(lo + ratio * (hi - lo));
    };
    scrubTrack.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.stopPropagation();
      e.preventDefault();
      scrubbing = true;
      scrubTrack.classList.add("is-scrubbing");
      scrubTrack.setPointerCapture?.(e.pointerId);
      scrubFromClientX(e.clientX);
    });
    scrubTrack.addEventListener("pointermove", (e) => {
      if (!scrubbing) return;
      e.stopPropagation();
      scrubFromClientX(e.clientX);
    });
    const endScrub = (e) => {
      if (!scrubbing) return;
      scrubbing = false;
      scrubTrack.classList.remove("is-scrubbing");
      try { scrubTrack.releasePointerCapture?.(e.pointerId); } catch { /* ignore */ }
    };
    scrubTrack.addEventListener("pointerup", endScrub);
    scrubTrack.addEventListener("pointercancel", endScrub);
    scrubTrack.addEventListener("lostpointercapture", endScrub);
    scrubTrack.addEventListener("mousedown", (e) => e.stopPropagation());

    const sync = () => {
      const [lo, hi] = getRange(node);
      scrubTrack.title = `Click or drag left/right to scrub duration (${lo}s - ${hi}s)`;
      const w = findWidget(node, widgetName);
      let secs = Number(w?.value ?? lo);
      if (!Number.isFinite(secs)) secs = lo;
      if (secs < lo || secs > hi) {
        secs = Math.max(lo, Math.min(hi, Math.round(secs)));
        if (w) setCanonicalWidget(node, w, secs);
      }
      secsEl.textContent = `${secs}s`;
      const usd = getPrice ? getPrice(node, secs) : null;
      priceEl.textContent = usd != null ? `$${usd.toFixed(2)}` : "";
      const span = Math.max(1, hi - lo);
      const pct = Math.max(0, Math.min(100, ((secs - lo) / span) * 100));
      scrubFill.style.width = `${pct.toFixed(1)}%`;
    };
    syncers.push(sync);
    return { el: stepper, track: scrubTrack, sync };
  };

  const seed = ({ widgetName = "seed" }) => {
    const box = document.createElement("div");
    box.className = "mh-seed-box";
    const lbl = document.createElement("span");
    lbl.className = "mh-seed-label";
    lbl.textContent = "Seed";
    const input = document.createElement("input");
    input.type = "text";
    input.inputMode = "numeric";
    input.className = "mh-seed-input";
    input.placeholder = "-1";
    stopCanvasEvents(input);
    const commitSeed = () => {
      const parsed = parseInt(input.value.trim(), 10);
      const w = findWidget(node, widgetName);
      const maxSeed = Number.isFinite(Number(w?.options?.max)) && Number(w?.options?.max) > 0 ? Number(w.options.max) : 2147483647;
      const val = Number.isFinite(parsed) && parsed >= -1 ? Math.min(maxSeed, parsed) : -1;
      setCanonicalWidget(node, w, val);
      input.value = String(val);
      triggerSync();
    };
    input.addEventListener("change", commitSeed);
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); commitSeed(); input.blur(); }
    });

    const rndBtn = document.createElement("button");
    rndBtn.type = "button";
    rndBtn.className = "mh-seed-rnd";
    rndBtn.textContent = "Rnd";
    rndBtn.title = "Set random seed (-1)";
    rndBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const cur = Number(findWidget(node, widgetName)?.value ?? -1);
      const next = cur === -1 ? Math.floor(Math.random() * 2147483646) + 1 : -1;
      setCanonicalWidget(node, findWidget(node, widgetName), next);
      triggerSync();
    });
    box.append(lbl, input, rndBtn);

    const sync = () => {
      const val = Number(findWidget(node, widgetName)?.value ?? -1);
      if (document.activeElement !== input) {
        input.value = String(Number.isFinite(val) ? val : -1);
      }
    };
    syncers.push(sync);
    return { el: box, sync };
  };

  const row = (...children) => {
    const el = document.createElement("div");
    el.className = "mh-row";
    for (const c of children) el.append(c?.el || c);
    return el;
  };

  return {
    segmented,
    stackedSegmented,
    prompt,
    toggle,
    scrubDuration,
    seed,
    row,
    runSyncers: () => { for (const fn of syncers) fn(); },
  };
}

function mountHaloHud(node, spec) {
  if (node[HUD_SYM] || typeof node.addDOMWidget !== "function") return;
  const cfg = spec.config;

  const hud = document.createElement("div");
  hud.className = "mh-hud";
  hud.style.setProperty("--mh-accent", cfg.accentHex);

  const keyBar = buildApiKeyBar(cfg.keyEndpoint);
  hud.append(keyBar.el);

  let customSync = null;
  let hudReady = false;

  const triggerSync = () => {
    if (!hudReady) return;
    kit.runSyncers();
    customSync?.(node);
    keyBar.sync();
    node.setDirtyCanvas?.(true, true);
  };

  const triggerLayout = (useDefault = false, preserveH = 0) => {
    if (!hudReady) return;
    enforceBounds(useDefault, preserveH);
  };

  const kit = createControlKit(node, triggerSync, triggerLayout);
  const built = spec.buildHud(node, kit, { hud, triggerSync, triggerLayout }) || {};
  if (Array.isArray(built.elements)) {
    for (const el of built.elements) hud.append(el?.el || el);
  }
  customSync = built.onSync || null;

  const measureMinHudHeight = () => {
    let fixedSum = 0;
    let visibleCount = 0;
    let hasMeasured = false;
    for (const child of hud.children) {
      if (child.style.display === "none") continue;
      visibleCount++;
      if (child.classList.contains("mh-prompt-shell")) continue;
      const h = child.offsetHeight;
      if (h > 0) {
        fixedSum += h;
        hasMeasured = true;
      }
    }
    if (hasMeasured) {
      const gaps = Math.max(0, visibleCount - 1) * 8;
      // 6px vertical HUD padding + 4px bottom safety clearance
      return Math.ceil(fixedSum + cfg.promptMinHeight + gaps + 6 + 4);
    }
    return spec.fallbackMinHudHeight || 312;
  };

  const getSlotChrome = () => {
    const visibleInputs = (node.inputs || []).filter((inp) => !inp?.widget && !inp?.hidden).length;
    const visibleOutputs = (node.outputs || []).filter((out) => !out?.hidden).length;
    const slots = Math.max(visibleInputs, visibleOutputs, 1);
    const classicExact = slots * 20 + 22;
    if (!isVueNodesMode() && Number.isFinite(widget?.last_y) && widget.last_y >= 20 && widget.last_y <= classicExact + 16) {
      return widget.last_y;
    }
    return classicExact;
  };

  const getMinSize = () => {
    const minHud = measureMinHudHeight();
    const topChrome = getSlotChrome();
    const bottomPad = isVueNodesMode() ? 22 : 12;
    const totalMinH = Math.ceil(topChrome + minHud + bottomPad);
    const vueRoot = document.querySelector(`[data-node-id="${node.id}"]`);
    if (vueRoot) {
      vueRoot.style.setProperty("--mh-min-w", `${cfg.minWidth}px`);
      vueRoot.style.setProperty("--mh-hud-min-h", `${minHud}px`);
      vueRoot.style.setProperty("--mh-card-min-h", `${totalMinH + 28}px`);
    }
    hud.style.setProperty("--mh-hud-min-h", `${minHud}px`);
    return [cfg.minWidth, totalMinH];
  };

  const widget = node.addDOMWidget("matrix_halo_hud", "matrix_halo_hud", hud, {
    serialize: false,
    hideOnZoom: false,
    getMinHeight: () => measureMinHudHeight(),
  });
  widget.serialize = false;
  widget.serializeValue = () => undefined;

  hideCanonicalWidgetsForClassic(node);

  const enforceBounds = (useDefault = false, preserveH = 0) => {
    const [minW, minH] = getMinSize();
    const curW = Number(node.size?.[0]) || cfg.defaultWidth;
    const baseH = Math.max(Number(node.size?.[1]) || 0, Number(preserveH) || 0) || (minH + cfg.defaultExtraPrompt);
    const nextW = useDefault ? Math.max(curW, cfg.defaultWidth) : Math.max(curW, minW);
    const nextH = useDefault ? Math.max(minH + cfg.defaultExtraPrompt, baseH) : Math.max(baseH, minH);
    if (Math.abs(nextW - curW) > 1 || Math.abs(nextH - (Number(node.size?.[1]) || 0)) > 1) {
      node.setSize?.([nextW, nextH]);
    }
    node.setDirtyCanvas?.(true, true);
  };

  const onKeyEvent = (ev) => {
    if (!ev?.detail || ev.detail.endpoint === cfg.keyEndpoint) {
      keyBar.sync();
    }
  };
  window.addEventListener("matrix:halo-key-changed", onKeyEvent);

  const origOnRemoved = node.onRemoved;
  node.onRemoved = function (...args) {
    window.removeEventListener("matrix:halo-key-changed", onKeyEvent);
    keyBar.cleanup();
    node[BODY_RO_SYM]?.ro?.disconnect?.();
    node[BODY_RO_SYM] = null;
    node[MOTION_SYM]?.destroy?.();
    return origOnRemoved?.apply(this, args);
  };

  hudReady = true;
  node[HUD_SYM] = { widget, hud, syncFromNode: triggerSync, getMinSize, enforceBounds };
  triggerSync();

  requestAnimationFrame(() => {
    if (node._matrixHaloRemoved) return;
    hideCanonicalWidgetsForClassic(node);
    triggerSync();
    enforceBounds(true);
    setTimeout(() => {
      if (!node._matrixHaloRemoved) enforceBounds(false);
    }, 120);
  });
}

function decorateVueNode(root, node) {
  const specs = getSpecMap();
  const nodeKey = node?.comfyClass || node?.type || "";
  const spec = specs.get(nodeKey);
  const active = Boolean(spec);

  root.classList.toggle("matrix-halo", active);
  root.classList.toggle("matrix-halo-collapsed", active && Boolean(node?.flags?.collapsed));

  const card = root.querySelector(":scope > div.rounded-xl") || root.querySelector(":scope > div.bg-node-header") || root;
  const body = card.querySelector(":scope > div.bg-node") || card;

  if (!active) {
    card.classList.remove("matrix-halo-card");
    body.classList.remove("matrix-halo-body");
    card.querySelector(":scope > svg.matrix-halo-border")?.remove();
    body.querySelector(":scope > .matrix-halo-rain-clip")?.remove();
    return;
  }

  const cfg = spec.config;
  root.style.setProperty("--mh-accent", cfg.accentHex);
  root.style.setProperty("--mh-min-w", `${cfg.minWidth}px`);

  card.classList.add("matrix-halo-card");
  body.classList.add("matrix-halo-body");

  if (node[HUD_SYM]?.hud) {
    node[HUD_SYM].hud.style.height = "100%";
  }

  let svg = card.querySelector(":scope > svg.matrix-halo-border");
  if (!svg) {
    svg = buildBorderSvg();
    card.append(svg);
  }
  node[BORDER_SYM] = {
    traceA: svg.querySelector("rect.mh-trace-a"),
    traceB: svg.querySelector("rect.mh-trace-b"),
  };

  let clip = body.querySelector(":scope > .matrix-halo-rain-clip");
  if (!clip) {
    clip = document.createElement("div");
    clip.className = "matrix-halo-rain-clip";
    body.prepend(clip);
  }
  const motion = ensureNodeMotion(node, cfg);
  if (motion.canvas.parentElement !== clip) {
    clip.append(motion.canvas);
  }

  if (typeof ResizeObserver !== "undefined" && node[BODY_RO_SYM]?.el !== body) {
    node[BODY_RO_SYM]?.ro?.disconnect?.();
    const ro = new ResizeObserver(() => {
      if (node._matrixHaloRemoved || !isVueNodesMode()) return;
      const w = body.offsetWidth || node.size?.[0] || cfg.defaultWidth;
      const h = body.offsetHeight || node.size?.[1] || 380;
      motion.syncSize(w, h);
    });
    ro.observe(body);
    node[BODY_RO_SYM] = { ro, el: body };
  }

  motion.syncSize(body.offsetWidth || node.size?.[0] || cfg.defaultWidth, body.offsetHeight || node.size?.[1] || 380);
  motion.wake();
}

function setupVueObserver() {
  const reg = (globalThis[OBSERVER_SYM] ||= { observer: null, scheduled: false });
  if (reg.observer) return;

  const scan = () => {
    reg.scheduled = false;
    if (!isVueNodesMode()) return;
    const graph = app?.canvas?.graph;
    if (!graph) return;
    document.querySelectorAll("[data-node-id]").forEach((root) => {
      const raw = root.dataset.nodeId;
      const node = graph.getNodeById?.(raw) || (/^-?\d+$/.test(raw) ? graph.getNodeById?.(Number(raw)) : null);
      if (node) decorateVueNode(root, node);
    });
  };

  reg.observer = new MutationObserver(() => {
    if (reg.scheduled) return;
    reg.scheduled = true;
    requestAnimationFrame(scan);
  });
  reg.observer.observe(document.body, { childList: true, subtree: true });
  scan();
}

function attachPrototypeHooks(nodeType, spec) {
  const proto = nodeType.prototype;
  if (proto[HOOKED_SYM]) return;
  const cfg = spec.config;
  Object.defineProperty(proto, HOOKED_SYM, { value: true });

  Object.defineProperties(proto, {
    color: {
      configurable: true,
      get() { return this[COLOR_SYM] ?? cfg.headerBg; },
      set(v) { this[COLOR_SYM] = v; },
    },
    bgcolor: {
      configurable: true,
      get() { return this[BGCOLOR_SYM] ?? cfg.bodyBg; },
      set(v) { this[BGCOLOR_SYM] = v; },
    },
  });
  nodeType.title_text_color = cfg.titleColor;

  const origSerialize = proto.serialize;
  proto.serialize = function (...args) {
    const data = origSerialize?.apply(this, args);
    if (data) {
      if (data.color === cfg.headerBg) delete data.color;
      if (data.bgcolor === cfg.bodyBg) delete data.bgcolor;
    }
    return data;
  };

  const origSetSize = proto.setSize;
  proto.setSize = function (size, ...rest) {
    if (Array.isArray(size) && this[HUD_SYM]) {
      const [minW, minH] = this[HUD_SYM].getMinSize();
      size = [Math.max(Number(size[0]) || 0, minW), Math.max(Number(size[1]) || 0, minH)];
    }
    return origSetSize?.call(this, size, ...rest);
  };

  const origComputeSize = proto.computeSize;
  proto.computeSize = function (out) {
    origComputeSize?.call(this, out);
    const [minW, minH] = this[HUD_SYM]?.getMinSize?.() || [cfg.minWidth, 420];
    const res = [Math.max(minW, cfg.minWidth), minH];
    if (out) { out[0] = res[0]; out[1] = res[1]; return out; }
    return res;
  };

  const origOnNodeCreated = proto.onNodeCreated;
  proto.onNodeCreated = function (...args) {
    const res = origOnNodeCreated?.apply(this, args);
    ensureNodeMotion(this, cfg);
    mountHaloHud(this, spec);
    return res;
  };

  const origOnConfigure = proto.onConfigure;
  proto.onConfigure = function (...args) {
    const res = origOnConfigure?.apply(this, args);
    ensureNodeMotion(this, cfg);
    mountHaloHud(this, spec);
    this[HUD_SYM]?.syncFromNode?.();
    requestAnimationFrame(() => {
      if (!this._matrixHaloRemoved) {
        hideCanonicalWidgetsForClassic(this);
        this[HUD_SYM]?.syncFromNode?.();
        this[HUD_SYM]?.enforceBounds?.(false);
      }
    });
    return res;
  };

  const origOnConnChange = proto.onConnectionsChange;
  proto.onConnectionsChange = function (...args) {
    const res = origOnConnChange?.apply(this, args);
    this[HUD_SYM]?.syncFromNode?.();
    requestAnimationFrame(() => {
      if (!this._matrixHaloRemoved) {
        hideCanonicalWidgetsForClassic(this);
        this[HUD_SYM]?.syncFromNode?.();
        this[HUD_SYM]?.enforceBounds?.(false);
      }
    });
    return res;
  };

  const origOnResize = proto.onResize;
  proto.onResize = function (size, ...rest) {
    if (Array.isArray(size) && this[HUD_SYM]) {
      const [minW, minH] = this[HUD_SYM].getMinSize();
      if (size[0] < minW) size[0] = minW;
      if (size[1] < minH) size[1] = minH;
      if (this.size) {
        if (this.size[0] < minW) this.size[0] = minW;
        if (this.size[1] < minH) this.size[1] = minH;
      }
    }
    const res = origOnResize?.call(this, size, ...rest);
    const w = Number(size?.[0] ?? this.size?.[0]) || cfg.defaultWidth;
    const h = Number(size?.[1] ?? this.size?.[1]) || 440;
    this[MOTION_SYM]?.syncSize?.(w, h);
    this.setDirtyCanvas?.(true, true);
    return res;
  };

  const origDrawBg = proto.onDrawBackground;
  proto.onDrawBackground = function (ctx, ...rest) {
    const res = origDrawBg?.call(this, ctx, ...rest);
    if (isVueNodesMode() || this.flags?.collapsed) return res;
    if (this[HUD_SYM]?.hud && this[HUD_SYM].hud.style.height === "100%") {
      this[HUD_SYM].hud.style.height = "";
      this[HUD_SYM].enforceBounds(false);
    }
    const motion = ensureNodeMotion(this, cfg);
    const [w, h] = this.size || [cfg.defaultWidth, 440];
    motion.wake();
    ctx.save();
    ctx.beginPath();
    ctx.roundRect(0, 0, w, h, [0, 0, 8, 8]);
    ctx.clip();
    motion.compositeClassic(ctx, w, h);
    ctx.restore();
    drawClassicBorder(ctx, this, cfg);
    return res;
  };

  const origDrawFg = proto.onDrawForeground;
  proto.onDrawForeground = function (ctx, ...rest) {
    const res = origDrawFg?.call(this, ctx, ...rest);
    if (isVueNodesMode() || !this.flags?.collapsed) return res;
    drawClassicBorder(ctx, this, cfg);
    return res;
  };
}

export function registerHaloPack({ extensionName, nodes }) {
  const specMap = getSpecMap();
  const localMap = new Map();

  for (const raw of nodes) {
    const spec = {
      ...raw,
      config: Object.freeze({ ...HALO_DEFAULTS, ...(raw.config || {}) }),
    };
    specMap.set(spec.nodeName, spec);
    localMap.set(spec.nodeName, spec);
  }

  const includeMotionSetting = !globalThis[SETTINGS_SYM];
  if (includeMotionSetting) globalThis[SETTINGS_SYM] = true;

  const ext = {
    name: extensionName,
    async setup() {
      setMotionMode(app.extensionManager?.setting?.get?.("MATRIXLAB.HALO.Motion") || "on");
      injectStyles();
      setupVueObserver();
      const endpoints = new Set([...localMap.values()].map((s) => s.config.keyEndpoint));
      for (const ep of endpoints) fetchKeyStatus(ep);
    },
    beforeRegisterNodeDef(nodeType, nodeData) {
      const spec = localMap.get(nodeData?.name);
      if (!spec) return;
      attachPrototypeHooks(nodeType, spec);
    },
  };

  if (includeMotionSetting) {
    ext.settings = [
      {
        id: "MATRIXLAB.HALO.Motion",
        name: "HALO Motion (Rain & Outer Border Traces)",
        type: "combo",
        defaultValue: "on",
        options: [
          { text: "Always On (Recommended)", value: "on" },
          { text: "Follow OS Setting", value: "system" },
          { text: "Off (Static)", value: "off" },
        ],
        onChange: (value) => setMotionMode(value),
      },
    ];
  }

  app.registerExtension(ext);
}
