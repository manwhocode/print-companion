## New in 0.1.46-pre · Install via Bespok3d Staging

> **You can now install Print Companion on your Snapmaker U1 through Bespok3d.** While the catalog listing is under review, use the Windows EXE or CLI from the release below with your paired printer.
>
> [Staging catalog submission #104](https://github.com/Bespok3d/main-index/pull/104) passed the automated check and is awaiting review by the Bespok3d team.

[Download Print Companion 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Setup and rollback](print-companion/doc/README.md) · [Home add-on](print-companion-home/doc/README.md) · [Source and credits](docs/bespok3d/SOURCE.md)

This release requires Bespok3d 0.7.8 Staging and its U1 adapter. The optional Home add-on opens Companion at the printer address and keeps Fluidd at `/index.html#/`.

Export your backup and remove the standalone installation before switching. Wait until the U1 is idle and cool. Check for at least 384 MiB of available RAM before upload with `python install.py --ip PRINTER_IP --check` from the extracted ZIP. Installation restarts Klipper and the web server. The SSH instructions below apply only to the standalone edition.

**Print Companion runs directly on Snapmaker U1.** Core features work without a separate server, an always-on computer, or extra hardware. Optional Alexa, Telegram and GPT features use their respective services and accounts. You can open the interface from a phone or a web browser. Upstream Fluidd and Snapmaker attribution and licenses remain preserved.

## U1 internet speed test · 0.1.48-pre

**Tested on a Snapmaker U1.** This preview is available in the 0.1.48-pre test build. The 0.1.46-pre download above and the current Bespok3d submission do not include it.

On an idle printer, open **Settings → Internet speed → Start test**. The U1 measures download speed, upload speed and TCP latency over its own internet connection. The color scale rates download speed from **Poor** to **Excellent**.

<a href="docs/assets/u1-internet-speed-en.png"><img src="docs/assets/u1-internet-speed-en.png" width="460" alt="Example of the U1 internet speed test with download, upload and TCP latency"></a>

[How to read the scale and what the test measures](print-companion/doc/README.md#u1-internet-speed-test)

## Voice control through Alexa

Print Companion v0.1.1-beta.8 adds English (US) and German voice commands for bed leveling, dynamic flow calibration for one or all toolheads, and X/Y vibration compensation. Alexa can also check print status, pause and resume a job, and read out the command list. Calibration requires a spoken confirmation. [Set up the personal Alexa skill](alexa-skill/README.md). Beta.9 also supports pairing with the shared U1 Companion skill, which requires Amazon certification before it appears in the Alexa Skills Store. [Shared skill setup](alexa-skill/broker/README.md).

## Watch Print Companion in action

[![Print Companion — Watch the full 18:37 demonstration on YouTube](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

**[▶ Watch the full 18:37 demonstration on YouTube](https://www.youtube.com/watch?v=a3_lz2_JgmM)**

## Inside Print Companion

The new dashboard brings print controls, live speed, printer statistics and the four toolheads onto one page. Settings include seven accent colors. These screenshots show the running interface with sample data.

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


---

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Public beta v0.1.1-beta.8.**

Download the universal installers: **[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe)** · **[macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip)**. Installation, updating and removal are supported. This is beta software; physical print recovery remains experimental.


# Print Companion

**Your smart 3D printing assistant.**

Spools, printing and maintenance for Snapmaker U1. Unofficial companion UI built on Snapmaker Fluidd, with local Python services.

**Full SSH installer, early access.** Installation, uninstallation and updating have been tested successfully by the author on a physical U1. Most features have also been tested and work. Automated Linux tests cover installation and rollback; unsupported firmware or conflicting custom setups are rejected before installation.

[Русский](README.ru.md) · [Installation guide](INSTALL.md) · [Установка по-русски](INSTALL.ru.md)

## Planned features

- Resume printing after cancellation or a prolonged stoppage.
- Start printing from a selected layer rather than the first layer.

These features are planned or under development and are not yet presented as fully verified functionality.

## Install

**Windows:** [Download the universal EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe). Enable Root Access / SSH in the printer settings, enter its IP and choose Install, Update or Uninstall. The factory password is used automatically; check “I changed the SSH password” only if you need to enter your own. It includes a license/risk acknowledgement checkbox and always fetches the current module installer. [Details and limitations](desktop/README.md).

**Command line:** the SSH method below remains available on Windows/macOS/Linux.

Enable SSH/root access on your U1, keep it idle with heaters off, and connect from Windows Terminal or macOS Terminal:

```sh
ssh root@PRINTER_IP
```

Replace `PRINTER_IP` with your printer's address and enter its SSH password. Then paste **inside that SSH session**:

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Confirm the displayed plan once. The installer downloads all components, checks their hashes, backs up replaced files, installs the UI/services, restarts idle Klipper and prints the browser address. You do not need npm, Python or a desktop installer on your PC. See [INSTALL.md](INSTALL.md) for prerequisites, verification and rollback.

**Fresh user libraries are empty.** Only the public Snapmaker catalog is built in. Configure your own GPT/Amazon accounts and external access after installation; no owner's email, spools, print history or credentials are shipped.

## Features

- **Internet speed test (0.1.48-pre preview).** [Measure the U1’s connection](print-companion/doc/README.md#u1-internet-speed-test) before troubleshooting a slow download.
- Color library and physical spool inventory, manufacturers/materials, empty-spool tare weights, remaining filament and cost accounting.
- QR labels and NTAG216 NFC workflows; browser NFC availability depends on phone/browser. iPhone writing uses an NFC app.
- Print controls, delayed start, timed pause and pauses by layer for magnets, with stock U1 methods and safety checks.
- Filament K calibration, profile inheritance, nozzle/bed temperatures, usage/error export, maintenance reminders, cover-fan night mode and bed drying.
- Optional Alexa voice notifications and GPT/Codex assistant, with separately stored credentials and configurable action confirmation.
- Optional temporary HTTPS external access with a locally generated pairing code, protected API and revocable WebSocket sessions.
- Print Companion translations in 21 supported UI languages.

## Repository layout

- `frontend/`: current Vue 2 / Vuetify / TypeScript source and tests.
- `backend/`: current deployed Python service sources; `backend/u1_ai/` is the assistant sidecar.
- `remote-access/`: public gateway template and static resources. The control-key placeholder must be generated locally during installation.
- `alexa/`: optional unofficial Alexa bridge source and npm lockfile.
- `services/`: current service-launch references; they assume the tested U1 paths and require resource isolation.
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

Linux/device-specific checks are separate. A passing unit test or build does not certify safe movement or recovery of a physical print. Print recovery remains experimental; verify adhesion and coordinates before any continuation.

## Installation status

The installer includes the full UI, accounting and maintenance, profiles/calibration services, layer pauses, drying, cover-fan controls, and all dependencies for optional Alexa, Codex and external access. Integrations remain disconnected until you configure them. Services target `/home/lava/u1-addons/filament-ui` and private state under `/userdata/u1-addons/`. Runtime binaries are checksum-pinned release assets with upstream licenses, not Git source files. Do not expose port 7125 directly.

## Contributions

Everyone may submit a Pull Request from a fork. The owner controls merges and repository write access. See CONTRIBUTING.md and SECURITY.md. Redistribution and modifications of copies are governed by GPL-3.0, not by repository permissions.

## License

GPL-3.0; see LICENSE and NOTICE.md. Snapmaker and Fluidd retain their names and upstream copyrights.

---

## Support development

Enjoying Print Companion? Buy me a coffee! Your support helps me keep improving the product, add useful features, fix bugs and make it easier for everyone to use. Thank you for supporting the project!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

Follow my projects and models: [Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).

**macOS installer:** [U1-Companion-macOS.zip](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip). Extract the ZIP and open U1-Companion.command in Terminal. Uses built-in SSH; supports install, update and uninstall. macOS execution has not yet been verified on a Mac.

[Personal Alexa voice skill setup](alexa-skill/README.md): control, status and timing commands with German/English sample phrases. Requires pairing and your own Alexa-hosted skill; physical Echo testing is pending.
