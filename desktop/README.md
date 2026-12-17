# Windows · Standalone SSH installer

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

[Download U1-Companion-Setup.exe](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe) · [Requirements and rollback](../INSTALL.md) · [Bespok3d edition](../docs/bespok3d/INSTALL.md)

This portable Windows x64 launcher works over SSH. It includes Python and the SSH client. No administrator rights or installation on the PC are required. If you already use Bespok3d, follow its separate guide. Never run both editions together.

## Install, update or remove

1. Download the EXE from this repository and verify the release checksum. The EXE is unsigned. Windows may show an unknown publisher warning. Keep security protections enabled.
2. Back up your data, enable Root Access / SSH on the U1 and wait until it is idle with heaters off. Open the EXE, read the agreement and warnings, then check the acknowledgement box if you agree.
3. Enter the printer IP. The launcher tries the factory password by default. If you changed it, check **I changed the SSH password** and enter your password. Choose **Install module**, **Update module** or **Uninstall module**.
4. Verify the SSH fingerprint on the first connection. Check the version and operation plan in the console before confirming. Keep the console open and the printer powered until completion.

## What changes

The launcher retrieves the latest published release, verifies the checksum and version of `install.sh` and shows the selected version before preflight. Replace older launchers that used cached copies from `main`. The current launcher can handle future compatible releases. It stores only the printer’s public SSH key and rejects changed keys. It does not save the password.

Removal backs up managed files, removes program components and restores the original Fluidd routes. Libraries, credentials, logs, certificates and the shared persistence flag remain. Modified files or legacy installs without an inventory require manual review. The installer does not reset firmware or issue print, heat or movement commands.

The bundle includes the GPL-3.0 text, third-party notices and an agreement about risks, warranty and liability. The acknowledgement does not restrict GPL rights or mandatory legal rights.

## Build from source

```sh
python -m pip install -r desktop/requirements-build.txt
python desktop/build_windows.py --output desktop/dist
```

Use an isolated Python environment on Windows. The build runs `--self-test` to check dependencies and license files offline without accepting the agreement. Windows installation, update and removal were tested on a physical U1. The [macOS launcher](README-macOS.txt) still needs verification on a Mac.
