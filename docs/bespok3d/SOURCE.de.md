# Print Companion für Bespok3d

[English](SOURCE.md) · [Русский](SOURCE.ru.md) · **Deutsch**

Diese Ausgabe basiert auf dem [Print-Companion-Quellcode](https://github.com/manwhocode/print-companion/tree/aa2e814ea773d2e4abe0868cbfe7647e097f06f7) unter GPLv3, Commit `aa2e814ea773d2e4abe0868cbfe7647e097f06f7`. Hinweise und Lizenzen von Fluidd, Snapmaker Fluidd und den Abhängigkeiten liegen in `doc` und `files/licenses`. Siehe auch die [Hinweise im Repository](https://github.com/manwhocode/print-companion/blob/main/NOTICE.md).

## Urheber der Kalibriermodelle

Die Temperatur- und Volumenstromproben basieren auf den [Kalibriermodellen von Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer/tree/main/resources/calib). Siehe [Anleitung](https://github.com/Snapmaker/OrcaSlicer/blob/main/doc/calibration/Calibration.md) und [Lizenz von Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer/blob/main/LICENSE.txt). Die CAD-Skripte wählen Temperaturbereiche und Abschnitte aus, bereiten die Druckplatte des U1 vor und variieren die Testeinstellungen. Die Bedingungen der Originalmodelle gelten weiterhin.

- [Smart compact temperature calibration tower](https://www.thingiverse.com/thing:2729076) von gaaZolee, adapted von the OrcaSlicer project.
- [Extrusion Test Structure](https://www.printables.com/model/342075-extrusion-test-structure) von Stefan of CNC Kitchen, adapted von the OrcaSlicer project.

## Aufbau der Quellen

Das Quellarchiv der Version enthält die vorbereitete Vue-Oberfläche, Python-Dienste, den Windows-Installer im Quellcode, CAD-Skripte, Paketanpassungen und Tests. Die eigenständige Ausgabe im Repository hat eine eigene Versionsreihe. Der Bespok3d-Installer wandelt sie nicht in ein Plugin um.

Baue `frontend` mit Node, npm, Lockdatei und Vite. Die Abhängigkeiten sind unabhängig vom Katalog. Der Backend-Code ist auch in signierten .b3-Archiven lesbar. Die Staging-Skripte beschreiben die Entwicklungsumgebung mit den Quellen in `publication/voice-beta8-work` und `u1-companion.tar.gz` aus `publication/releases/v0.1.1-beta.9`. Festgelegt ist Bespok3d/b3-builder in Version `6a3c75ed4c743dbb0277c2bdf3fcf2067534305f`. Der lokale Release-Build benötigt das U1-SDK, Python, eine Windows-PyInstaller-Umgebung, Offline-Kalibrierpakete und eine lokale Signaturidentität. Zum Lesen der Quellen sind keine Zugangsdaten oder privaten Schlüssel nötig. Ein anderer Signaturschlüssel ergibt eine andere Herausgeberidentität.
