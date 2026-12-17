# Festgelegte Laufzeitkomponenten

[English](RUNTIMES.md) · [Русский](RUNTIMES.ru.md) · **Deutsch**

Die Binärdateien liegen in den Releases. Der Build prüft diese Hashwerte vor der Veröffentlichung. Vor der Installation prüft der Drucker die Dateien anhand der über verifiziertes HTTPS geladenen SHA256SUMS.

| Komponente | Quelle | Datei und SHA-256 |
|---|---|---|
| Node.js 22.23.4 ARM64 | https://nodejs.org/dist/v22.23.4/node-v22.23.4-linux-arm64.tar.xz | Neu gepackt `node-runtime.tar.gz`: `f728182437fc0f67ad80e9904870b857cd36087e2445c938bff17d5386fd9e89` |
| Codex CLI 0.162.1 ARM64 musl | npm `@openai/codex` Plattformpaket, Version `0.162.1-linux-arm64` | Komprimierte CLI `codex-arm64.gz`: `37e96e48cd4635733d7654d126870ab7ae69c5d5a0e686cf46e29f119b9f844d` |
| cloudflared 2026.11.0 ARM64 | https://github.com/cloudflare/cloudflared/releases/tag/2026.11.0 | `cloudflared-linux-arm64`: `abe54a006acf9faf2d19ee9d953cb0d0804e92f59c5382a162e57b84d086f56f` |

Die ursprüngliche SHA-256 des Node-xz-Archivs ist `6287aa46b6c375d816e63ae66d024fbbfd70404825aabdfdf898a970871d2f4b`. Da das getestete Python des U1 kein lzma enthält, wurde dasselbe tar unverändert mit gzip komprimiert. Codex wurde ebenfalls für den Download komprimiert. Die SHA-256 nach dem Entpacken ist `071cbe8d821cf1b02b6d8ba6c8b7991b228fcb8519dcb68a37d31222bb8cabe5`.

Lizenzen und Hinweise bleiben in LICENSES/ erhalten und werden mit der Anwendung installiert. Die npm-Abhängigkeiten für Alexa stehen in alexa/package-lock.json, die beiden öffentlichen Anpassungen in alexa/. Amazon-Sitzungen, API-Schlüssel, Anmeldedaten, Druckerdaten und persönliche Bibliotheken sind nicht enthalten.
