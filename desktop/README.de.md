# Windows · Eigenständiges SSH-Installationsprogramm

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

[U1-Companion-Setup.exe herunterladen](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe) · [Voraussetzungen und Wiederherstellung](../INSTALL.de.md) · [Bespok3d-Ausgabe](../docs/bespok3d/INSTALL.de.md)

Das portable Programm für Windows x64 nutzt SSH. Python und der SSH-Client sind enthalten. Du brauchst weder Administratorrechte noch eine Installation auf dem PC. Wenn du Bespok3d nutzt, folge der separaten Anleitung. Betreibe nie beide Ausgaben gleichzeitig.

## Installieren, aktualisieren oder entfernen

1. Lade die EXE aus diesem Repository herunter und prüfe die Prüfsumme der Version. Die EXE ist unsigniert. Windows kann vor einem unbekannten Herausgeber warnen. Lass den Systemschutz aktiviert.
2. Sichere deine Daten. Aktiviere Root Access / SSH am U1. Warte, bis der Drucker frei und die Heizung aus ist. Öffne die EXE, lies Vereinbarung und Warnungen und markiere bei Zustimmung das Kästchen.
3. Gib die IP-Adresse des Druckers ein. Standardmäßig wird das Werkspasswort verwendet. Hast du es geändert, wähle **I changed the SSH password** und gib dein Passwort ein. Wähle **Install module** (installieren), **Update module** (aktualisieren) oder **Uninstall module** (entfernen).
4. Prüfe bei der ersten Verbindung den SSH-Fingerabdruck. Kontrolliere Version und Ablauf in der Konsole, bevor du bestätigst. Lass das Fenster offen und den Drucker bis zum Abschluss eingeschaltet.

## Was sich ändert

Das Programm ermittelt die neueste veröffentlichte Version, prüft Prüfsumme und Version von `install.sh` und zeigt die ausgewählte Version vor der Vorprüfung an. Ersetze ältere EXE-Dateien, die zwischengespeicherte Kopien aus `main` verwendeten. Die aktuelle EXE unterstützt künftige kompatible Versionen. Sie speichert nur den öffentlichen SSH-Schlüssel des Druckers und lehnt geänderte Schlüssel ab. Das Passwort wird nicht gespeichert.

Beim Entfernen sichert das Programm die verwalteten Dateien, entfernt die Komponenten und stellt die ursprünglichen Fluidd-Pfade wieder her. Bibliotheken, Zugangsdaten, Protokolle, Zertifikate und das gemeinsame Persistenz-Flag bleiben erhalten. Geänderte Dateien und ältere Installationen ohne Dateiliste erfordern eine manuelle Prüfung. Das Programm setzt die Firmware nicht zurück und sendet keine Druck-, Heiz- oder Bewegungsbefehle.

Das Paket enthält die GPL-3.0, Hinweise Dritter und eine Vereinbarung über Risiken, Gewährleistung und Haftung. Die Bestätigung schränkt weder GPL-Rechte noch zwingende gesetzliche Rechte ein.

## Aus dem Quellcode bauen

```sh
python -m pip install -r desktop/requirements-build.txt
python desktop/build_windows.py --output desktop/dist
```

Nutze unter Windows eine isolierte Python-Umgebung. Beim Bau prüft `--self-test` Abhängigkeiten und Lizenzdateien offline ohne Zustimmung zur Vereinbarung. Installation, Aktualisierung und Entfernung unter Windows wurden an einem echten U1 getestet. Der [macOS-Start](README-macOS.txt) muss noch auf einem Mac geprüft werden.
