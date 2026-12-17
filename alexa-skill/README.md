# Personal Alexa skill · Print Companion

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

For **U1 Companion** with an eight-digit code, follow the [shared skill guide](broker/README.md). This page covers the personal Alexa-hosted skill with a **six-digit** code. Voice control is off by default. It runs in your Amazon account independently of announcements. No GPT key or Home Assistant is required. Amazon sets hosting quotas.

## Connect the personal skill

1. Update Companion to alpha.15 or newer. Enable external access and verify the printer's public HTTPS URL. Do not forward the Moonraker port on your router.
2. Sign in at https://developer.amazon.com/alexa/console/ask with the account that owns the Echo. Complete developer registration and review any terms yourself if prompted.
3. Create a Custom skill, Alexa-hosted (Python), in English (US) or German (DE). Development testing does not require publishing it in the store.
4. Copy the Skill ID into Companion → Settings → Alexa → Voice control. The endpoint is your external URL followed by `/u1-alexa/skill`.
5. Set up the connection and download skill settings. This generates a **private config.json containing the HMAC secret**. Never publish it in GitHub, messages or library exports. Setting up again rotates the key, disables commands and clears the old account binding.
6. In Amazon's Code tab, use `lambda/lambda_function.py` and `lambda/voice_messages.json` and put the downloaded private `config.json` beside it. Set the handler to `lambda_function.lambda_handler`. No dependencies are needed. Save and Deploy. The empty public config.json is only a template.
7. In Build → Interaction Model → JSON Editor import the matching locale JSON from `models/`. Save and Build Model. Set Test to Development. Echo must use the same account and the model's language.
8. Enable voice control, generate a six-digit code and use it within five minutes. Say “Alexa, open Printer Helper”, wait, then say “My pairing code is [six digits]”. In German say “Alexa, öffne Druck Helfer”, wait, then say “Mein Verbindungscode ist [sechs Ziffern]”.
9. Wait for confirmation and check status and time left. Test movement and printing only while present at the printer with a separate test model.

If the tunnel changes, update only `url` in the private `config.json` and deploy again. Disable voice control and external access before updating or removing Companion.

## Commands

After opening the skill, say “commands” or “Befehle”. Telegram lists English phrases under `/commands`. The supplied models cover nine languages and 16 locales. Russian is not a recognition language in this package.

| Action | English (US) | Deutsch (DE) |
|---|---|---|
| Status | status | Druckerstatus |
| Estimated time left | time left | wie lange dauert der Druck noch |
| Pause | pause print | pausiere den Druck |
| Resume | resume print | setze den Druck fort |
| Cancel print | cancel print | brich den Druck ab |
| Repeat the last print | reprint last | wiederhole den letzten Druck |
| Pause and lower the bed | lower bed | pausiere und senke das Bett ab |
| Pause for ten minutes | pause ten minutes | pausiere für zehn Minuten |
| Cancel automatic resume | cancel timer | automatisches Fortsetzen abbrechen |
| Print a favorite | print favorite [name] | drucke den Favoriten [Name] |
| Enable night mode | night on | Nachtmodus einschalten |
| Restore automatic fans | night off | Nachtmodus ausschalten |
| Errors | errors | warum hat der Drucker angehalten |
| Maintenance | maintenance | wann ist die Wartung fällig |
| Level the bed | calibrate bed | Druckbett kalibrieren |
| Flow on head 2 | calibrate head two | Fluss für Druckkopf zwei kalibrieren |
| Flow on all heads | calibrate all heads | Fluss für alle Druckköpfe kalibrieren |
| X/Y vibration compensation | calibrate vibration | Vibrationskompensation kalibrieren |
| List commands | commands | Befehle |

## Confirmations and limits

For calibration, answer “yes” or “ja” within **25 seconds**, or “no” or “nein” to cancel. Flow calibration adjusts pressure advance (K). Vibration compensation measures both axes.

Launches, resumes, cancellations, bed movement and timed automatic resumption require Yes/No confirmation. Confirmations expire after a minute and are bound to the current Alexa session. Repeat/favorite starts use T1–T4 → heads 1–4 and bed leveling. The skill names the file before asking to confirm the clear bed and loaded spools. Use the normal UI for a different mapping. Existing Companion checks revalidate the job, file, spools and motion state.

“Alexa Stop” ends the dialogue. Use the explicit “cancel the print” command for print cancellation. Stop is different from pause. No voice emergency-stop replacement is provided. Night mode affects only cover fans and retains temperature protections. Switching it off restores native fan control.

Requests are signed, paired to the Amazon account, timestamp-checked and deduplicated. A timeout never automatically retries a command. Check the printer before issuing another command. A spoken “request sent” does not mean motion has completed. Pairing authenticates an account, not an individual voice. Other people near devices on that account can speak commands.

Queued control commands expire after six seconds, so a stalled service cannot execute an old command much later. The verified stock filament-tangling warning permits manually confirmed resumption after the cause is fixed. Other active faults remain blocked. Timed automatic resumption does not bypass this warning.

Requests also check the skill ID. Verify recognition on a real Echo, Amazon deployment and physical operation separately.

## Languages

| Language | Locales | Invocation |
|---|---|---|
| en | en-AU, en-CA, en-GB, en-IN, en-US | printer helper |
| de | de-DE | druck helfer |
| fr | fr-CA, fr-FR | assistant imprimante |
| es | es-ES, es-MX, es-US | ayudante impresora |
| it | it-IT | assistente stampante |
| pt | pt-BR | assistente impressora |
| nl | nl-NL | printer assistent |
| ja | ja-JP | プリントヘルパー |
| ar | ar-SA | مساعد الطابعة |

Use Language Settings → Sync Locales to share one model across regional variants. Dutch favorites use a number in the order of the favorite-model list (for example, “druk favoriet nummer één af”); Alexa does not support free-name SearchQuery slots in Dutch. The filename is always read back before confirmation. Other languages support the model name.

These public translations, models and empty configuration templates can be shared and reused. Each user creates their own hosted skill and private connection/pairing. Never share the generated key, Amazon account or printer URL as a preset. UI translations remain independent of Amazon wording. UI-only languages cannot be made into Alexa recognition languages by translation.
