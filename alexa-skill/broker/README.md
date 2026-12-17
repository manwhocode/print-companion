# U1 Companion · Shared Alexa skill

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

The shared skill uses a Cloudflare Worker. Once you approve pairing, your printer opens an outbound WebSocket connection. You only need the steps below to link a printer. The [personal skill](../README.md) has a separate six-digit setup.

## Pair your printer

1. Install a compatible version of Print Companion on the U1 (standalone beta.9 or the Bespok3d edition). Enable **U1 Companion** in the Alexa app if the skill is available to your Amazon account. Set your Echo language to English (US) or German (DE). The store listing depends on Amazon approval.
2. Open **Settings → Alexa → U1 Companion public skill** in Companion. Generate an **eight-digit** code. It lasts five minutes.
3. Open the skill. Wait for the prompt, then say the whole second phrase, including every digit, without pausing before the code.

| Echo | Open the skill | After the prompt |
|---|---|---|
| English (US) | Alexa, open Printer Helper | My pairing code is [8 digits] |
| Deutsch (DE) | Alexa, öffne Druck Helfer | Mein Verbindungscode ist [8 Ziffern] |

4. Alexa reads back **four digits**. Compare them with Companion and confirm only if they match. If prompted for a number in SSH, enter those four digits. Ask for “status” or “Druckerstatus” on the same account. If the code expires, generate another one.
5. To switch printers, disconnect in Companion first. One printer can be linked per Alexa account. Anyone near a device on that account can issue requests. Movement and printing keep Companion’s checks and confirmations.

## For service operators only

The following steps deploy the shared service. Printer owners can skip them.

1. In the project owner's Cloudflare account, create a Workers Free project and a D1 database named `u1-companion-alexa`. Use the intended data location when creating the database. Put its ID in `wrangler.toml`, apply `schema.sql` with Wrangler D1, and deploy the Worker with the bindings in that configuration.
2. Generate a 32-byte random token as hexadecimal. Store it as the Worker's `SKILL_TOKEN` secret and as `U1_ALEXA_BROKER_TOKEN` in the Alexa deployment. Create `public_config.json` in the private Alexa project with `skillId` and `broker` set to the existing skill ID and the deployed HTTPS origin on `workers.dev`. For an Alexa-hosted project where an environment secret can't be set, add the token to that private file as `brokerToken`. Keep `url` and `key` absent in the public configuration. To roll back to personal mode, remove `public_config.json` from the Alexa project and redeploy. Keep it out of the repository and public releases.
3. Configure the skill manifest's `SKILL_DISABLED` event subscription using the current Alexa endpoint. The broker deletes the account's registration when it receives the event. Changing the Worker's token presently invalidates existing Alexa account mappings and pending codes, so keep the token stable across application updates. [Alexa skill manifest reference](https://developer.amazon.com/en-US/docs/alexa/smapi/skill-manifest.html#events)
4. Set `PUBLIC_BROKER` in `backend/u1_public_voice.py` to the deployed origin before building the printer release. Publish the release and the matching privacy notice, then use their permanent public URLs for the store and instructions.
5. In Amazon Development, verify status, time remaining, two independent pairings and disconnect. Use a separate representative test printer or a test instance explicitly identified as simulated in the review instructions. Do not send a personal Amazon login, permanent cloud token, or credentials for a personal printer to certification. Reviewers need to be able to complete pairing and test the advertised features. Send for review once the test environment and installation are publicly usable.
