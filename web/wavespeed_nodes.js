/**
 * MATRIX WaveSpeed Nodes — HALO Frontend Registration (MAGI-2, WAN 3.0, Seedance 2.5).
 */

import { findWidget, registerHaloPack } from "./halo_shell.mjs";

const MAGI2_MODES = [
  { value: "reference-to-video", label: "Reference" },
  { value: "image-to-video", label: "Image" },
  { value: "text-to-video", label: "Text" },
];
const MAGI2_AR_ALL = ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"];
const MAGI2_AR_I2V = ["auto", "16:9", "9:16", "1:1", "4:3", "3:4"];

const WAN_TIERS = [
  { value: "standard", label: "Standard" },
  { value: "prime", label: "Prime" },
];
const WAN_MODES = [
  { value: "text-to-video", label: "Text" },
  { value: "image-to-video", label: "Image" },
  { value: "reference-to-video", label: "Reference" },
  { value: "video-edit", label: "Edit" },
  { value: "video-extend", label: "Extend" },
];
const WAN_AR_5 = ["16:9", "9:16", "1:1", "4:3", "3:4"];
const WAN_AR_I2V = ["auto", "16:9", "9:16", "1:1", "4:3", "3:4"];
const WAN_RES = ["480p", "720p", "1080p"];

const SEEDANCE_TIERS = [
  { value: "standard", label: "Standard" },
  { value: "flash", label: "Flash" },
];
const SEEDANCE_SPEEDS = [
  { value: "normal", label: "Normal" },
  { value: "turbo", label: "Turbo" },
];
const SEEDANCE_MODE_ROWS = [
  [
    { value: "text-to-video", label: "Text" },
    { value: "image-to-video", label: "Image" },
    { value: "reference-to-video", label: "Reference" },
    { value: "video-edit", label: "Edit" },
  ],
  [
    { value: "video-extend", label: "Extend" },
    { value: "motion-control", label: "Motion" },
    { value: "talking-avatar", label: "Avatar" },
  ],
];
const SEEDANCE_TURBO_MODES = new Set([
  "text-to-video",
  "image-to-video",
  "reference-to-video",
  "video-edit",
]);
const SEEDANCE_AR_6 = ["16:9", "9:16", "4:3", "3:4", "1:1", "21:9"];

function getSeedancePricePerSec(tier, mode, speed) {
  const isFlash = tier === "flash";
  const isTurbo = speed === "turbo" && SEEDANCE_TURBO_MODES.has(mode);
  const isEditGroup = mode === "video-edit" || mode === "video-extend" || mode === "motion-control" || mode === "talking-avatar";
  if (isFlash) {
    if (isEditGroup) return isTurbo ? 0.17 : 0.30;
    return isTurbo ? 0.14 : 0.24;
  }
  if (isEditGroup) return isTurbo ? 0.24 : 0.44;
  return isTurbo ? 0.20 : 0.36;
}

registerHaloPack({
  extensionName: "MATRIXLAB.WaveSpeed.SFW",
  nodes: [
    // 1. MATRIX MAGI-2 WaveSpeed
    {
      nodeName: "MATRIX_Magi2_WaveSpeed",
      fallbackMinHudHeight: 312,
      buildHud(node, kit) {
        const modeSeg = kit.segmented({ widgetName: "mode", options: MAGI2_MODES, cols: 3 });
        const promptBox = kit.prompt({ widgetName: "prompt", maxChars: 15000 });
        const aspectSeg = kit.segmented({
          widgetName: "aspect_ratio",
          cols: 3,
          mono: true,
          options: (n) => (String(findWidget(n, "mode")?.value) === "image-to-video" ? MAGI2_AR_I2V : MAGI2_AR_ALL),
        });
        const durationScrub = kit.scrubDuration({
          widgetName: "duration",
          getRange: () => [4, 30],
          getPrice: (_n, secs) => secs * 0.08,
        });
        const audioBtn = kit.toggle({
          widgetName: "generate_audio",
          onLabel: "Audio: On",
          offLabel: "Audio: Off",
          minWidth: "118px",
        });
        const ctrlRow = kit.row(durationScrub, audioBtn);
        return {
          elements: [modeSeg, promptBox, aspectSeg, ctrlRow],
        };
      },
    },

    // 2. MATRIX WAN 3.0 WaveSpeed
    {
      nodeName: "MATRIX_Wan3_WaveSpeed",
      fallbackMinHudHeight: 386,
      config: { minWidth: 416, defaultWidth: 440 },
      buildHud(node, kit) {
        const tierSeg = kit.segmented({ widgetName: "tier", options: WAN_TIERS, cols: 2 });
        const resSeg = kit.segmented({ widgetName: "resolution", options: WAN_RES, cols: 3, mono: true });
        const topRow = kit.row(tierSeg, resSeg);

        const modeSeg = kit.segmented({ widgetName: "mode", options: WAN_MODES, cols: 5 });
        const promptBox = kit.prompt({ widgetName: "prompt", maxChars: 15000 });

        const aspectSeg = kit.segmented({
          widgetName: "aspect_ratio",
          cols: 3,
          mono: true,
          options: (n) => (String(findWidget(n, "mode")?.value) === "image-to-video" ? WAN_AR_I2V : WAN_AR_5),
        });

        const durationScrub = kit.scrubDuration({
          widgetName: "duration",
          getRange: (n) => (String(findWidget(n, "mode")?.value) === "video-edit" ? [2, 15] : [2, 30]),
          getPrice: (n, secs) => {
            const tier = String(findWidget(n, "tier")?.value || "standard");
            const mode = String(findWidget(n, "mode")?.value || "text-to-video");
            const rate = mode === "reference-to-video"
              ? (tier === "prime" ? 0.45 : 0.30)
              : (tier === "prime" ? 0.15 : 0.10);
            return secs * rate;
          },
        });
        const audioBtn = kit.toggle({
          widgetName: "generate_audio",
          onLabel: "Audio: On",
          offLabel: "Audio: Off",
          minWidth: "114px",
        });
        const durRow = kit.row(durationScrub, audioBtn);

        const expandBtn = kit.toggle({
          widgetName: "enable_prompt_expansion",
          onLabel: "Expand: On",
          offLabel: "Expand: Off",
          minWidth: "116px",
        });
        const seedBox = kit.seed({ widgetName: "seed" });
        const bottomRow = kit.row(expandBtn, seedBox);

        return {
          elements: [topRow, modeSeg, promptBox, aspectSeg, durRow, bottomRow],
          onSync(n) {
            const modeVal = String(findWidget(n, "mode")?.value || "text-to-video");
            const showAspect = modeVal !== "video-edit" && modeVal !== "video-extend";
            aspectSeg.el.style.display = showAspect ? "" : "none";
          },
        };
      },
    },

    // 3. MATRIX SEEDANCE 2.5 WaveSpeed
    {
      nodeName: "MATRIX_Seedance25_WaveSpeed",
      fallbackMinHudHeight: 410,
      config: { minWidth: 416, defaultWidth: 444 },
      buildHud(node, kit) {
        const tierSeg = kit.segmented({ widgetName: "tier", options: SEEDANCE_TIERS, cols: 2 });
        const speedSeg = kit.segmented({
          widgetName: "speed",
          options: SEEDANCE_SPEEDS,
          cols: 2,
          isOptionDisabled: (val, n) => {
            if (val !== "turbo") return false;
            const m = String(findWidget(n, "mode")?.value || "text-to-video");
            return !SEEDANCE_TURBO_MODES.has(m);
          },
        });
        const topRow = kit.row(tierSeg, speedSeg);

        const modeStack = kit.stackedSegmented({ widgetName: "mode", rows: SEEDANCE_MODE_ROWS });
        const promptBox = kit.prompt({ widgetName: "prompt", maxChars: 15000 });

        const resSeg = kit.segmented({
          widgetName: "resolution",
          cols: 4,
          mono: true,
          options: (n) => {
            const m = String(findWidget(n, "mode")?.value || "text-to-video");
            const sp = String(findWidget(n, "speed")?.value || "normal");
            if (m === "talking-avatar") return ["480p", "720p"];
            if (m === "motion-control") return ["480p", "720p", "1080p"];
            if (sp === "turbo" && SEEDANCE_TURBO_MODES.has(m)) return ["720p", "1080p"];
            return ["480p", "720p", "1080p", "4k"];
          },
        });
        const fmtSeg = kit.segmented({
          widgetName: "output_format",
          cols: 2,
          mono: true,
          options: [
            { value: "mp4", label: "MP4" },
            { value: "mov", label: "MOV" },
          ],
        });
        fmtSeg.el.style.flex = "0 0 112px";
        const specRow = kit.row(resSeg, fmtSeg);

        const aspectSeg = kit.segmented({
          widgetName: "aspect_ratio",
          cols: 3,
          mono: true,
          options: SEEDANCE_AR_6,
        });

        const durationScrub = kit.scrubDuration({
          widgetName: "duration",
          getRange: () => [4, 30],
          getPrice: (n, secs) => {
            const tier = String(findWidget(n, "tier")?.value || "standard");
            const mode = String(findWidget(n, "mode")?.value || "text-to-video");
            const speed = String(findWidget(n, "speed")?.value || "normal");
            return secs * getSeedancePricePerSec(tier, mode, speed);
          },
        });
        const audioBtn = kit.toggle({
          widgetName: "generate_audio",
          onLabel: "Audio: On",
          offLabel: "Audio: Off",
          minWidth: "114px",
        });
        const ctrlRow = kit.row(durationScrub, audioBtn);

        return {
          elements: [topRow, modeStack, promptBox, specRow, aspectSeg, ctrlRow],
          onSync(n) {
            const m = String(findWidget(n, "mode")?.value || "text-to-video");
            const sp = String(findWidget(n, "speed")?.value || "normal");
            const isTurbo = sp === "turbo" && SEEDANCE_TURBO_MODES.has(m);

            const showAspect = m === "text-to-video" || m === "reference-to-video";
            aspectSeg.el.style.display = showAspect ? "" : "none";

            const showFormat = !isTurbo && SEEDANCE_TURBO_MODES.has(m);
            fmtSeg.el.style.display = showFormat ? "" : "none";

            const showDuration = m !== "video-edit" && m !== "motion-control" && m !== "talking-avatar";
            const showAudio = m !== "talking-avatar";
            durationScrub.el.style.display = showDuration ? "" : "none";
            audioBtn.el.style.display = showAudio ? "" : "none";
            ctrlRow.style.display = (showDuration || showAudio) ? "" : "none";
          },
        };
      },
    },
  ],
});
