# Print Companion 0.1.35-pre feature sources

These files are changes to the Bespok3d staging adapter. They are provided for review alongside the standard application. This branch is not a standalone installer. The default installation and stable release are unchanged.

- The temperature tower panel uses the Snapmaker Orca numbered tower, with 5 degree steps and spool profile limits. Single PLA towers are bundled. Other materials and four-head sets use [optional data packs](https://github.com/manwhocode/print-companion/tree/calibration-towers-v1) pinned by commit and SHA-256.
- Ironing tests use 0.16, 0.20, 0.24 or 0.28 mm layers after the first 0.20 mm layer. Saved results are specific to the layer height.
- The winter theme uses the supplied icon. Live nozzle and bed controls apply to a current print only.
- Read [the calibration guide in Russian](CALIBRATION.ru.md) before use. Verify all calibration files and material ranges on the machine before printing.
