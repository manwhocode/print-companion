# Print Companion

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion läuft direkt auf dem Snapmaker U1.** Verwalte Spulen, steuere Druckaufträge und behalte die Wartung am Handy oder Computer im Blick. Die inoffizielle Oberfläche basiert auf Snapmaker Fluidd und lokalen Python-Diensten. Die Grundfunktionen brauchen keinen zusätzlichen Server oder ständig eingeschalteten PC. Alexa, Telegram und GPT nutzen eigene Konten und Dienste.

Diese experimentelle Staging-Version teilt den Code mit der CLI. Die vorgeschlagenen [U1-Erweiterungen](https://github.com/Bespok3d/u1-base/pull/11) sind separat. Die Kamera verwendet ein aktuelles Bild ohne zusätzliche Bewegung.

| Zweig | Installation | Zweck |
| --- | --- | --- |
| main | Kommandozeile | Private Nutzung und Wettbewerb. Der Adapter für den selektiven Max Boost bleibt erhalten. |
| bespok3d | Print Companion Suite | 19 Module für Bespok3d. Home ist optional. Bis zur Erweiterung von u1-base werden Geschwindigkeit und Fluss mit Standardbefehlen eingestellt. |

Druckprofile beim Start, Schichtpausen und das Heizen zum Trocknen brauchen in Bespok3d ebenfalls neue Basisdienste. Einzug und leise Bewegungen sind schreibgeschützt. Weitere Einzelheiten im [Integrationsentwurf](docs/u1-base-proposal.md).

<a id="installation"></a>

## Installation

[Installation](INSTALL.de.md) · [Bedienungsanleitung](docs/guide/README.de.md) · [Alexa](alexa-skill/README.de.md) · [Build](docs/BUILD.md)

## Funktionen

Unter **Bibliothek → Snapmaker-Katalog** die Shop-Region auswählen und **Bibliothek aktualisieren** antippen. Bei einer Anfragebeschränkung oder einem Verbindungsfehler kann Companion die [tägliche Kopie von GitHub](https://github.com/manwhocode/print-companion/tree/catalog-data) verwenden. Bei einem Fehler bleiben die bisherigen Daten und ihr Datum erhalten. Die eigenen Spulen bleiben auf dem U1. EU-Shoplinks enthalten einen Partnercode.

- **[Internetgeschwindigkeit des U1](docs/guide/README.de.md#internetgeschwindigkeit-des-u1)**
- Farbbibliothek, Hersteller, Materialien und Spulenverwaltung mit Leergewicht, Restmenge und Druckkosten.
- QR-Etiketten und NTAG216-NFC-Tags. NFC hängt von Smartphone und Browser ab. Zum Schreiben auf dem iPhone ist eine NFC-App nötig.
- Drucksteuerung, verzögerter Start, zeitgesteuerte Pausen und Schichtpausen für Magnete mit den Prüfungen des U1.
- K-Kalibrierung, Profilvererbung, Düsen- und Betttemperaturen, Export von Verbrauch und Fehlern, Wartungserinnerungen, Nachtmodus der Deckellüfter und Trocknung auf dem Bett.
- Alexa-Ansagen und GPT/Codex-Assistent mit getrennten Zugangsdaten und Bestätigung von Aktionen.
- Oberfläche in 21 Sprachen.

## Module verwalten

Öffne **Einstellungen → Module verwalten** über eine vertrauenswürdige HTTPS-Verbindung. Wähle eine Voreinstellung oder passe die Schalter einzeln an und speichere die Auswahl. **Lite** schaltet alle fünf Integrationen aus. **Standard** ergänzt Kamera, Telegram und automatische Benachrichtigungen. **Pro** aktiviert zusätzlich Alexa. **Full** ergänzt GPT. Nur installierte Dienste lassen sich aktivieren. Kontoverknüpfungen und Spulendaten bleiben gespeichert.

Voreinstellungen ändern nur die Integrationen. Wähle Zeitplanung, Wiederherstellung, Druckerkalibrierungen, Kalibriermodelle, Wartung, Trocknung, Nachtmodus, Magnetpausen, Zuführung und Geschwindigkeitstest einzeln aus. Speichere die Änderungen. Ist ein Modul beschäftigt, beende dessen Aufgabe und speichere erneut. Bis dahin bleibt die gesamte Auswahl unverändert. Beim Abschalten bleiben Daten und installierte Dateien erhalten.

Ohne Kamera kann Telegram den Drucker weiterhin steuern und Fehlermeldungen als Text senden. Bei ausgeschaltetem Telegram bleiben Galerie und Alexa verfügbar. Der Schalter für Benachrichtigungen pausiert automatische Telegram-Nachrichten und Alexa-Ansagen. Befehle bleiben verfügbar. Der Druckabschluss wartet nie auf ein Foto.

Die Modulübersicht zeigt getrennt an, ob der Drucker gespeicherte K-Werte, Temperaturprofile und Max Boost unterstützt. Für den jeweiligen Druckauftrag müssen auch G-Code und Spule passen. Ohne Bewegungsfilter lassen sich Geschwindigkeit und Fluss in der Bespok3d-Ausgabe manuell einstellen. Für die gezielte Beschleunigung braucht u1-base zusätzliche Funktionen.

Companion lädt weitere Fluidd-Ansichten und den QR-Decoder bei Bedarf. Beim Start deaktivierte Integrationen kannst du hier später ohne Neustart des Druckers einschalten.

## Internetgeschwindigkeit des U1


Öffne im Leerlauf **Einstellungen → Internetgeschwindigkeit → Test starten**. Der U1 misst Download, Upload und TCP-Latenz. Die Farbskala bewertet den Download von **Schwach** bis **Sehr gut**. Die lokale G-Code-Übertragung wird separat geprüft.

<a href="docs/assets/u1-internet-speed-en.png"><img src="docs/assets/u1-internet-speed-en.png" width="460" alt="Internetmessung am U1 mit englischer Beispielanzeige"></a>

[Die Skala verstehen](docs/guide/README.de.md#internetgeschwindigkeit-des-u1)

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

## Lizenz

GPL-3.0. Siehe LICENSE und NOTICE.md. Namen und Urheberrechte von Snapmaker und Fluidd bleiben erhalten.

---

## Entwicklung unterstützen

Gefällt dir Print Companion? Mit einem Kaffee unterstützt du neue Funktionen, Fehlerbehebungen und eine bessere Bedienung. Vielen Dank!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
