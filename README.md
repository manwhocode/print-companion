# Print Companion

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion runs directly on the Snapmaker U1.** Check your spools, manage a print and track maintenance from a phone or computer. This unofficial interface builds on Snapmaker Fluidd and local Python services. Core functions work without an extra server or always-on PC. Alexa, Telegram and GPT use their own accounts and services.

This experimental Staging submission shares code with the CLI edition. The proposed [U1 hooks](https://github.com/Bespok3d/u1-base/pull/11) are separate. The managed camera uses a recent frame without moving the printer.

| Branch | Distribution | Purpose |
| --- | --- | --- |
| main | Standalone CLI | Personal and competition builds. Includes the original selective Max Boost adapter. |
| bespok3d | Print Companion Suite | 19 modules for Bespok3d. Home is optional. Only stock speed and flow are available until u1-base supports selective motion control. |

In Bespok3d, automatic print profiles, layer pauses and dryer heating also depend on new base services. Feeder and quiet motion settings are read-only. The [integration proposal](docs/u1-base-proposal.md) describes the missing hooks.

<a id="installation"></a>

## Installation

[Installation](INSTALL.md) · [User guide](docs/guide/README.md) · [Alexa](alexa-skill/README.md) · [Build](docs/BUILD.md)

## Features

In **Library → Snapmaker catalog**, pick a store region and choose **Update library**. The printer checks Snapmaker first. If the store limits requests or the connection fails, Companion can use the [daily public catalog](https://github.com/manwhocode/print-companion/tree/catalog-data). It keeps the last usable copy and shows the source date. Your spools stay on the U1. EU store links include a referral code.

- **[U1 internet speed test](docs/guide/README.md#u1-internet-speed-test)**
- Color library and physical spool inventory, manufacturers/materials, empty-spool tare weights, remaining filament and cost accounting.
- QR labels and NTAG216 NFC workflows. Browser NFC availability depends on phone/browser. iPhone writing uses an NFC app.
- Print controls, delayed start, timed pause and pauses by layer for magnets, with stock U1 methods and safety checks.
- Filament K calibration, profile inheritance, nozzle/bed temperatures, usage/error export, maintenance reminders, cover-fan night mode and bed drying.
- Optional Alexa voice notifications and GPT/Codex assistant, with separately stored credentials and configurable action confirmation.
- Print Companion translations in 21 supported UI languages.

## Modules

Open **Settings → Modules** over trusted HTTPS. Select a preset or change individual switches, then save. **Lite** turns off all five integrations. **Standard** adds the camera, Telegram and automatic notifications. **Pro** also enables Alexa. **Full** adds GPT. Only installed services can be enabled. Existing account links and spool records stay on the printer.

The presets change only integrations. Select scheduling, recovery, printer calibrations, calibration models, maintenance, drying, night mode, magnet pauses, feeder settings and the speed test individually. Save the changes. If a module is busy, complete its task and save again. The entire selection stays unchanged until it can be applied. Disabling a module keeps its data and installed files.

Without a camera, Telegram still supports printer controls and sends text alerts. Turning off Telegram leaves the local gallery and Alexa available. The notifications switch pauses automatic Telegram delivery and Alexa announcements while commands remain available. Print completion never waits for a photo.

The module panel reports support for saved K, temperature profiles and Max Boost separately. Support depends on the printer integration. Each job still needs compatible G-code and a matching spool. Without a motion filter, the Bespok3d edition offers manual speed and flow adjustments. Selective boost requires additional support in u1-base.

Companion loads other Fluidd screens and the QR decoder on demand. Integrations disabled at startup can be enabled here later without restarting the printer.

## U1 internet speed test


On an idle printer, open **Settings → Internet speed → Start test**. The U1 measures download speed, upload speed and TCP latency. The color scale rates download speed from **Poor** to **Excellent**. Local G-code transfers use a different network path.

<a href="docs/assets/u1-internet-speed-en.png"><img src="docs/assets/u1-internet-speed-en.png" width="460" alt="U1 internet speed test, sample readings"></a>

[How to read the scale](docs/guide/README.md#u1-internet-speed-test)

## Voice control through Alexa

In English (US) and German (DE), ask for status, pause or resume a print, hear available commands, level the bed, calibrate dynamic flow on one or all heads, or run X/Y vibration compensation. Confirm calibrations by voice. Use the [personal skill](alexa-skill/README.md) with six digits or the [shared U1 Companion skill](alexa-skill/broker/README.md) with eight. Store availability depends on Amazon approval.

## Watch Print Companion in action

[![Print Companion · YouTube](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

[▶ Watch the full demonstration · 18:37](https://www.youtube.com/watch?v=a3_lz2_JgmM)

## Inside Print Companion

The dashboard shows print controls, live speed, statistics and four heads. Settings include seven accent colors. Screenshots use sample data.

<a href="docs/assets/beta-7/01-dashboard.png"><img src="docs/assets/beta-7/01-dashboard.png" alt="Dashboard"></a>

Click any screenshot to open it at full size.

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/02-travel-speed.png"><img src="docs/assets/beta-7/02-travel-speed.png" alt="Travel speed" width="390"></a><br><strong>Travel speed</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/03-filament-stock.png"><img src="docs/assets/beta-7/03-filament-stock.png" alt="Filament stock" width="390"></a><br><strong>Filament stock</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/04-settings.png"><img src="docs/assets/beta-7/04-settings.png" alt="Settings and theme colors" width="390"></a><br><strong>Settings and theme colors</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/05-maintenance.png"><img src="docs/assets/beta-7/05-maintenance.png" alt="U1 maintenance" width="390"></a><br><strong>U1 maintenance</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/06-spool-for-head.png"><img src="docs/assets/beta-7/06-spool-for-head.png" alt="Assign a spool" width="390"></a><br><strong>Assign a spool</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/07-print-errors.png"><img src="docs/assets/beta-7/07-print-errors.png" alt="Print errors" width="390"></a><br><strong>Print errors</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/08-filament-drying.png"><img src="docs/assets/beta-7/08-filament-drying.png" alt="Filament drying" width="390"></a><br><strong>Filament drying</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/09-my-spools.png"><img src="docs/assets/beta-7/09-my-spools.png" alt="My spools" width="390"></a><br><strong>My spools</strong></td>
  </tr>
</table>

<details>
<summary>Telegram bot</summary>

<img src="docs/assets/showcase-telegram.png" alt="Telegram print controls, photos, lighting and GPT" width="600">

</details>

## License

GPL-3.0. See LICENSE and NOTICE.md. Snapmaker and Fluidd retain their names and upstream copyrights.

---

## Support development

If you enjoy Print Companion, a coffee helps fund new features, bug fixes and usability improvements. Thank you!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
