# Print Companion · Installation

[English](INSTALL.md) · [Русский](INSTALL.ru.md) · [Deutsch](INSTALL.de.md)

[Eigenständige Version 0.2.0-pre.21 herunterladen](https://github.com/manwhocode/print-companion/releases/tag/standalone-v0.2.0-pre.21)

Wähle **CLI Core** für den Sofortdruck, manuelle Pausen, Spulenverwaltung, Verbrauch und Druckprofile. **CLI** enthält die vollständige eigenständige Version. Installiere nur eines der beiden Archive. Die Grundausstattung in Bespok3d umfasst Print Companion, Inventory, Usage und Print Profiles. Telegram und Alexa teilen sich eine Node.js-Laufzeitumgebung. Kamera und GPT funktionieren auch ohne sie.

1. Exportieren Sie die Companion-Daten und sichern Sie das Original. Beide Ausgaben dürfen nicht gleichzeitig laufen. Der U1 muss abgekühlt und frei von aktiven oder geplanten Aufträgen sein. Die Installation startet Klipper und nginx neu.
2. **Kommandozeile** · Prüfen Sie die Prüfsumme des CLI-Archivs anhand der Angabe des Herausgebers und entpacken Sie es. Prüfen Sie den Inhalt mit dem ersten Befehl am PC. Übertragen Sie das entpackte Verzeichnis auf den U1. Die weiteren Befehle sind für eine SSH-Sitzung als root in diesem Verzeichnis auf dem U1 vorgesehen. Überprüfen Sie vor der Installation die geplanten Änderungen. Der letzte Befehl dient nur der Wiederherstellung.

   ```sh
   python3 -I -B install.py verify
   python3 -I -B install.py check
   python3 -I -B install.py install
   ```

   `python3 -I -B install.py rollback`

3. **Bespok3d** · Sobald die signierte Sammlung verfügbar ist, wählen Sie Print Companion Suite, prüfen Sie die Rechte und installieren Sie alle Module derselben Version. Home ersetzt optional die Fluidd-Startseite. Entfernen Sie zuerst Home und dann die Sammlung. Der [Staging-Antrag](https://github.com/Bespok3d/main-index/pull/104) wird geprüft. Bis zur Aufnahme in den Katalog die signierten experimentellen Pakete nur für Tests verwenden.
4. Öffnen Sie `/print-companion/#/u1-filaments` auf dem U1 und prüfen Sie alle vier Zuordnungen. Sichern Sie Ihre Daten vor einem Wechsel der Ausgabe.

[Bedienungsanleitung](docs/guide/README.de.md)
