# Print Companion

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion runs directly on the Snapmaker U1.** Check your spools, manage a print and track maintenance from a phone or computer. This unofficial interface builds on Snapmaker Fluidd and local Python services. Core functions work without an extra server or always-on PC. Alexa, Telegram and GPT use their own accounts and services.

## Guides

- [Bespok3d installation and rollback](docs/bespok3d/INSTALL.md) · [U1 user guide](print-companion/doc/README.md) · [Home add-on](print-companion-home/doc/README.md)
- [Standalone SSH](INSTALL.md) · [Windows](desktop/README.md) · [macOS](desktop/README-macOS.txt)
- [Shared Alexa skill](alexa-skill/broker/README.md) · [Personal Alexa skill](alexa-skill/README.md) · [Source and credits](docs/bespok3d/SOURCE.md)

## New in 0.1.46-pre · Install via Bespok3d Staging

[Download Print Companion 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Staging catalog submission #104](https://github.com/Bespok3d/main-index/pull/104)

The catalog submission passed the automated check and is awaiting review. Use the signed .b3 plugin, Windows EXE or CLI ZIP with a paired U1 in Bespok3d 0.7.8 Staging and its U1 adapter. The optional Home add-on opens Companion at the printer address and keeps Fluidd at `/index.html#/`.

Back up your data and uninstall standalone before switching. Wait until the U1 is idle and cool. In the extracted CLI folder, run `python install.py --ip PRINTER_IP --check` to verify at least 384 MiB of available RAM. Installation restarts Klipper and the web server.

## Features

- **[U1 internet speed test](print-companion/doc/README.md#u1-internet-speed-test)** · 0.1.48-pre
- Color library and physical spool inventory, manufacturers/materials, empty-spool tare weights, remaining filament and cost accounting.
- QR labels and NTAG216 NFC workflows. Browser NFC availability depends on phone/browser. iPhone writing uses an NFC app.
- Print controls, delayed start, timed pause and pauses by layer for magnets, with stock U1 methods and safety checks.
- Filament K calibration, profile inheritance, nozzle/bed temperatures, usage/error export, maintenance reminders, cover-fan night mode and bed drying.
- Optional Alexa voice notifications and GPT/Codex assistant, with separately stored credentials and configurable action confirmation.
- Optional temporary HTTPS external access with a locally generated pairing code, protected API and revocable WebSocket sessions.
- Print Companion translations in 21 supported UI languages.

## U1 internet speed test · 0.1.48-pre

**Tested on a Snapmaker U1.** This preview is in the 0.1.48-pre test build. The 0.1.46-pre release and the current Bespok3d submission do not include it.

On an idle printer, open **Settings → Internet speed → Start test**. The U1 measures download speed, upload speed and TCP latency. The color scale rates download speed from **Poor** to **Excellent**. Local G-code transfers use a different network path.

<a href="docs/assets/u1-internet-speed-en.png"><img src="docs/assets/u1-internet-speed-en.png" width="460" alt="U1 internet speed test, sample readings"></a>

[How to read the scale](print-companion/doc/README.md#u1-internet-speed-test)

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

## What's new in beta.7

- Redesigned dashboard, navigation and pop-ups, with seven selectable accent colors and localized labels across 21 interface languages.
- Live speed in mm/s plus separate **Speed / Travel** adjustments in 10-percentage-point steps. The Speed setting preserves marked bridge and overhang extrusion speeds. Separate adjustments require compatible stock U1 firmware and supported Snapmaker Orca or OrcaSlicer G-code.
- Assign a spool directly from **My spools**. Sort the filament stock table by clicking a column heading. Remove individual maintenance and bed-calibration confirmations from the history.
- Open the camera in a pop-up, switch the light, take photos, download selected gallery images, and optionally capture a photo at print completion before the bed lowers.
- Configure Telegram in Settings, receive end-of-print photos, use printer controls and chat with the configured GPT. The in-app GPT supports more printer actions, including bed calibration and camera controls.
- Security improvements.

## Install

[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe) · [macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip) · [SSH guide](INSTALL.md)

**Standalone only.** Enable Root Access / SSH. Keep the printer idle with heaters off. For Windows use the portable launcher. On macOS extract the ZIP and open `U1-Companion.command` in Terminal. Both offer installation, updating and removal. Windows was tested on a U1. Mac execution remains unverified. For a terminal installation on Windows, macOS or Linux, replace `PRINTER_IP` with the printer address.

```sh
ssh root@PRINTER_IP
```

Verify the fingerprint, enter your SSH password and run the next command **inside the SSH session**.

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Review the plan before confirming. The installer checks hashes, creates a backup, restarts idle Klipper and shows the browser address. Fresh personal libraries are empty. Only the public Snapmaker catalog is included.

## Planned features

Resuming after cancellation or a long interruption and starting at a selected layer remain under development. Physical print recovery is experimental.

## Repository layout

- `frontend/`: current Vue 2 / Vuetify / TypeScript source and tests.
- `backend/`: current deployed Python service sources; `backend/u1_ai/` is the assistant sidecar.
- `remote-access/`: public gateway template and static resources. The control-key placeholder must be generated locally during installation.
- `alexa/`: optional unofficial Alexa bridge source and npm lockfile.
- `services/`: current service-launch references. They assume the tested U1 paths and require resource isolation.
- `installer/` and `install.sh`: the complete guided SSH installer, release builder and simulated tests.
- `tools/legacy/`: historical, incomplete installers, retained only as references.

No printer database, user spool data, API key, Amazon cookie, pairing code, TLS key, device backup, log, print model or runtime binary is included.

## Frontend development

Requires Node.js 22 or 24 and npm. From `frontend/`:

```sh
npm ci
npm run type-check
npm run test:unit -- --run tests/unit/u1Clipboard.spec.ts tests/unit/u1LocaleMessages.spec.ts tests/unit/u1ProgramSettings.spec.js
npm run build
```

The frontend host `public/config.json` is a neutral example. Configure your own local printer when running a development server. Do not use a development build to issue unattended printer commands.

## Backend checks

Python 3.11 is the tested printer runtime. From `backend/`, run individual simulated tests, for example:

```sh
python test-u1-ai.py
python test-u1-data-store.py
```

Linux/device-specific checks are separate. A passing unit test or build does not certify safe movement or recovery of a physical print. Print recovery remains experimental. Verify adhesion and coordinates before any continuation.

## Installation status

The installer includes the full UI, accounting and maintenance, profiles/calibration services, layer pauses, drying, cover-fan controls, and all dependencies for optional Alexa, Codex and external access. Integrations remain disconnected until you configure them. Services target `/home/lava/u1-addons/filament-ui` and private state under `/userdata/u1-addons/`. Published releases supply the runtime binaries with fixed checksums and upstream licenses. Do not expose port 7125 directly.

## Contributions

Everyone may submit a Pull Request from a fork. The owner controls merges and repository write access. See CONTRIBUTING.md and SECURITY.md. Redistribution and modifications of copies are governed by GPL-3.0.

## License

GPL-3.0. See LICENSE and NOTICE.md. Snapmaker and Fluidd retain their names and upstream copyrights.

---

## Support development

If you enjoy Print Companion, a coffee helps fund new features, bug fixes and usability improvements. Thank you!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
