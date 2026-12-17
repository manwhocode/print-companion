# Print Companion for Snapmaker U1 · Bespok3d prerelease

Install on an idle U1 with stock firmware 2.1.2, Bespok3d Desktop 0.7.8 Staging, daemon 0.16.0 and U1 adapter 1.2.0 with jinni 0.3.0. Installation changes Klipper extras and restarts Klipper and the web server. The web server reads the static location as root. The worker requires the non-root Klipper account.

Check available RAM before upload. This build requires a minimum of 384 MiB available on the U1. If memory is low, restart the idle printer and check again. The desktop client uploads the package before the plugin can run any checks. Use the bundled installer with --check before local import.

Export your full Print Companion backup before switching. Remove standalone and verify the stock printer is working before installation. Never run both editions together. Open `/print-companion/#/u1-filaments` and use Settings → Data and backups to preview and import your backup. Check all four assignments, materials and balances before using controls. This build uses separate Moonraker data and command queues. It does not import pending print actions.

For the first transfer to an empty database on the same printer, choose the full backup and restore from file to bring over the head assignments. Merge preserves existing assignments, including empty slots.

This build includes inventory, print status, maintenance, profiles, dryer, pauses, a camera gallery, Telegram and the public Alexa skill client. Use a trusted LAN with restricted Moonraker access. All clients trusted by Moonraker can request a session.

Feeders shows active and saved mappings and left/right preload. An explicit confirmation saves a backup under filament-ui-data/feeder-settings before writing printer.cfg and requesting Klipper restart. Read-only mode applies if the service lacks permission or cannot preserve file ownership. Restoring the defaults in the form does not write anything until applied. Uninstalling the plugin does not revert feeder edits.

GPT defaults to one-question, read-only advice. Use trusted HTTPS or run pair.py with the gpt argument in a private SSH session. Each request uses a user-supplied OpenAI API key and model. The printer forwards the question and only the selected readings to the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create/). API usage can incur charges. The plugin does not persist the key or conversation and supplies no printer tools to the model. Enable suggestions only when you can see the printer. Check the proposed action and its target independently. One explicit confirmation authorizes one action for up to 20 seconds. Calibration can heat and move the machine. Flow calibration saves K. Commands go through the existing U1 control checks. See [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) for the model requirement.

Configure Alexa announcements in Settings → Alexa over trusted HTTPS. The printer handles the Amazon session, devices, sound tests and per-language phrases. No PC helper is needed. The public skill and announcement login are independent. Confirm the test on each device before enabling automatic notifications.

The camera backend uses 127.0.0.1:18786 and Nginx serves it at /print-companion/camera/. Keep port 18786 free. No external camera listener or new TLS certificate is installed. Photos and linked accounts reside in the service data folder outside the web root. They are separate from inventory exports. Treat retained service data as confidential.

Telegram and Alexa start unlinked. Configure them in Settings over trusted HTTPS. On HTTP-only printers, use an interactive SSH terminal on the U1. Run `python3 -I -B /userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py` for Telegram or append ` alexa` for Alexa. For Telegram, choose pair and press Start through the private link. Error photos, completion photos and private chat controls are independent options. For Alexa, choose pair, speak the eight digits to the skill and enter its four-digit reply. Using Alexa requires access to the matching Amazon skill and its relay. Check each integration separately after import.

## U1 internet speed test

**Preview in the 0.1.48-pre test build.** Release 0.1.46-pre and the current Bespok3d submission do not include this feature.

On an idle printer, open **Settings → Internet speed → Start test**. The U1 measures download speed, upload speed and TCP latency over its own internet connection. The color scale rates download speed from **Poor** to **Excellent**.

The U1 exchanges up to 72 MB of test data with `speed.cloudflare.com` over HTTPS. Print files stay on the printer. You can stop the test at any time. Starting a print stops it automatically.

| Download speed | Rating |
| --- | --- |
| Below 5 Mbps | Poor |
| 5 to under 20 Mbps | Fair |
| 20 to under 100 Mbps | Good |
| 100 Mbps or more | Excellent |

These ranges are a guide for downloading files. An excellent result can coexist with slow G-code transfers from your computer. Test the local network and the slicer separately if that happens.

## Rollback

To roll back, export new data, disconnect Alexa, turn off Telegram and cancel schedules. Make sure the printer is idle and cool. Uninstall through Bespok3d while retaining data, and verify stock Klipper and web access before reinstalling standalone. Restore the export there if needed.
