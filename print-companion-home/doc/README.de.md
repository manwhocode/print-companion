# Print Companion Home

[English](README.md) · [Русский](README.ru.md) · **Deutsch**

Die optionale Erweiterung öffnet Companion über die Hauptadresse des Snapmaker U1. Die Druckerauswahl und Links zu anderen Fluidd-Tabs bleiben erhalten.

1. Installiere [Print Companion über Bespok3d](../../docs/bespok3d/INSTALL.de.md) auf einem U1 mit originalem Fluidd. Home benötigt den ursprünglichen nginx-Pfad `/` ohne eine weitere exakte Regel `location = /`.
2. Wähle `print-companion-home` in Bespok3d oder ergänze den CLI-Installationsbefehl um `--with-home`. CLI und EXE aktualisieren eine installierte Home-Erweiterung automatisch.
3. Prüfe Companion über die Druckeradresse. Das originale Fluidd erreichst du unter `/index.html#/`. Entferne nur Home, um die ursprüngliche Startseite wiederherzustellen.
