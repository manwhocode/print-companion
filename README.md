**Independent project.** Print Companion (formerly U1 Companion, by IVde / manwhocode) is not affiliated with `zkasuran/u1-companion`, the Home Assistant integration and Klippy simulator. **Print Companion runs directly on Snapmaker U1: core features require no separate server, mini PC, Raspberry Pi, Home Assistant host or always-on computer, and no purchase of extra hardware.** Optional Alexa, Telegram and GPT features use their respective services/accounts; an existing phone or browser can open the interface. Upstream Fluidd/Snapmaker attribution and licenses remain preserved.

## Watch Print Companion in action

[![Print Companion — Watch the full 18:37 demonstration on YouTube](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

**[▶ Watch the full 18:37 demonstration on YouTube](https://www.youtube.com/watch?v=a3_lz2_JgmM)**

## Inside Print Companion

**My spools — material, color, balance and calibration**

<img src="docs/assets/showcase-spools.png" alt="My spools — material, color, balance and calibration" width="600">

**Toolhead material and color settings**

<img src="docs/assets/showcase-toolheads.png" alt="Toolhead material and color settings" width="900">

**Telegram — print controls, photos, lighting and GPT**

<img src="docs/assets/showcase-telegram.png" alt="Telegram — print controls, photos, lighting and GPT" width="600">


---

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Public beta v0.1.1-beta.5.**

Download the universal installers: **[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe)** · **[macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip)**. Installation, updating and removal are supported. This is beta software; physical print recovery remains experimental.


# Print Companion

**Your smart 3D printing assistant.**

Spools, printing and maintenance for Snapmaker U1. Unofficial companion UI built on Snapmaker Fluidd, with local Python services.

**Full SSH installer, early access.** Installation, uninstallation and updating have been tested successfully by the author on a physical U1. Most features have also been tested and work. Automated Linux tests cover installation and rollback; unsupported firmware or conflicting custom setups are rejected before installation.

[Русский](README.ru.md) · [Installation guide](INSTALL.md) · [Установка по-русски](INSTALL.ru.md)

## Planned features

- Alexa voice control in English and German.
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
