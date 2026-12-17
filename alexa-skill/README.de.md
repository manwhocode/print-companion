# Persönlicher Alexa-Skill · Print Companion

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

Für **U1 Companion** mit achtstelligem Code öffne die [Anleitung zum gemeinsamen Skill](broker/README.de.md). Hier geht es um deinen persönlichen Alexa-hosted Skill mit **sechsstelligem** Code. Die Sprachsteuerung ist standardmäßig aus. Sie läuft in deinem Amazon-Konto unabhängig von Ansagen. GPT-Schlüssel und Home Assistant sind nicht erforderlich. Amazon legt die Hosting-Kontingente fest.

## Persönlichen Skill verbinden

1. Aktualisiere Companion auf alpha.15 oder höher. Aktiviere den Fernzugriff und prüfe die öffentliche HTTPS-Adresse des Druckers. Gib den Moonraker-Port am Router nicht frei.
2. Melde dich auf https://developer.amazon.com/alexa/console/ask mit dem Amazon-Konto des Echo an. Schließe bei Bedarf die Entwicklerregistrierung ab und prüfe die Bedingungen selbst.
3. Erstelle einen Custom Skill mit Alexa-hosted (Python) in Deutsch (DE) oder Englisch (US). Für einen Entwicklungstest ist keine Veröffentlichung nötig.
4. Übertrage die Skill-ID in Companion unter Einstellungen → Alexa → Sprachsteuerung. Der Endpunkt besteht aus der externen Adresse mit dem Zusatz `/u1-alexa/skill`.
5. Richte die Verbindung ein und lade die Skill-Einstellungen herunter. Die **private Datei config.json enthält den HMAC-Schlüssel**. Halte sie aus GitHub, Nachrichten und Bibliotheksexporten heraus. Erneutes Einrichten ersetzt den Schlüssel, deaktiviert Befehle und trennt die bisherige Kontoverknüpfung.
6. Übernimm im Amazon-Tab Code die Dateien `lambda/lambda_function.py` und `lambda/voice_messages.json` sowie die private `config.json` im selben Ordner. Wähle `lambda_function.lambda_handler` als Handler. Weitere Bibliotheken sind nicht nötig. Speichere und wähle Deploy. Die leere öffentliche config.json ist eine Vorlage.
7. Importiere unter Build → Interaction Model → JSON Editor die passende JSON-Datei aus `models/`. Speichere und wähle Build Model. Aktiviere unter Test den Modus Development. Echo muss dasselbe Konto und die Sprache des Modells nutzen.
8. Aktiviere die Sprachsteuerung und erzeuge einen sechsstelligen Code. Er gilt fünf Minuten. Sage „Alexa, öffne Druck Helfer“, warte und sage „Mein Verbindungscode ist [sechs Ziffern]“. Auf Englisch sage „Alexa, open Printer Helper“, warte und sage „My pairing code is [six digits]“.
9. Warte auf die Bestätigung und prüfe Status und Restzeit. Teste Bewegung und Druck nur direkt am Drucker mit einem eigenen Testmodell.

Ändert sich die Tunneladresse, passe nur `url` in der privaten `config.json` an und wähle erneut Deploy. Deaktiviere Sprachsteuerung und Fernzugriff vor der Aktualisierung oder Entfernung von Companion.

## Befehle

Sage nach dem Öffnen „Befehle“ oder „commands“. Telegram zeigt englische Beispiele über `/commands`. Das Paket enthält neun Sprachen und 16 regionale Modelle. Russisch ist in diesem Paket keine Erkennungssprache.

| Aktion | English (US) | Deutsch (DE) |
|---|---|---|
| Status und Fortschritt | status | Druckerstatus |
| Geschätzte Restzeit | time left | wie lange dauert der Druck noch |
| Pause | pause print | pausiere den Druck |
| Fortsetzen | resume print | setze den Druck fort |
| Druck abbrechen | cancel print | brich den Druck ab |
| Letzten Druck wiederholen | reprint last | wiederhole den letzten Druck |
| Pause mit Bettabsenkung | lower bed | pausiere und senke das Bett ab |
| Zehn Minuten pausieren | pause ten minutes | pausiere für zehn Minuten |
| Automatische Fortsetzung abbrechen | cancel timer | automatisches Fortsetzen abbrechen |
| Favorit drucken | print favorite [name] | drucke den Favoriten [Name] |
| Nachtmodus einschalten | night on | Nachtmodus einschalten |
| Lüfterautomatik wiederherstellen | night off | Nachtmodus ausschalten |
| Fehler | errors | warum hat der Drucker angehalten |
| Wartung | maintenance | wann ist die Wartung fällig |
| Druckbett nivellieren | calibrate bed | Druckbett kalibrieren |
| Fluss an Kopf 2 | calibrate head two | Fluss für Druckkopf zwei kalibrieren |
| Fluss an allen Köpfen | calibrate all heads | Fluss für alle Druckköpfe kalibrieren |
| Vibrationskompensation X/Y | calibrate vibration | Vibrationskompensation kalibrieren |
| Befehle auflisten | commands | Befehle |

## Bestätigungen und Grenzen

Antworte bei einer Kalibrierung innerhalb von **25 Sekunden** mit „ja“ oder „yes“. „nein“ oder „no“ bricht ab. Die Flusskalibrierung stellt Pressure Advance (K) ein. Die Vibrationskompensation misst beide Achsen.

Start, Wiederholung, Fortsetzen, Abbruch, Bettabsenkung und automatisches Fortsetzen per Timer erfordern eine Bestätigung in der aktuellen Sitzung. Reguläre Bestätigungen verfallen nach einer Minute. Bei Wiederholung und Favoriten gelten T1–T4 → Köpfe 1–4 und Bettnivellierung. Alexa nennt die Datei. Prüfe das freie Bett und die Spulen. Für andere Zuordnungen nutze die Oberfläche. Companion prüft Auftrag, Datei, Spulen, Bewegungszustand und Fehler erneut.

„Alexa, Stopp“ beendet das Gespräch. Zum Abbruch eines Drucks sage ausdrücklich „Druck abbrechen“. Eine Pause unterbricht den Druck. Sprachsteuerung ersetzt keinen Not-Aus. Der Nachtmodus betrifft nur die Deckellüfter. Der Temperaturschutz bleibt aktiv. Ausschalten stellt die normale Lüfterautomatik wieder her.

HMAC, Skill-ID, Konto, Zeitstempel und doppelte Anfragen werden geprüft. Nach Zeitüberschreitung wird kein Befehl automatisch wiederholt. Prüfe den Drucker vor einer neuen Anfrage. „Anfrage gesendet“ bestätigt noch keine Bewegung. Die Kopplung gilt für ein Konto. Auch andere Personen in der Nähe seiner Geräte können Befehle geben.

Steuerbefehle in der Warteschlange verfallen nach sechs Sekunden. Bei der unterstützten Originalwarnung vor verheddertem Filament darfst du nach der Behebung das Fortsetzen manuell bestätigen. Andere aktive Fehler bleiben gesperrt. Der Timer umgeht die Warnung nicht.

Prüfe Spracherkennung am Echo, Bereitstellung bei Amazon und die echte Druckerreaktion separat.

## Sprachen

| Sprache | Sprachvarianten | Aufrufname |
|---|---|---|
| en | en-AU, en-CA, en-GB, en-IN, en-US | printer helper |
| de | de-DE | druck helfer |
| fr | fr-CA, fr-FR | assistant imprimante |
| es | es-ES, es-MX, es-US | ayudante impresora |
| it | it-IT | assistente stampante |
| pt | pt-BR | assistente impressora |
| nl | nl-NL | printer assistent |
| ja | ja-JP | プリントヘルパー |
| ar | ar-SA | مساعد الطابعة |

Über Language Settings → Sync Locales kannst du regionale Varianten synchronisieren. Niederländisch verwendet die Nummer des Favoriten, etwa „druk favoriet nummer één af“, da dort keine freie SearchQuery für Namen verfügbar ist. In anderen Sprachen kannst du den Modellnamen sagen. Vor der Bestätigung liest Alexa den Dateinamen vor.

Du kannst öffentliche Übersetzungen, Modelle und leere Konfigurationsvorlagen weitergeben. Jeder Nutzer richtet einen eigenen Skill mit privater Kopplung ein. Teile niemals erzeugte Schlüssel, Amazon-Konten oder die Druckeradresse als Voreinstellungen. Eine Übersetzung der Oberfläche erweitert die Spracherkennung von Alexa nicht.
