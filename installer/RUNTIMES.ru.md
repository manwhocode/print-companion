# Зафиксированные версии компонентов

[English](RUNTIMES.md) · **Русский** · [Deutsch](RUNTIMES.de.md)

Бинарные файлы находятся в выпусках. Сборщик сверяет контрольные суммы перед публикацией. Перед установкой принтер получает SHA256SUMS по HTTPS с проверкой сертификата и сверяет файлы.

| Компонент | Источник | Файл выпуска и SHA-256 |
|---|---|---|
| Node.js 22.23.4 ARM64 | https://nodejs.org/dist/v22.23.4/node-v22.23.4-linux-arm64.tar.xz | Перепакованный `node-runtime.tar.gz`: `f728182437fc0f67ad80e9904870b857cd36087e2445c938bff17d5386fd9e89` |
| Codex CLI 0.162.1 ARM64 musl | npm `@openai/codex` для платформы, версия `0.162.1-linux-arm64` | Сжатый CLI `codex-arm64.gz`: `37e96e48cd4635733d7654d126870ab7ae69c5d5a0e686cf46e29f119b9f844d` |
| cloudflared 2026.11.0 ARM64 | https://github.com/cloudflare/cloudflared/releases/tag/2026.11.0 | `cloudflared-linux-arm64`: `abe54a006acf9faf2d19ee9d953cb0d0804e92f59c5382a162e57b84d086f56f` |

Исходная SHA-256 архива Node xz — `6287aa46b6c375d816e63ae66d024fbbfd70404825aabdfdf898a970871d2f4b`. В проверенной версии Python на U1 нет lzma, поэтому тот же tar сжат в gzip без изменения содержимого. Codex тоже сжат для загрузки. SHA-256 распакованного файла — `071cbe8d821cf1b02b6d8ba6c8b7991b228fcb8519dcb68a37d31222bb8cabe5`.

Исходные лицензии и уведомления сохранены в LICENSES/ и устанавливаются с приложением. Зависимости npm для Alexa перечислены в alexa/package-lock.json, две публичные правки поставщика находятся в alexa/. Сеансы Amazon, ключи API, данные авторизации, принтера и личной библиотеки в эти компоненты не входят.
