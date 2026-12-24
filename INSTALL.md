# Print Companion · Installation

[English](INSTALL.md) · [Русский](INSTALL.ru.md) · [Deutsch](INSTALL.de.md)

[Standalone downloads for 0.2.0-pre.21](https://github.com/manwhocode/print-companion/releases/tag/standalone-v0.2.0-pre.21)

Choose **CLI Core** for immediate printing, manual pause, spool inventory, usage and print profiles. Choose **CLI** for the full standalone edition. Install one archive only. In Bespok3d the base selection consists of Print Companion, Inventory, Usage and Print Profiles. Telegram and Alexa share one Node.js runtime. Camera and GPT work without it.

1. Export Companion data and keep the original backup. Never run the two editions together. Use an idle, cool printer with no scheduled job. The installer may restart Klipper and nginx.
2. **Command line** · Extract the trusted CLI ZIP. Verify the archive against the distributor's checksum. Run the first command on the PC to validate its contents. Transfer the extracted directory to the U1. The remaining commands are for an authorized root SSH shell inside that directory on the U1. Review the reported changes before installing. The final command is for rollback only.

   ```sh
   python3 -I -B install.py verify
   python3 -I -B install.py check
   python3 -I -B install.py install
   ```

   `python3 -I -B install.py rollback`

3. **Bespok3d** · Once a signed collection is available, select Print Companion Suite, check permissions and install the matching modules as a set. Install Home only to replace the Fluidd landing page. Remove Home before the suite. The [Staging submission](https://github.com/Bespok3d/main-index/pull/104) is under review. Until it is listed, use the signed experimental packages only on a test setup.
4. Open `/print-companion/#/u1-filaments` on your U1. Check all four assignments before enabling actions. Store data separately before changing edition.

[User guide](docs/guide/README.md)
