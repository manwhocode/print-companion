# Public U1 Companion skill

The public skill uses one Cloudflare Workers service for all printers. A printer opens its own outbound WebSocket after its owner confirms pairing in Print Companion. The private Alexa-hosted setup in the parent folder remains available for individually managed skills.

## Deploy the development service

1. In the project owner's Cloudflare account, create a Workers Free project and a D1 database named `u1-companion-alexa`. Use the intended data location when creating the database. Put its ID in `wrangler.toml`, apply `schema.sql` with Wrangler D1, and deploy the Worker with the bindings in that configuration.
2. Generate a 32-byte random token as hexadecimal. Store it as the Worker's `SKILL_TOKEN` secret and as `U1_ALEXA_BROKER_TOKEN` in the Alexa deployment. Create `public_config.json` in the private Alexa project with `skillId` and `broker` set to the existing skill ID and the deployed HTTPS origin on `workers.dev`. For an Alexa-hosted project where an environment secret can't be set, add the token to that private file as `brokerToken`. Keep `url` and `key` absent in the public configuration. To roll back to personal mode, remove `public_config.json` from the Alexa project and redeploy. Keep it out of the repository and public releases.
3. Configure the skill manifest's `SKILL_DISABLED` event subscription using the current Alexa endpoint. The broker deletes the account's registration when it receives the event. Changing the Worker's token presently invalidates existing Alexa account mappings and pending codes, so keep the token stable across application updates. [Alexa skill manifest reference](https://developer.amazon.com/en-US/docs/alexa/smapi/skill-manifest.html#events)
4. Set `PUBLIC_BROKER` in `backend/u1_public_voice.py` to the deployed origin before building the printer release. Publish the release and the matching privacy notice, then use their permanent public URLs for the store and instructions.
5. In Amazon Development, verify status, time remaining, two independent pairings and disconnect. Use a separate representative test printer or a test instance explicitly identified as simulated in the review instructions. Do not send a personal Amazon login, permanent cloud token, or credentials for a personal printer to certification. Reviewers need to be able to complete pairing and test the advertised features. Send for review once the test environment and installation are publicly usable.

## Connect a printer

1. Install [Print Companion beta.9](https://github.com/manwhocode/print-companion/releases/tag/v0.1.1-beta.9) on your Snapmaker U1. Enable **U1 Companion** in the Alexa app once it is available in the Alexa Skills Store. Use an English (US) or German (DE) device setting.
2. In Print Companion, open **Add-on settings → Alexa → U1 Companion public skill**. Get a pairing code. It expires in five minutes.
3. Say “Alexa, open printer helper” or “Alexa, starte Druck Helfer.” Then say “link printer with code” or “Drucker verbinden mit,” followed by the eight digits shown in Print Companion.
4. Compare the verification number spoken by Alexa with the number in Print Companion and confirm in Print Companion. Use the same Alexa account to ask for printer status.
5. To switch printers or remove the account mapping, disconnect in Print Companion first.

One printer can be linked per Alexa account. Anyone who can invoke the skill on that account's Alexa devices may request commands. Print and movement commands retain Companion's existing confirmations and safety checks.
