# Print Companion auf dem Snapmaker U1 installieren

[English](INSTALL.md) · [Русский](INSTALL.ru.md) · **Deutsch**

**Du nutzt Bespok3d?** Öffne die [Anleitung für Bespok3d 0.7.8 Staging](docs/bespok3d/INSTALL.de.md) und die [Version 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre). Dort findest du das Plugin, Windows und CLI für gekoppelte PCs, die Prüfung auf 384 MiB freien RAM, [Home](print-companion-home/doc/README.de.md) und die Wiederherstellung. Exportiere vor dem Wechsel deine Daten und entferne die eigenständige Ausgabe. Betreibe nie beide Ausgaben gleichzeitig.

## Eigenständige Installation über SSH

[Windows-EXE](desktop/README.de.md) · [macOS](desktop/README-macOS.txt) · [Projekt](README.de.md)

Das Installationsskript läuft auf dem U1. Der Computer stellt das SSH-Terminal bereit. Der Autor hat Installation, Aktualisierung, Entfernung und die meisten Funktionen an einem echten U1 getestet. Isolierte Linux-Tests prüfen Installation und Wiederherstellung. Dies ist eine Vorabversion.

## Drei Schritte

1. Aktiviere SSH/Root-Zugriff in den Firmware-Einstellungen des U1. Lass den Drucker im Leerlauf, stelle alle Heizsollwerte auf null und beende geplante Aufträge, Trocknung und Kalibrierung. Deaktiviere vor Updates Nachtmodus und Fernzugriff. Vermeide parallele Zugriffe während der Installation.
2. Öffne das Terminal unter Windows oder macOS und führe `ssh root@PRINTER_IP` aus. Ersetze `PRINTER_IP` durch die lokale Adresse des U1. Prüfe bei der ersten Verbindung den SSH-Fingerabdruck und gib das SSH-Passwort des Druckers ein.
3. Füge den folgenden Befehl in die SSH-Sitzung ein, prüfe den Ablauf und bestätige mit `y`.

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Falls curl fehlt, kannst du wget verwenden.

```sh
wget -O /userdata/u1-companion-install.sh https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh && sh /userdata/u1-companion-install.sh
```

Warte auf `Installation verified` und öffne die angezeigte HTTP-Adresse. Die Einstellungen erklären, wie du dem HTTPS-Zertifikat vertraust. Zertifikate und Kopplungscodes werden für jeden Drucker einzeln erzeugt. Installiere niemals das Zertifikat eines anderen Druckers.

## Lieferumfang

Das Paket enthält die Oberfläche in 21 Sprachen, den Snapmaker-Katalog, Bibliotheken für Farben, Spulen und Leerspulen, Verbrauchserfassung, Drucksteuerung, Pausen, Wartung, K-Kalibrierung, Temperaturprofile, Trocknung, Deckellüfter sowie Alexa-Bridge, Codex und Komponenten für den geschützten Fernzugriff. Verbinde Amazon oder OpenAI und aktiviere den Fernzugriff bei Bedarf selbst in den Einstellungen. Diese Verbindungen sind anfangs inaktiv.

Persönliche Bibliotheken sind leer. Das Paket enthält keine privaten E-Mails, Konten, Schlüssel, Druckeradressen, Zertifikate, NFC-Tags, Spulen, Farben, Druckdateien, Verläufe, Chats, Protokolle oder Sicherungen des Autors. Hinweise auf Rechte Dritter und der öffentliche Empfehlungslink des Autors im Snapmaker-Katalog bleiben erhalten.

## Voraussetzungen und automatische Prüfungen

Die Companion-Dienste starten nach Wiederherstellung der persistenten Systemschicht des U1. Der Installer fügt einen markierten Block zu `/etc/init.d/S99input-event-daemon` hinzu. Er startet nur fehlende Companion-Prozesse. Beim Entfernen bleiben der ursprüngliche Inhalt und fremde Änderungen erhalten. Das Startprotokoll liegt in `/run/u1-companion-boot.log`.

Bei aktiviertem Fernzugriff erfolgen nach vorübergehenden Verbindungsfehlern neue Versuche mit 5 Sekunden bis 5 Minuten Abstand. Deaktivieren beendet die Versuche. Fehlender Kopplungscode, ungeschütztes Gateway oder falsche Prüfsumme stoppen den Tunnel. Ändert sich nach dem Neustart die temporäre Cloudflare-Adresse, aktualisiere den Endpunkt des persönlichen Alexa-Skills.

- Linux ARM64 auf dem U1 mit Root-SSH, originalem Python ab 3.11, nginx, OpenSSL, start-stop-daemon, Internet und gültigen CA-Zertifikaten.
- Die CPU- und Speicherisolation mit cgroups muss verfügbar sein. KI, Alexa und Fernzugriff erhalten eigene Limits. Die Druckerdienste bleiben außerhalb dieser Gruppen.
- Mindestens 1,5 GiB freier Platz unter `/userdata` für Downloads, Vorbereitung und Sicherung. Bestehende Dateien und Sicherungen bleiben erhalten. Temporäre Laufzeitarchive werden nach Erfolg entfernt.
- Die API für vier Druckköpfe und die originale Pausenfunktion müssen bekannt sein. Bei ungeprüfter Firmware stoppt die Installation.
- Manuelle HTTPS-Konfigurationen und frühere Eigeninstallationen erfordern eine Prüfung vor der Migration. Aktualisierungen des einheitlichen Installers werden unterstützt.
- Fehlt `/oem/.debug`, weist der Ablauf vor der Bestätigung darauf hin, dass diese Datei angelegt wird. Damit bleiben auch andere Systemänderungen nach Neustarts erhalten.

Der Installer sendet keine Druck-, Heiz- oder Bewegungsbefehle. Er ergänzt eigene Module und markierte Konfigurationseinträge, prüft nginx, startet Klipper im Leerlauf neu und kontrolliert Dienste, Ressourcenlimits und den geschützten Zugang. Fluidd-JavaScript, Pausenmakros, `virtual_sdcard.py` und Benutzerdaten bleiben erhalten.

## Prüfung ohne Installation

Führe nach dem Herunterladen des Skripts den folgenden Befehl auf dem U1 aus.

```sh
sh /userdata/u1-companion-install.sh --check
```

Der Befehl prüft das kleine Installationsprogramm, die U1-API, den Druckerzustand und die bekannte Firmware. Er installiert keine Anwendung und startet keine Dienste neu.

## Aktualisieren oder entfernen

Lade das aktuelle Skript herunter und führe nur den gewünschten Befehl aus.

- Aktualisieren — `sh /userdata/u1-companion-install.sh --update`
- Entfernen — `sh /userdata/u1-companion-install.sh --uninstall`

Zum Entfernen ist eine Installationsdateiliste erforderlich. Verwaltete Dateien werden gesichert. Persönliche Daten, Zugangsdaten, Zertifikate und das gemeinsame Flag `/oem/.debug` bleiben erhalten. Prüfe manuelle Installationen vor der Migration. Die Firmware wird nicht zurückgesetzt.

## Sicherung und Wiederherstellung

Der Installer zeigt einen eindeutigen Pfad unter `/userdata/u1-addons-backups/unified-...` an. Er enthält ersetzte Dateien, das Transaktionsprotokoll, die vorige Dienstliste und eine separate schreibgeschützte Momentaufnahme von Bibliothek, Bestand und Abrechnung. Bewahre ihn vertraulich auf. Die Wiederherstellung von Dateien erhält aktuelle Bibliotheken und Zugangsdaten. Die Momentaufnahme wird nicht automatisch importiert.

Verwende im Leerlauf **genau den angezeigten Sicherungspfad**.

```sh
sh /userdata/u1-companion-install.sh --rollback /userdata/u1-addons-backups/unified-YOUR-BACKUP
```

Bei Fehlern versucht das Programm eine automatische Wiederherstellung. Wenn Dateien zwischenzeitlich geändert wurden, ein Druck startet oder eine sichere Wiederherstellung nicht möglich ist, stoppt es und zeigt den Sicherungspfad an. Überschreibe `printer.cfg` nicht ungeprüft. Wiederhole die Installation nicht während eines Drucks. Prüfe nach einem Stromausfall Protokoll und Sicherung. Eine automatische Wiederherstellung ist dann nicht garantiert.

## Für Entwickler

`python -m unittest discover -s installer/tests -v` testet ein isoliertes Dateisystem und simulierte APIs ohne Druckerzugriff. Der Build verwendet versionierte Quellen, eine saubere Oberfläche und festgelegte Archive. Er lehnt private Pfade und Schlüsselmuster ab und erzeugt SHA256SUMS. Die Quellen der Komponenten stehen in [RUNTIMES.de.md](installer/RUNTIMES.de.md).
