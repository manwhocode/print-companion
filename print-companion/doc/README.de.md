# Print Companion · U1-Benutzerhandbuch (Bespok3d)

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

[Installation und Rückkehr zur vorherigen Version](../../docs/bespok3d/INSTALL.de.md) · [Home-Erweiterung](../../print-companion-home/doc/README.de.md) · [Projekt](../../README.de.md)

## Erste Schritte

Öffne `/print-companion/#/u1-filaments` unter der Druckeradresse. Prüfe vor dem Druck für alle vier Köpfe Spule, Material und Restgewicht. Das Menü enthält Bestand, Druckstatus, Wartung, Profile, Trocknung, Pausen, Kameragalerie, Telegram und den gemeinsamen Alexa-Skill. Verwende ein vertrauenswürdiges lokales Netzwerk mit eingeschränktem Moonraker-Zugang. Jeder von Moonraker zugelassene Client kann eine Sitzung anfordern.

## Internetgeschwindigkeit des U1

**Vorschau in der Testversion 0.1.48-pre.** Die Veröffentlichung 0.1.46-pre und der aktuelle Bespok3d-Antrag enthalten diese Funktion noch nicht.

Öffne im Leerlauf **Einstellungen → Internetgeschwindigkeit → Test starten**. Der U1 misst Download, Upload und TCP-Latenz über seine eigene Internetverbindung. Die Farbskala bewertet den Download von **Schwach** bis **Sehr gut**.

Der U1 tauscht pro Messung bis zu 72 MB Testdaten über HTTPS mit `speed.cloudflare.com` aus. Druckdateien bleiben auf dem Drucker. Du kannst den Test jederzeit stoppen. Bei Druckbeginn endet er automatisch.

| Download | Bewertung |
| --- | --- |
| Unter 5 Mbit/s | Schwach |
| 5 bis unter 20 Mbit/s | Mittel |
| 20 bis unter 100 Mbit/s | Gut |
| Ab 100 Mbit/s | Sehr gut |

Die Skala dient als Richtwert für Downloads aus dem Internet. Wenn die lokale G-Code-Übertragung vom Computer trotz sehr guter Werte langsam ist, prüfe das lokale Netzwerk und den Slicer separat.

## Filamentzuführungen

Unter „Filamentzuführungen“ siehst du aktive und gespeicherte Zuordnungen sowie die Vorladelänge links und rechts. Nach deiner Bestätigung sichert Companion die Datei unter `filament-ui-data/feeder-settings`, ändert `printer.cfg` und fordert einen Klipper-Neustart an. Bei fehlenden Rechten oder wenn der Dateieigentümer nicht erhalten werden kann, ist nur Lesen möglich. Werkseinstellungen werden erst beim Anwenden geschrieben. Änderungen bleiben nach der Deinstallation erhalten.

## Telegram und Alexa

Beide Verbindungen sind anfangs inaktiv. Richte sie unter Einstellungen über vertrauenswürdiges HTTPS ein. Steht nur HTTP zur Verfügung, verwende in einer privaten SSH-Sitzung auf dem U1 den passenden Befehl.

```sh
python3 -I -B /userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py
python3 -I -B /userdata/bespok3d/usr/local/plugins/print-companion/files/pair.py alexa
```

- **Telegram** (erster Befehl) — wähle `pair`, öffne den privaten Link und drücke **Start**. Aktiviere Fehlerfotos, Abschlussfotos und Chatsteuerung separat.
- **[U1 Companion-Skill](../../alexa-skill/broker/README.de.md)** (zweiter Befehl) — wähle `pair`, sprich die acht Ziffern und gib die vierstellige Antwort von Alexa ein. Du brauchst Zugriff auf den passenden Amazon-Skill und den Vermittlungsdienst. Prüfe nach einem Import beide Verbindungen.
- **Ansagen** — melde dich unter **Einstellungen → Alexa** über vertrauenswürdiges HTTPS bei Amazon an. Wähle Geräte aus, teste den Ton auf jedem Gerät und passe die Texte pro Sprache an, bevor du automatische Ansagen aktivierst. Der U1 verwaltet die Ansagen unabhängig von der Skill-Kopplung. Eine zusätzliche PC-Anwendung ist nicht nötig.

## GPT

GPT beantwortet standardmäßig eine Frage im Lesemodus. Nutze vertrauenswürdiges HTTPS oder starte `pair.py` mit dem Argument `gpt` in einer privaten SSH-Sitzung. Gib deinen OpenAI-Schlüssel und das Modell an. Der U1 sendet die Frage und nur die ausgewählten Messwerte an die [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create/). Kosten sind möglich. Das Plugin speichert Schlüssel und Gespräch nicht dauerhaft. Das Modell hat keinen direkten Druckerzugriff. Aktiviere Vorschläge nur bei Sichtkontakt zum U1. Prüfe Aktion und Ziel. Jede Bestätigung gilt für eine Aktion und höchstens 20 Sekunden. Kalibrierungen können Heizung und Bewegung auslösen. Die Flusskalibrierung speichert K. Die U1-Prüfungen bleiben wirksam. Prüfe die Modellanforderungen für [strukturierte Ausgaben](https://developers.openai.com/api/docs/guides/structured-outputs).

## Kamera und private Daten

Der Kameradienst läuft auf `127.0.0.1:18786`. nginx stellt ihn unter `/print-companion/camera/` bereit. Halte Port 18786 frei. Es werden weder ein externer Kameraport noch ein neues TLS-Zertifikat eingerichtet. Fotos und Kontoverknüpfungen liegen außerhalb des Webverzeichnisses und sind vom Spulenexport getrennt. Behandle diese Daten vertraulich.
