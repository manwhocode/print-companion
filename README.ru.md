# Print Companion

[English](README.md) · **Русский** · [Deutsch](README.de.md)

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion работает прямо на Snapmaker U1.** Проверяйте катушки, управляйте печатью и следите за обслуживанием с телефона или компьютера. Это неофициальный интерфейс на основе Snapmaker Fluidd и локальных служб Python. Для основных функций не нужны дополнительный сервер и постоянно включённый ПК. Alexa, Telegram и GPT используют собственные аккаунты и сервисы.

## Инструкции

- [Установка и откат Bespok3d](docs/bespok3d/INSTALL.ru.md) · [Руководство пользователя U1](print-companion/doc/README.ru.md) · [Дополнение Home](print-companion-home/doc/README.ru.md)
- [Автономная установка через SSH](INSTALL.ru.md) · [Windows](desktop/README.ru.md) · [macOS](desktop/README-macOS.txt)
- [Общий навык Alexa](alexa-skill/broker/README.ru.md) · [Личный навык Alexa](alexa-skill/README.ru.md) · [Исходники и авторы](docs/bespok3d/SOURCE.ru.md)

## Новое в 0.1.46-pre · Установка через Bespok3d Staging

[Скачать Print Companion 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Заявка в каталог Staging №104](https://github.com/Bespok3d/main-index/pull/104)

Заявка прошла автоматическую проверку и ожидает рассмотрения. Для привязанного принтера с Bespok3d 0.7.8 Staging и адаптером U1 подойдут подписанный плагин .b3, EXE для Windows или ZIP для командной строки. Дополнение Home открывает Companion по адресу принтера. Fluidd остаётся по пути `/index.html#/`.

Перед переходом сохраните резервную копию и удалите автономную версию. Дождитесь окончания заданий и остывания U1. В распакованной папке CLI выполните `python install.py --ip PRINTER_IP --check`. Нужно не менее 384 МиБ свободной ОЗУ. Установка перезапускает Klipper и веб-сервер.

## Возможности

- **[Тест скорости интернета на U1](print-companion/doc/README.ru.md#тест-скорости-интернета-на-u1)** · 0.1.48-pre
- Библиотека цветов, производители и материалы. Учитывайте вес пустых катушек, остаток пластика и стоимость печати.
- QR-этикетки и метки NTAG216 NFC. Поддержка NFC зависит от телефона и браузера. Для записи на iPhone нужно приложение NFC.
- Управление печатью, отложенный запуск, пауза по таймеру или на заданном слое для магнитов со штатными проверками U1.
- Калибровка K, наследование профилей, температуры сопла и стола, экспорт расхода и ошибок, напоминания об обслуживании, ночной режим вентиляторов крышки и сушка на столе.
- Голосовые уведомления Alexa, помощник GPT/Codex с раздельным хранением доступов и подтверждением действий.
- Временный внешний доступ по HTTPS с локальным кодом привязки, защищённым API и отзывом сеансов WebSocket.
- Интерфейс на 21 языке.

## Тест скорости интернета на U1 · 0.1.48-pre

**Проверено на Snapmaker U1.** Функция доступна в тестовой сборке 0.1.48-pre. В выпуске 0.1.46-pre и текущей заявке Bespok3d её пока нет.

Когда принтер свободен, откройте **Настройки → Скорость интернета → Запустить тест**. U1 измеряет загрузку, отдачу и задержку TCP. Цветная шкала оценивает загрузку от **«Плохо»** до **«Отлично»**. Локальная передача G-code по сети проверяется отдельно.

<a href="docs/assets/u1-internet-speed-ru.png"><img src="docs/assets/u1-internet-speed-ru.png" width="354" alt="Тест скорости интернета на U1"></a>

[Как читать шкалу](print-companion/doc/README.ru.md#тест-скорости-интернета-на-u1)

## Голосовое управление принтером через Alexa

На английском (США) и немецком можно узнать статус и список команд, приостановить или продолжить печать, запустить калибровку стола, динамического потока одной или всех головок и компенсации вибраций X/Y. Подтвердите калибровку голосом. Для [личного навыка](alexa-skill/README.ru.md) нужны шесть цифр, для [общего навыка U1 Companion](alexa-skill/broker/README.ru.md) — восемь. Появление в магазине зависит от одобрения Amazon.

## Посмотрите Print Companion в работе

[![Print Companion · YouTube](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

[▶ Полная демонстрация · 18:37](https://www.youtube.com/watch?v=a3_lz2_JgmM)

## Внутри Print Companion

На главной панели видны управление печатью, скорость, статистика и четыре головки. В настройках есть семь акцентных цветов. На снимках показаны демонстрационные данные.

<a href="docs/assets/beta-7/01-dashboard.png"><img src="docs/assets/beta-7/01-dashboard.png" alt="Главная панель"></a>

Нажмите на любой снимок, чтобы открыть его в полном размере.

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/02-travel-speed.png"><img src="docs/assets/beta-7/02-travel-speed.png" alt="Скорость перемещений" width="390"></a><br><strong>Скорость перемещений</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/03-filament-stock.png"><img src="docs/assets/beta-7/03-filament-stock.png" alt="Остатки филамента" width="390"></a><br><strong>Остатки филамента</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/04-settings.png"><img src="docs/assets/beta-7/04-settings.png" alt="Настройки и цвета темы" width="390"></a><br><strong>Настройки и цвета темы</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/05-maintenance.png"><img src="docs/assets/beta-7/05-maintenance.png" alt="Обслуживание U1" width="390"></a><br><strong>Обслуживание U1</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/06-spool-for-head.png"><img src="docs/assets/beta-7/06-spool-for-head.png" alt="Назначение катушки" width="390"></a><br><strong>Назначение катушки</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/07-print-errors.png"><img src="docs/assets/beta-7/07-print-errors.png" alt="Ошибки печати" width="390"></a><br><strong>Ошибки печати</strong></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/assets/beta-7/08-filament-drying.png"><img src="docs/assets/beta-7/08-filament-drying.png" alt="Сушка филамента" width="390"></a><br><strong>Сушка филамента</strong></td>
    <td width="50%" align="center"><a href="docs/assets/beta-7/09-my-spools.png"><img src="docs/assets/beta-7/09-my-spools.png" alt="Мои катушки" width="390"></a><br><strong>Мои катушки</strong></td>
  </tr>
</table>

<details>
<summary>Бот Telegram</summary>

<img src="docs/assets/showcase-telegram.png" alt="Управление печатью, фото, свет и GPT в Telegram" width="600">

</details>

## Что нового в beta.7

- Обновлены главная панель, меню и всплывающие окна. Доступно семь акцентных цветов и 21 язык интерфейса.
- Отображается текущая скорость в мм/с. Кнопка **«Скорость / Перемещения»** переключает режим, стрелки меняют выбранное значение на 10 процентных пунктов. Скорость экструзии на размеченных мостах и нависаниях сохраняется. Раздельная регулировка требует совместимой штатной прошивки U1 и поддерживаемого G-code из Snapmaker Orca или OrcaSlicer.
- Катушку можно назначить на головку прямо из «Моих катушек». Таблица остатков сортируется по заголовкам. Отдельные записи об обслуживании и калибровке стола можно удалять из истории.
- Камера открывается во всплывающем окне. Можно управлять подсветкой, делать фото и скачивать выбранные снимки из галереи. Доступно автоматическое фото после печати перед опусканием стола.
- Telegram настраивается внутри программы. Бот может отправлять фото после печати, управлять принтером и обращаться к подключённому GPT. Во встроенном GPT добавлены команды, включая калибровку стола и управление камерой.
- Улучшена безопасность.

## Установка

[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe) · [macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip) · [Инструкция SSH](INSTALL.ru.md)

**Только для автономной версии.** Включите Root Access / SSH. Принтер должен быть свободен, нагрев выключен. На Windows используйте переносной EXE, на macOS распакуйте ZIP и откройте `U1-Companion.command` в Терминале. Доступны установка, обновление и удаление. Windows проверяли на U1, запуск на Mac пока не проверен. Для установки через терминал Windows, macOS или Linux подставьте адрес принтера вместо `PRINTER_IP`.

```sh
ssh root@PRINTER_IP
```

Сверьте отпечаток ключа, введите пароль SSH и выполните следующую команду **внутри SSH-сеанса**.

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Перед подтверждением проверьте план. Установщик сверит контрольные суммы, создаст копию, перезапустит свободный Klipper и покажет адрес для браузера. Личные библиотеки изначально пусты. В комплект входит только публичный каталог Snapmaker.

## В планах

Продолжение после отмены или долгого простоя и запуск с заданного слоя остаются в разработке. Восстановление печати на реальном принтере экспериментальное.

## Структура репозитория

- `frontend/` — Vue 2, Vuetify, TypeScript и тесты.
- `backend/` — службы Python, включая помощника `backend/u1_ai/`.
- `remote-access/` — шаблон шлюза и статические ресурсы. Ключ управления создаётся локально при установке.
- `alexa/` — необязательный мост Alexa с файлом фиксации версий npm.
- `services/` — примеры запуска для проверенных путей U1 с изоляцией ресурсов.
- `installer/` и `install.sh` — SSH-установщик, сборка выпуска и тесты с имитацией.
- `tools/legacy/` — прежние неполные установщики для справки.

База принтера, личные катушки, ключи, cookies Amazon, коды привязки, резервные копии, журналы, модели и исполняемые файлы сред выполнения не входят в исходники.

## Разработка интерфейса

Нужны Node.js 22 или 24 и npm. Выполните в `frontend/` следующие команды.

```sh
npm ci
npm run type-check
npm run test:unit -- --run tests/unit/u1Clipboard.spec.ts tests/unit/u1LocaleMessages.spec.ts tests/unit/u1ProgramSettings.spec.js
npm run build
```

`public/config.json` — нейтральный пример. Укажите адрес своего принтера для сервера разработки. Не отправляйте команды принтеру без присмотра из тестовой сборки.

## Проверка серверной части

На U1 проверен Python 3.11. Примеры тестов в `backend/` без управления принтером.

```sh
python test-u1-ai.py
python test-u1-data-store.py
```

Проверки Linux и физического устройства выполняются отдельно. Успешная сборка не гарантирует безопасное движение и восстановление печати. Перед продолжением проверьте сцепление детали со столом и координаты.

## Состав установки

В комплект входят интерфейс, учёт, обслуживание, профили, калибровки, паузы по слоям, сушка, вентиляторы и зависимости для Alexa, Codex и внешнего доступа. Подключайте интеграции самостоятельно. Автономные службы используют `/home/lava/u1-addons/filament-ui`, личные данные — `/userdata/u1-addons/`. Бинарные файлы с зафиксированными контрольными суммами и лицензиями поставляются в выпусках. Не открывайте порт 7125 в интернет.

## Участие в проекте

Предлагайте изменения через Pull Request из своей копии. Владелец управляет доступом и слияниями. См. CONTRIBUTING.md и SECURITY.md. Изменение и распространение копий регулирует GPL-3.0.

## Лицензия

GPL-3.0. См. LICENSE и NOTICE.md. Имена и авторские права Snapmaker и Fluidd сохраняются.

---

## Поддержать разработку

Нравится Print Companion? Угостите меня чашкой кофе. Ваша поддержка помогает добавлять функции, исправлять ошибки и делать приложение удобнее. Спасибо!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
