# Print Companion Home

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md)

This optional add-on opens Companion at the main address of your Snapmaker U1. It preserves printer selection and links to other Fluidd tabs.

1. Install [Print Companion via Bespok3d](../../docs/bespok3d/INSTALL.md) on a U1 with stock Fluidd. Home needs the original nginx location `/` and no other exact match `location = /`.
2. Select `print-companion-home` in Bespok3d or add `--with-home` to the CLI installation. CLI and EXE update Home automatically once installed.
3. Open the printer address to check Companion. Use `/index.html#/` for stock Fluidd. To restore the original home page, remove only the Home add-on.
