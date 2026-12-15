# OCE desktop console and local pairing

Check the loaded version against [OCE 0.6.0](https://github.com/LiarMTTT/ST-Overclocking-Engine/tree/6fda21e5e9b60025e6cc17f0f67ce18fa75852b5). Daily statistics and advanced debugging share a desktop window. Use the same PC or a trusted LAN / Wi-Fi network. SillyDroid and mobile browsers need a direct route to the PC. No relay is provided for Cloud SillyTavern or public internet deployments. If the browser or the network blocks a direct connection, export a diagnostic bundle under OCE → TW 互联 → 本机诊断与日志. Review the contents before sharing.

## 1. Open the window

Use a PC with Node.js. Replace `<skill-root>` with this skill’s directory and quote script paths containing spaces. On Windows, double-click `scripts/oce-console.cmd`. From the skill directory, an agent can run the first command to open the app, or the second to print the local control URL. The last two read saved statistics. The default is `tw-oce-console/latest-telemetry.json` in the system temporary directory. Use `--out-dir` for a separate session directory.

```powershell
node <skill-root>/scripts/oce-console.mjs
node <skill-root>/scripts/oce-console.mjs --no-open
node <skill-root>/scripts/oce-console.mjs snapshot
node <skill-root>/scripts/oce-console.mjs snapshot --file "path/to/latest-telemetry.json"
```

The receiver starts disabled. Choose local only (the default) or a trusted LAN and click 开启接收. If the port is in use, stop the previous receiver first.

## 2. Daily statistics and floor scans

1. Open OCE → TW 互联. On the same PC, enter just the 6-digit PIN. On a phone also enter the PC IPv4 address displayed in the console. The default receiver port is 18920. No phone backend plugin is needed.
2. Performance metrics update automatically after pairing. Scroll the rolecard frontend into view and open 前端体检. A regular scan lasts 3 seconds. 边操作边测 collapses the panel for a 5-second interactive sample. Click the floating indicator to return.
3. The code column uses readable inline scripts. The runtime column covers new registrations during the sample and timings attributable by the browser. Existing intervals may appear only in code. Treat short periods and missing cleanup as clues. Pinning a floor increases memory usage.
4. Click 发送至 TW to send the report manually. The PC sorts by findings and cost. Filter by floor, access, state or finding and export the statistics. Stopping preserves the view. A new receiver clears the previous view. Check the saved timestamp before attributing the latest disk snapshot to a specific run.
5. The 日常统计 profile accepts numeric performance readings, floor IDs, counts, timestamps and fixed statuses. It accepts no chat text, scripts, logs or screenshots and sends no diagnostic commands. The PIN stays out of the snapshot. Keep it out of reports and screenshots.

## 3. Advanced debugging and OCE on/off comparisons

1. Stop reception before switching. Choose 高级调试 and check the network scope. Obtain consent for this run's logs, tick the acknowledgement, then start. Each new session needs fresh consent and pairing.
2. In OCE → TW 互联 → 高级调试工具 select 允许配对旧版日志接收器, then enter the new PIN. This is the name OCE 0.6.0 uses for its log protocol. Pairing starts log transfer. Logs may contain private data.
3. After reproducing a layout issue, get permission and choose 抓取当前画面 in OCE. The PC shows separate receipt times for the screenshot and layout. A layout alone does not establish that an image arrived.
4. Save edits and in-card progress. After approval for switching and screen capture, click 对比开关前后性能 in OCE. Compare average FPS, DOM nodes, live frames and estimated load in the same scenario. A missing hardware thermal reading remains unknown. Load scores cannot establish temperature.
5. Use the new `advanced-*` folder shown by the PC. Its `latest-telemetry.json` may contain logs. Check for `latest-screenshot.png`, `latest-layout-map.json` and `latest-ab-report.json` individually. Stopping keeps the latest view. Optional backend logging has its own switch.

## 4. Agent readback

导出统计 exports only supported metrics and floor fields. Run `node <skill-root>/scripts/oce-console.mjs snapshot --file "path/to/oce-lifecycle-snapshot.json"` for the downloaded file or point it to a specific `latest-telemetry.json`. The default reads the last daily statistics file. Check both reception and scan times. The command omits raw logs, PINs and images.

The existing `scripts/oce-lan-bridge.mjs` CLI remains available for authorized advanced workflows. Stop the other receiver before using the same default port 18920. Keep session files private. Use daily statistics for performance and floor-only work.
