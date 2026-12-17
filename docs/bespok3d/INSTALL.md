# Print Companion on the U1 · Bespok3d installation

**English** · [Русский](INSTALL.ru.md) · [Deutsch](INSTALL.de.md)

[Download 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Home add-on](../../print-companion-home/doc/README.md) · [User guide](../../print-companion/doc/README.md)

The signed **.b3**, Windows **EXE** and **CLI ZIP** install the same plugin. Choose one method. Use the files from the same release and check `VERSION` and `SHA256SUMS`. The [standalone SSH installer](../../INSTALL.md) is a separate edition.

## Before you start

1. Check the tested configuration. It uses stock U1 firmware **2.1.2**, Bespok3d Desktop **0.7.8 Staging**, daemon **0.16.0**, U1 adapter **1.2.0** and jinni **0.3.0**. Pair the PC with the U1 in Bespok3d. Keep the local pairing profile private.
2. Export a full Companion backup. Cancel scheduled starts, finish any active jobs, switch off heaters and let the printer cool. When switching from standalone, uninstall it first and verify normal printer operation. Never run both editions together.
3. Extract the CLI ZIP. In that folder, use Python 3.10 or later on the paired PC. Replace `PRINTER_IP` with the U1’s local IP. Run the following check even before importing a .b3 manually. Bespok3d Desktop uploads the package before the plugin can check memory.

```sh
python install.py --ip PRINTER_IP --check
```

The U1 needs at least **384 MiB of available RAM**. If it has less, restart the idle printer and check again. To verify both packages offline, run `python install.py --self-test`.

## Choose one method

Installation adds Klipper extras and restarts Klipper and the web server. The web server reads the static location as root. The worker needs the non-root Klipper account.

- **Bespok3d Staging** — select local installation, open the `print-companion` .b3 and review permissions. If signature verification fails, check the publisher key. Leave verification enabled.
- **Windows** — run the EXE from this prerelease, enter the U1 IP and confirm. The default profile is Bespok3d Staging. For the regular desktop profile, launch with `--edition Bespok3d`.
- **CLI** — run the command below in the extracted folder.

```sh
python install.py --ip PRINTER_IP
```

**Optional Home add-on.** Append `--with-home` on first install or add `print-companion-home` separately in Bespok3d. CLI and EXE update an existing Home add-on automatically. The main printer address opens Companion and stock Fluidd remains at `/index.html#/`.

## Verify and restore

Open `http://PRINTER_IP/print-companion/#/u1-filaments`. Use trusted HTTPS before entering secrets. In **Settings → Data and backups**, preview the full export. For the first transfer into an empty database on the same U1, restore from file to bring over assignments. Merge preserves existing assignments, including empty slots. Check all four heads, materials, spool balances and integrations. The plugin uses separate Moonraker data and command queues. Pending print actions are never imported.

## Troubleshooting and rollback

If installation fails, keep the backup and installation log. Check the U1 in Bespok3d before retrying. To roll back, export new data, disconnect Alexa, disable Telegram and cancel schedules. When the printer is idle and cool, uninstall via Bespok3d with data retention. Verify stock Klipper and web access before reinstalling standalone. Restore your backup if needed. Feeder settings in `printer.cfg` remain in effect after removal.
