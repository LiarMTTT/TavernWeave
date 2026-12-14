# ST-Overclocking Engine (OCE) Same-Wi-Fi 6-Digit PIN Live Debugging & Thermal A/B Guide

> **⚠️ Scope Boundary (Read First)**  
> **6-digit numeric PIN pairing works over the SAME LAN / SAME Wi-Fi (or localhost) ONLY** (for example, a SillyDroid / Termux phone and a development PC connected to the same router).  
> **Cloud SillyTavern / public-internet deployments are NOT supported for live PIN pairing** (no public relay tunnel is bundled). For Cloud SillyTavern troubleshooting, instruct the user to click **`📥 下载脱敏诊断包 (.json)`** (Download Sanitized Diagnostic Bundle) inside OCE's `📡 日志` modal and share the exported JSON file offline.

---

## 1. Purpose

When debugging mobile SillyTavern instances (especially **SillyDroid** Android packages or mobile WebViews) for UI layout, multi-hundred-floor lag, or device overheating without USB `adb`:

1. **Zero Backend Plugin Required on Phone**: Pure-frontend OCE installed via GitHub URL can pair directly with the PC Receiver Hub;
2. **6-Digit Numeric PIN (No IP Typing)**: Automatic subnet discovery on the same Wi-Fi;
3. **Real-Device `.png` Viewport Screenshot**: Taint-safe DOM + computed-style + same-origin `<iframe>` visual capture (`latest-screenshot.png` + `latest-layout-map.json`) without OS screen-capture prompts;
4. **Before/After OCE Performance & Thermal A/B Comparison**: Automated side-by-side measurement of total DOM nodes, live `<iframe>` count, scrolling FPS, main-thread Total Blocking Time (TBT), SillyDroid Android `thermalStatus` (`NONE / LIGHT / MODERATE / SEVERE`), and composite thermal load score (`latest-ab-report.md` + `.json`).

---

## 2. Recommended Workflow (PC Receiver Hub -> Phone Enters 6-Digit PIN)

```powershell
# 1. Start the PC Receiver Hub (prints a 6-digit PIN)
node <skill-root>/scripts/oce-lan-bridge.mjs serve --out-dir ./oce-debug-out --auto-screenshot --auto-ab

# 2. Trigger on-demand status, screenshot, or A/B thermal benchmark once paired
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action status --out-dir ./oce-debug-out
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action screenshot --out-dir ./oce-debug-out
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action ab-compare --out-dir ./oce-debug-out
```

## 3. Reverse Discovery Workflow (Target ST Runs OCE `server-plugin`)

```powershell
node <skill-root>/scripts/oce-lan-bridge.mjs connect --pin 123456 --screenshot --ab-compare --out-dir ./oce-debug-out
```
