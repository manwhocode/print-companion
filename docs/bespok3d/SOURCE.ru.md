# Print Companion для Bespok3d

[English](SOURCE.md) · **Русский** · [Deutsch](SOURCE.de.md)

Эта версия основана на [исходниках Print Companion](https://github.com/manwhocode/print-companion/tree/aa2e814ea773d2e4abe0868cbfe7647e097f06f7) под GPLv3, коммит `aa2e814ea773d2e4abe0868cbfe7647e097f06f7`. Лицензии и уведомления Fluidd, Snapmaker Fluidd и зависимостей сохранены в `doc` и `files/licenses`. См. также [уведомления репозитория](https://github.com/manwhocode/print-companion/blob/main/NOTICE.md).

## Авторы калибровочных моделей

За основу образцов температуры и объёмного расхода взяты [модели Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer/tree/main/resources/calib). См. [руководство](https://github.com/Snapmaker/OrcaSlicer/blob/main/doc/calibration/Calibration.md) и [лицензию Snapmaker Orca](https://github.com/Snapmaker/OrcaSlicer/blob/main/LICENSE.txt). Скрипты CAD выделяют участки и диапазоны температур, готовят стол U1 и меняют настройки теста. Условия исходных моделей сохраняются.

- [Smart compact temperature calibration tower](https://www.thingiverse.com/thing:2729076) — gaaZolee, adapted — the OrcaSlicer project.
- [Extrusion Test Structure](https://www.printables.com/model/342075-extrusion-test-structure) — Stefan of CNC Kitchen, adapted — the OrcaSlicer project.

## Состав исходников

В архив исходников выпуска входят подготовленный интерфейс Vue, службы Python, код установщика Windows, скрипты CAD, преобразования пакетов и тесты. Автономная версия в репозитории развивается отдельно. Установщик Bespok3d не преобразует её в плагин.

Соберите `frontend` через Node, npm, файл фиксации версий и Vite. Эти зависимости не связаны с зависимостями каталога. Код серверной части также доступен в подписанных архивах .b3. Скрипты staging описывают рабочую среду с исходным деревом `publication/voice-beta8-work` и архивом `u1-companion.tar.gz` в `publication/releases/v0.1.1-beta.9`. Используется Bespok3d/b3-builder версии `6a3c75ed4c743dbb0277c2bdf3fcf2067534305f`. Локальной сборке выпуска нужны SDK U1, Python, окружение PyInstaller под Windows, автономные пакеты калибровок и локальный ключ подписи. Для чтения кода ключи и доступы не требуются. Другой ключ создаёт другую идентичность издателя.
