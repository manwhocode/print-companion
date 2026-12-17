# Print Companion for Bespok3d

**English** · [Русский](SOURCE.ru.md) · [Deutsch](SOURCE.de.md)

This edition uses the Print Companion GPLv3 sources at commit aa2e814ea773d2e4abe0868cbfe7647e097f06f7. Fluidd, Snapmaker Fluidd and the bundled dependencies keep their respective notices and licenses. The distributions include the notices in doc and files/licenses. See the [original source](https://github.com/manwhocode/print-companion/tree/aa2e814ea773d2e4abe0868cbfe7647e097f06f7) and [repository notices](https://github.com/manwhocode/print-companion/blob/main/NOTICE.md).

## Calibration credits

The temperature and volumetric flow samples are derived from Snapmaker Orca's [calibration assets](https://github.com/Snapmaker/OrcaSlicer/tree/main/resources/calib). See the [upstream guide](https://github.com/Snapmaker/OrcaSlicer/blob/main/doc/calibration/Calibration.md) and [Snapmaker Orca license](https://github.com/Snapmaker/OrcaSlicer/blob/main/LICENSE.txt). The included CAD scripts extract temperature ranges and sections, prepare a U1 build plate and vary the test settings. The original model terms continue to apply.

- [Smart compact temperature calibration tower](https://www.thingiverse.com/thing:2729076) by gaaZolee, adapted by the OrcaSlicer project.
- [Extrusion Test Structure](https://www.printables.com/model/342075-extrusion-test-structure) by Stefan of CNC Kitchen, adapted by the OrcaSlicer project.

## Source layout

The source asset in this release contains the prepared Vue frontend, backend Python modules, Windows installer source, CAD generation scripts, package transforms and tests. The standalone source in this repository remains on its own version line. The Bespok3d installer will not convert a standalone installation.

Build the prepared web source under frontend with Node and npm using the lockfile and Vite. Its dependencies are independent from the registry's dependencies. Backend source is also readable directly in the signed .b3 archives. The staging scripts describe the development build workspace. They use the initial standalone tree in publication/voice-beta8-work and its v0.1.1-beta.9 u1-companion.tar.gz under publication/releases/v0.1.1-beta.9. The pinned builder is Bespok3d/b3-builder at 6a3c75ed4c743dbb0277c2bdf3fcf2067534305f. The local release pipeline also expects the staged U1 SDK, Python, Windows PyInstaller environment, offline calibration packs and a local signing identity. No credentials or private keys are required to read the source. Signing with a different key produces a separate publisher identity.
