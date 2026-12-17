# Print Companion

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion läuft direkt auf dem Snapmaker U1.** Verwalte Spulen, steuere Druckaufträge und behalte die Wartung am Handy oder Computer im Blick. Die inoffizielle Oberfläche basiert auf Snapmaker Fluidd und lokalen Python-Diensten. Die Grundfunktionen brauchen keinen zusätzlichen Server oder ständig eingeschalteten PC. Alexa, Telegram und GPT nutzen eigene Konten und Dienste.

## Anleitungen

- [Bespok3d installieren und entfernen](docs/bespok3d/INSTALL.de.md) · [U1-Benutzerhandbuch](print-companion/doc/README.de.md) · [Home-Erweiterung](print-companion-home/doc/README.de.md)
- [Eigenständige SSH-Installation](INSTALL.de.md) · [Windows](desktop/README.de.md) · [macOS](desktop/README-macOS.txt)
- [Gemeinsamer Alexa-Skill](alexa-skill/broker/README.de.md) · [Persönlicher Alexa-Skill](alexa-skill/README.de.md) · [Quellen und Mitwirkende](docs/bespok3d/SOURCE.de.md)

## Neu in 0.1.46-pre · Installation mit Bespok3d Staging

[Print Companion 0.1.46-pre herunterladen](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Antrag für den Staging-Katalog Nr. 104](https://github.com/Bespok3d/main-index/pull/104)

Der Antrag hat die automatische Prüfung bestanden und wartet auf die Begutachtung. Nutze das signierte .b3-Plugin, die Windows-EXE oder das CLI-ZIP mit einem gekoppelten U1 in Bespok3d 0.7.8 Staging und dem U1-Adapter. Die optionale Home-Erweiterung öffnet Companion über die Druckeradresse. Fluidd bleibt unter `/index.html#/` erreichbar.

Erstelle vor dem Wechsel eine Sicherung und entferne die eigenständige Ausgabe. Warte, bis der U1 frei und abgekühlt ist. Prüfe mit `python install.py --ip PRINTER_IP --check` im entpackten CLI-Ordner, ob mindestens 384 MiB RAM verfügbar sind. Die Installation startet Klipper und den Webserver neu.

## Funktionen

- **[Internetgeschwindigkeit des U1](print-companion/doc/README.de.md#internetgeschwindigkeit-des-u1)** · 0.1.48-pre
- Farbbibliothek, Hersteller, Materialien und Spulenverwaltung mit Leergewicht, Restmenge und Druckkosten.
- QR-Etiketten und NTAG216-NFC-Tags. NFC hängt von Smartphone und Browser ab. Zum Schreiben auf dem iPhone ist eine NFC-App nötig.
- Drucksteuerung, verzögerter Start, zeitgesteuerte Pausen und Schichtpausen für Magnete mit den Prüfungen des U1.
- K-Kalibrierung, Profilvererbung, Düsen- und Betttemperaturen, Export von Verbrauch und Fehlern, Wartungserinnerungen, Nachtmodus der Deckellüfter und Trocknung auf dem Bett.
- Alexa-Ansagen und GPT/Codex-Assistent mit getrennten Zugangsdaten und Bestätigung von Aktionen.
- Temporärer HTTPS-Fernzugriff mit lokal erzeugtem Kopplungscode, geschützter API und widerrufbaren WebSocket-Sitzungen.
- Oberfläche in 21 Sprachen.

## Internetgeschwindigkeit des U1 · 0.1.48-pre

**Auf einem Snapmaker U1 getestet.** Die Vorschau ist in der Testversion 0.1.48-pre verfügbar. Die Veröffentlichung 0.1.46-pre und der aktuelle Bespok3d-Antrag enthalten sie noch nicht.

Öffne im Leerlauf **Einstellungen → Internetgeschwindigkeit → Test starten**. Der U1 misst Download, Upload und TCP-Latenz. Die Farbskala bewertet den Download von **Schwach** bis **Sehr gut**. Die lokale G-Code-Übertragung wird separat geprüft.

<a href="docs/assets/u1-internet-speed-en.png"><img src="docs/assets/u1-internet-speed-en.png" width="460" alt="Internetmessung am U1 mit englischer Beispielanzeige"></a>

[Die Skala verstehen](print-companion/doc/README.de.md#internetgeschwindigkeit-des-u1)

## Sprachsteuerung mit Alexa

Frage auf Deutsch (DE) oder Englisch (US) nach Status und Befehlen. Pausiere einen Druck oder setze ihn fort. Starte die Bettnivellierung, die dynamische Flusskalibrierung für einen oder alle Köpfe oder die X/Y-Vibrationskompensation. Bestätige Kalibrierungen per Sprache. Der [persönliche Skill](alexa-skill/README.de.md) verwendet sechs Ziffern, der [gemeinsame U1 Companion-Skill](alexa-skill/broker/README.de.md) acht. Die Veröffentlichung im Store hängt von Amazons Freigabe ab.

## Print Companion in Aktion

[![Print Companion · YouTube](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

[▶ Vollständige Vorführung · 18:37](https://www.youtube.com/watch?v=a3_lz2_JgmM)

## Einblick in Print Companion

Die Übersicht zeigt Drucksteuerung, aktuelle Geschwindigkeit, Statistiken und vier Druckköpfe. In den Einstellungen stehen sieben Akzentfarben zur Wahl. Die Bilder zeigen Beispieldaten.

<a href="docs/assets/beta-7/01-dashboard.png"><img src="docs/assets/beta-7/01-dashboard.png" alt="Übersicht"></a>

Klicke zum Vergrößern auf ein Bild.

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/02-travel-speed.png"><img src="docs/assets/beta-7/02-travel-speed.png" alt="Verfahrgeschwindigkeit" width="390"></a><br><strong>Verfahrgeschwindigkeit</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/03-filament-stock.png"><img src="docs/assets/beta-7/03-filament-stock.png" alt="Filamentbestand" width="390"></a><br><strong>Filamentbestand</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/04-settings.png"><img src="docs/assets/beta-7/04-settings.png" alt="Einstellungen und Farben" width="390"></a><br><strong>Einstellungen und Farben</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/05-maintenance.png"><img src="docs/assets/beta-7/05-maintenance.png" alt="U1-Wartung" width="390"></a><br><strong>U1-Wartung</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/06-spool-for-head.png"><img src="docs/assets/beta-7/06-spool-for-head.png" alt="Spule zuweisen" width="390"></a><br><strong>Spule zuweisen</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/07-print-errors.png"><img src="docs/assets/beta-7/07-print-errors.png" alt="Druckfehler" width="390"></a><br><strong>Druckfehler</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/08-filament-drying.png"><img src="docs/assets/beta-7/08-filament-drying.png" alt="Filamenttrocknung" width="390"></a><br><strong>Filamenttrocknung</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/09-my-spools.png"><img src="docs/assets/beta-7/09-my-spools.png" alt="Meine Spulen" width="390"></a><br><strong>Meine Spulen</strong></td>
  </tr>
</table>

<details>
<summary>Telegram-Bot</summary>

<img src="docs/assets/showcase-telegram.png" alt="Drucksteuerung, Fotos, Licht und GPT in Telegram" width="600">

</details>

## Neu in beta.7

- Überarbeitete Übersicht, Navigation und Dialoge mit sieben Akzentfarben und 21 Oberflächensprachen.
- Live-Anzeige in mm/s. **Geschwindigkeit / Verfahrbewegungen** lässt sich in Schritten von 10 Prozentpunkten einstellen. Die Extrusionsgeschwindigkeit an markierten Brücken und Überhängen bleibt erhalten. Die getrennte Regelung erfordert kompatible U1-Originalfirmware und unterstützten G-Code aus Snapmaker Orca oder OrcaSlicer.
- Weise unter „Meine Spulen“ eine Spule direkt zu. Sortiere Bestände per Spaltenkopf. Einzelne Wartungs- und Bettnivellierungseinträge lassen sich löschen.
- Öffne die Kamera im Fenster, schalte Licht, mache Fotos, lade ausgewählte Bilder herunter und aktiviere auf Wunsch ein Abschlussfoto vor dem Absenken des Betts.
- Richte Telegram in den Einstellungen ein. Der Bot kann Abschlussfotos senden, den Drucker steuern und den konfigurierten GPT nutzen. Das integrierte GPT unterstützt weitere Aktionen wie Bettnivellierung und Kamerasteuerung.
- Verbesserte Sicherheit.

## Installation

[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe) · [macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip) · [SSH-Anleitung](INSTALL.de.md)

**Nur für die eigenständige Ausgabe.** Aktiviere Root Access / SSH. Lass den Drucker im Leerlauf und die Heizung aus. Nutze unter Windows die portable EXE. Entpacke auf macOS das ZIP und öffne `U1-Companion.command` im Terminal. Beide unterstützen Installation, Aktualisierung und Entfernung. Windows wurde am U1 getestet, die Ausführung auf dem Mac ist noch ungeprüft. Ersetze bei der Terminalinstallation unter Windows, macOS oder Linux `PRINTER_IP` durch die Druckeradresse.

```sh
ssh root@PRINTER_IP
```

Prüfe den Fingerabdruck, gib das SSH-Passwort ein und führe den folgenden Befehl **in der SSH-Sitzung** aus.

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Prüfe vor der Bestätigung den Ablauf. Das Programm prüft die Hashwerte, erstellt eine Sicherung, startet Klipper im Leerlauf neu und zeigt die Browseradresse an. Persönliche Bibliotheken sind anfangs leer. Nur der öffentliche Snapmaker-Katalog ist enthalten.

## Geplante Funktionen

Die Fortsetzung nach einem Abbruch oder einer langen Unterbrechung sowie der Start ab einer bestimmten Schicht sind in Entwicklung. Die Wiederaufnahme am Gerät ist experimentell.

## Aufbau des Repositorys

- `frontend/` — Vue 2, Vuetify, TypeScript und Tests.
- `backend/` — Python-Dienste mit dem Assistenten unter `backend/u1_ai/`.
- `remote-access/` — Gateway-Vorlage und statische Ressourcen. Der Steuerungsschlüssel wird bei der Installation lokal erzeugt.
- `alexa/` — optionale Alexa-Bridge mit npm-Lockdatei.
- `services/` — Startbeispiele für getestete U1-Pfade mit Ressourcenisolierung.
- `installer/` und `install.sh` — SSH-Installation, Release-Build und simulierte Tests.
- `tools/legacy/` — ältere unvollständige Installationsprogramme als Referenz.

Druckerdatenbank, private Spulen, Schlüssel, Amazon-Cookies, Kopplungscodes, Sicherungen, Protokolle, Druckmodelle und Laufzeitprogramme sind nicht im Quellcode enthalten.

## Oberfläche entwickeln

Voraussetzung sind Node.js 22 oder 24 und npm. Führe die folgenden Befehle in `frontend/` aus.

```sh
npm ci
npm run type-check
npm run test:unit -- --run tests/unit/u1Clipboard.spec.ts tests/unit/u1LocaleMessages.spec.ts tests/unit/u1ProgramSettings.spec.js
npm run build
```

`public/config.json` ist ein neutrales Beispiel. Trage für den Entwicklungsserver deinen lokalen Drucker ein. Sende aus einer Entwicklungsversion keine unbeaufsichtigten Druckerbefehle.

## Backend prüfen

Python 3.11 ist auf dem U1 getestet. Diese Beispiele in `backend/` verwenden simulierte Tests.

```sh
python test-u1-ai.py
python test-u1-data-store.py
```

Linux und das Gerät werden separat geprüft. Erfolgreiche Tests garantieren weder sichere Bewegungen noch eine sichere Wiederaufnahme. Prüfe vor dem Fortsetzen Haftung und Koordinaten.

## Installationsumfang

Enthalten sind Oberfläche, Verbrauchserfassung, Wartung, Profile, Kalibrierung, Schichtpausen, Trocknung, Lüftersteuerung und Abhängigkeiten für Alexa, Codex und Fernzugriff. Verbindungen richtest du selbst ein. Die eigenständige Ausgabe nutzt `/home/lava/u1-addons/filament-ui` und für private Daten `/userdata/u1-addons/`. Laufzeitprogramme mit festen Prüfsummen und Lizenzen liegen in den Releases. Öffne Port 7125 nicht zum Internet.

## Mitwirken

Reiche einen Pull Request aus deinem Fork ein. Der Besitzer verwaltet Schreibzugriff und Zusammenführungen. Siehe CONTRIBUTING.md und SECURITY.md. Änderungen und Weitergabe von Kopien regelt die GPL-3.0.

## Lizenz

GPL-3.0. Siehe LICENSE und NOTICE.md. Namen und Urheberrechte von Snapmaker und Fluidd bleiben erhalten.

---

## Entwicklung unterstützen

Gefällt dir Print Companion? Mit einem Kaffee unterstützt du neue Funktionen, Fehlerbehebungen und eine bessere Bedienung. Vielen Dank!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
