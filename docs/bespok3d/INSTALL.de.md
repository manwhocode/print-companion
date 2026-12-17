# Print Companion auf dem U1 · Installation mit Bespok3d

[English](INSTALL.md) · [Русский](INSTALL.ru.md) · **Deutsch**

[0.1.46-pre herunterladen](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Home-Erweiterung](../../print-companion-home/doc/README.de.md) · [Benutzerhandbuch](../../print-companion/doc/README.de.md)

Das signierte **.b3**-Paket, die Windows-**EXE** und das **CLI-ZIP** installieren dasselbe Plugin. Wähle einen Weg. Verwende Dateien derselben Version und prüfe `VERSION` und `SHA256SUMS`. Die [eigenständige SSH-Installation](../../INSTALL.de.md) ist eine separate Ausgabe.

## Vorbereitung

1. Vergleiche deine Versionen mit der getesteten Konfiguration. Sie umfasst die originale U1-Firmware **2.1.2**, Bespok3d Desktop **0.7.8 Staging**, Daemon **0.16.0**, U1-Adapter **1.2.0** und jinni **0.3.0**. Kopple diesen PC in Bespok3d mit dem U1. Gib das lokale Kopplungsprofil nicht weiter.
2. Exportiere eine vollständige Companion-Sicherung. Entferne geplante Druckstarts, beende laufende Aufträge, schalte die Heizungen aus und lass den Drucker abkühlen. Entferne beim Wechsel zuerst die eigenständige Ausgabe und prüfe den normalen Druckerbetrieb. Betreibe nie beide Ausgaben gleichzeitig.
3. Entpacke das CLI-ZIP. Öffne auf dem gekoppelten PC ein Terminal im entpackten Ordner. Du brauchst Python ab Version 3.10. Ersetze `PRINTER_IP` durch die lokale IP-Adresse des U1. Führe die folgende Prüfung auch vor einem manuellen .b3-Import aus. Bespok3d Desktop lädt das Paket hoch, bevor das Plugin den Speicher prüfen kann.

```sh
python install.py --ip PRINTER_IP --check
```

Auf dem U1 müssen **mindestens 384 MiB RAM verfügbar** sein. Falls weniger frei ist, starte den untätigen Drucker neu und prüfe erneut. Mit `python install.py --self-test` prüfst du beide Pakete offline.

## Einen Installationsweg wählen

Die Installation ergänzt Klipper-Module und startet Klipper und den Webserver neu. Der Webserver liest die statischen Dateien als root. Der Arbeitsprozess benötigt das unprivilegierte Klipper-Konto.

- **Bespok3d Staging** — wähle die lokale Installation, öffne das .b3-Paket für `print-companion` und prüfe die Berechtigungen. Prüfe bei einem Signaturfehler den Herausgeberschlüssel. Lass die Signaturprüfung aktiviert.
- **Windows** — starte die EXE aus dieser Vorabversion, gib die IP-Adresse des U1 ein und bestätige. Standardmäßig wird das Profil Bespok3d Staging verwendet. Für das reguläre Profil starte die EXE mit `--edition Bespok3d`.
- **Kommandozeile** — führe den folgenden Befehl im entpackten Ordner aus.

```sh
python install.py --ip PRINTER_IP
```

**Optionale Home-Erweiterung.** Ergänze bei der ersten Installation `--with-home` oder installiere `print-companion-home` separat in Bespok3d. CLI und EXE aktualisieren eine vorhandene Home-Erweiterung automatisch. Die Druckeradresse öffnet Companion. Das originale Fluidd bleibt unter `/index.html#/` erreichbar.

## Prüfen und wiederherstellen

Öffne `http://PRINTER_IP/print-companion/#/u1-filaments`. Wechsle vor der Eingabe von Zugangsdaten zu vertrauenswürdigem HTTPS. Prüfe den vollständigen Export unter **Einstellungen → Daten und Sicherungen**. Wähle für die erste Übertragung in eine leere Datenbank auf demselben U1 die Wiederherstellung aus einer Datei, um die Zuordnungen zu übernehmen. Beim Zusammenführen bleiben bestehende Zuordnungen einschließlich leerer Plätze erhalten. Prüfe alle vier Köpfe, Materialien, Restmengen und Verbindungen. Das Plugin nutzt eigene Moonraker-Daten und Befehlswarteschlangen. Ausstehende Druckbefehle werden nicht übernommen.

## Fehlerbehebung und Rückkehr zur vorherigen Version

Bewahre bei Fehlern Sicherung und Installationsprotokoll auf. Prüfe den U1 in Bespok3d vor einem erneuten Versuch. Exportiere vor der Rückkehr neue Daten, trenne Alexa, deaktiviere Telegram und lösche Zeitpläne. Entferne das Plugin bei abgekühltem Drucker im Leerlauf über Bespok3d und behalte die Daten. Prüfe Klipper und die Weboberfläche im Originalzustand, bevor du die eigenständige Ausgabe neu installierst. Spiele bei Bedarf die Sicherung ein. Änderungen an den Zuführungen in `printer.cfg` bleiben nach dem Entfernen erhalten.
