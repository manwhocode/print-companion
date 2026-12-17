# U1 Companion · Gemeinsamer Alexa-Skill

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

Der gemeinsame Skill nutzt einen Cloudflare Worker. Sobald du die Kopplung bestätigst, baut der Drucker eine ausgehende WebSocket-Verbindung auf. Zum Verbinden reichen die folgenden Schritte. Der [persönliche Skill](../README.de.md) hat eine eigene Einrichtung mit sechsstelliger Nummer.

## Drucker koppeln

1. Installiere eine kompatible Version von Print Companion auf dem U1 (eigenständige beta.9 oder Bespok3d-Ausgabe). Aktiviere **U1 Companion** in der Alexa-App, sofern der Skill für dein Amazon-Konto verfügbar ist. Stelle den Echo auf Englisch (USA) oder Deutsch (Deutschland). Die Veröffentlichung im Store hängt von Amazons Freigabe ab.
2. Öffne in Companion **Einstellungen → Alexa → Öffentlicher Skill U1 Companion**. Erzeuge einen **achtstelligen** Code. Er gilt fünf Minuten.
3. Öffne den Skill. Warte auf die Antwort und sprich dann den zweiten Satz vollständig mit allen acht Ziffern. Mache vor der Nummer keine Pause.

| Echo | Skill öffnen | Nach der Antwort |
|---|---|---|
| English (US) | Alexa, open Printer Helper | My pairing code is [8 digits] |
| Deutsch (DE) | Alexa, öffne Druck Helfer | Mein Verbindungscode ist [8 Ziffern] |

4. Alexa liest **vier Ziffern** vor. Vergleiche sie mit der Anzeige in Companion und bestätige nur bei Übereinstimmung. Gib bei einer SSH-Abfrage diese vier Ziffern ein. Frage mit demselben Konto nach „Druckerstatus“ oder „status“. Erzeuge bei Ablauf einen neuen Code.
5. Trenne zum Wechseln zuerst die Verbindung in Companion. Pro Alexa-Konto ist ein Drucker möglich. Jede Person in der Nähe eines zugehörigen Geräts kann Anfragen stellen. Die Prüfungen und Bestätigungen für Bewegungen und Druck bleiben aktiv.

## Nur für Dienstbetreiber

Die folgenden Schritte richten den gemeinsamen Dienst ein. Druckerbesitzer können sie überspringen.

1. Erstelle im Cloudflare-Konto des Projektinhabers ein Workers-Free-Projekt und eine D1-Datenbank namens `u1-companion-alexa`. Wähle den Speicherort, trage die ID in `wrangler.toml` ein, wende `schema.sql` mit Wrangler D1 an und stelle den Worker mit den angegebenen Bindungen bereit.
2. Erzeuge ein zufälliges Token aus 32 Byte in Hexadezimaldarstellung. Speichere es als Worker-Secret `SKILL_TOKEN` und in Alexa als `U1_ALEXA_BROKER_TOKEN`. Erstelle im privaten Alexa-Projekt `public_config.json` mit `skillId` und `broker` für die Skill-ID und die HTTPS-Adresse auf `workers.dev`. Falls Alexa-hosted kein Umgebungssecret erlaubt, nutze `brokerToken` in dieser privaten Datei. Lass `url` und `key` weg. Entferne die Datei für die Rückkehr zum persönlichen Skill und stelle ihn erneut bereit. Halte die Datei aus Repository und Veröffentlichungen heraus.
3. Abonniere im Manifest `SKILL_DISABLED` mit dem aktuellen Alexa-Endpunkt. Der Dienst entfernt dann die Kontozuordnung. Ein Token-Wechsel macht Zuordnungen und ausstehende Codes ungültig. Behalte das Token bei Updates bei. [Alexa-Manifest](https://developer.amazon.com/en-US/docs/alexa/smapi/skill-manifest.html#events)
4. Setze vor dem Build `PUBLIC_BROKER` in `backend/u1_public_voice.py` auf die Dienstadresse. Veröffentliche die Version und den passenden Datenschutzhinweis. Verwende deren dauerhafte Links im Store und in der Anleitung.
5. Prüfe in Alexa Development Status, Restzeit, zwei unabhängige Kopplungen und das Trennen. Verwende einen eigenen Testdrucker oder eine ausdrücklich als Simulation bezeichnete Testinstanz. Übermittle keine persönlichen Konten, dauerhaften Token oder Zugangsdaten privater Drucker. Prüfer müssen die Kopplung und die angegebenen Funktionen testen können. Reiche den Skill erst ein, wenn Testumgebung und Installation öffentlich zugänglich sind.
