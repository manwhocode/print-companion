# Print Companion · U1 user guide (Bespok3d)

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

[Installation](../../INSTALL.md) · [Print Companion](../../README.md)

## First checks

Open `/print-companion/#/u1-filaments` on your printer. Check the spool, material and remaining weight on each of the four heads before using the print controls. This build includes inventory, print status, maintenance, profiles, dryer, pauses, a camera gallery, Telegram and the public Alexa skill client. Use a trusted LAN with restricted Moonraker access. All clients trusted by Moonraker can request a session.

## Printer modules

Open **Settings → Modules** over trusted HTTPS. The presets change only integrations. Select scheduling, recovery, printer calibrations, calibration models, maintenance, drying, night mode, magnet pauses, feeder settings and the speed test individually. Save the changes. If a module is busy, complete its task and save again. The entire selection stays unchanged until it can be applied. Disabling a module keeps its data and installed files.

Immediate printing and manual pause remain available without scheduling. Maintenance reminders and calibration tests can be enabled separately. The camera, GPT, Telegram and Alexa can each run independently of the other three. A switch cannot install a missing package or provide a feature that the printer firmware does not yet support.

## U1 internet speed test


On an idle printer, open **Settings → Internet speed → Start test**. The U1 measures download speed, upload speed and TCP latency over its own internet connection. The color scale rates download speed from **Poor** to **Excellent**.

The U1 exchanges up to 72 MB of test data with `speed.cloudflare.com` over HTTPS. Print files stay on the printer. You can stop the test at any time. Starting a print stops it automatically.

| Download speed | Rating |
| --- | --- |
| Below 5 Mbps | Poor |
| 5 to under 20 Mbps | Fair |
| 20 to under 100 Mbps | Good |
| 100 Mbps or more | Excellent |

These ranges are a guide for downloading files. An excellent result can coexist with slow G-code transfers from your computer. Test the local network and the slicer separately if that happens.

## Feeders

Feeder changes and quiet motion presets are read-only in Bespok3d pending dynamic configuration. The standalone service only writes when it can preserve ownership and create a backup.

## Telegram and Alexa

Both connections start unlinked. Set them up in Settings over trusted HTTPS. On HTTP-only printers, open a private SSH session on the U1 and run one of these commands.

These sample pairing commands use Bespok3d. For CLI replace the script path with `/usr/lib/print-companion-cli/current/files/pair.py`.

```sh
python3 -I -B /userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py
python3 -I -B /userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py alexa
```

- **Telegram** (first command) — choose `pair`, open the private link and press **Start**. Configure error photos, completion photos and chat controls separately.
- **[U1 Companion skill](../../alexa-skill/broker/README.md)** (second command) — choose `pair`, say the eight digits to the skill and enter its four-digit reply. Access to the matching Amazon skill and relay is required. Check both integrations after importing data.
- **Announcements** — configure the Amazon session in **Settings → Alexa** over trusted HTTPS. Select devices, test sound on each and edit phrases by language before enabling automatic notifications. The U1 handles these settings independently of skill pairing. No PC helper is needed.

## GPT

GPT defaults to one-question, read-only advice. Use trusted HTTPS or run `pair.py` with the `gpt` argument in a private SSH session. Each request uses a user-supplied OpenAI API key and model. The printer forwards the question and only the selected readings to the [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create/). API usage can incur charges. The plugin does not persist the key or conversation and supplies no printer tools to the model. Enable suggestions only when you can see the printer. Check the proposed action and its target independently. One explicit confirmation authorizes one action for up to 20 seconds. Calibration can heat and move the machine. Flow calibration saves K. Commands go through the existing U1 control checks. See [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) for the model requirement.

## Camera and private data

The camera backend uses `127.0.0.1:18786` and nginx serves it at `/print-companion/camera/`. Keep port 18786 free. No external camera listener or new TLS certificate is installed. Photos and linked accounts reside in the service data folder outside the web root. They are separate from inventory exports. Treat retained service data as confidential.
