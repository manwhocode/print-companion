# Print Companion

[English](README.md) · **Русский** · [Deutsch](README.de.md)

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Print Companion работает прямо на Snapmaker U1.** Проверяйте катушки, управляйте печатью и следите за обслуживанием с телефона или компьютера. Это неофициальный интерфейс на основе Snapmaker Fluidd и локальных служб Python. Для основных функций не нужны дополнительный сервер и постоянно включённый ПК. Alexa, Telegram и GPT используют собственные аккаунты и сервисы.

Экспериментальная сборка для Staging использует общий код с версией для командной строки. Предлагаемые [расширения U1](https://github.com/Bespok3d/u1-base/pull/11) идут отдельно. В Bespok3d камера берёт свежий кадр без дополнительных движений принтера.

| Ветка | Установка | Назначение |
| --- | --- | --- |
| main | Командная строка | Личная и конкурсная версия. Сохранён адаптер выборочного максимального буста. |
| bespok3d | Print Companion Suite | 19 модулей Bespok3d. Home ставится по желанию. До доработки u1-base скорость и поток регулируются штатными командами. |

В Bespok3d применение профилей при старте, паузы по слоям и нагрев при сушке также зависят от новых служб. Податчики и параметры тихого движения доступны для чтения. См. [статус модулей](docs/STATUS.ru.md).

<a id="installation"></a>

## Установка

[Установка](INSTALL.ru.md) · [Руководство](docs/guide/README.ru.md) · [Alexa](alexa-skill/README.ru.md) · [Build](docs/BUILD.md)

## Возможности

Откройте **Библиотека → Каталог Snapmaker**, выберите регион магазина и нажмите **Обновить библиотеку**. Если магазин ограничивает запросы или соединение прервалось, Companion может загрузить [ежедневную копию с GitHub](https://github.com/manwhocode/print-companion/tree/catalog-data). При сбое сохраняются прежние данные и их дата. Ваши катушки остаются на U1. В ссылках магазина ЕС есть партнёрский код.

- **[Тест скорости интернета на U1](docs/guide/README.ru.md#тест-скорости-интернета-на-u1)**
- Библиотека цветов, производители и материалы. Учитывайте вес пустых катушек, остаток пластика и стоимость печати.
- QR-этикетки и метки NTAG216 NFC. Поддержка NFC зависит от телефона и браузера. Для записи на iPhone нужно приложение NFC.
- Управление печатью, отложенный запуск, пауза по таймеру или на заданном слое для магнитов со штатными проверками U1.
- Калибровка K, наследование профилей, температуры сопла и стола, экспорт расхода и ошибок, напоминания об обслуживании, ночной режим вентиляторов крышки и сушка на столе.
- Голосовые уведомления Alexa, помощник GPT/Codex с раздельным хранением доступов и подтверждением действий.
- Интерфейс на 21 языке.

## Управление модулями

Откройте **Настройки → Управление модулями** по доверенному HTTPS. Выберите набор или измените отдельные переключатели, затем нажмите «Сохранить». **Lite** выключает все пять интеграций. **Standard** добавляет камеру, Telegram и автоматические уведомления. **Pro** дополнительно включает Alexa. **Full** добавляет GPT. Доступны только установленные модули. Привязки аккаунтов и данные катушек сохраняются.

Готовые наборы меняют только интеграции. Отдельно выберите планировщик, восстановление, калибровки принтера, калибровочные модели, обслуживание, сушку, ночной режим, паузы для магнитов, настройки податчиков и тест скорости. Сохраните изменения. Если модуль занят, завершите его задачу и повторите сохранение. До этого вся группа настроек останется без изменений. При отключении модуля его данные и файлы сохраняются.

Без камеры Telegram управляет принтером и сообщает об ошибках текстом. Если выключить Telegram, галерея и Alexa продолжат работать. Переключатель уведомлений приостанавливает автоматические сообщения Telegram и объявления Alexa. Команды при этом доступны. Завершение печати не ждёт снимка.

Панель модулей отдельно показывает, поддерживает ли принтер сохранённый K, температурные профили и максимальный буст. Для конкретной печати ещё нужны подходящий G-code и совпадающая катушка. Без фильтра движения в Bespok3d можно вручную менять скорость и подачу. Для выборочного буста нужны дополнительные возможности u1-base.

Companion загружает другие экраны Fluidd и сканер QR по запросу. Отключённые при запуске интеграции можно включить здесь без перезапуска принтера.

## Тест скорости интернета на U1


Когда принтер свободен, откройте **Настройки → Скорость интернета → Запустить тест**. U1 измеряет загрузку, отдачу и задержку TCP. Цветная шкала оценивает загрузку от **«Плохо»** до **«Отлично»**. Локальная передача G-code по сети проверяется отдельно.

<a href="docs/assets/u1-internet-speed-ru.png"><img src="docs/assets/u1-internet-speed-ru.png" width="354" alt="Тест скорости интернета на U1"></a>

[Как читать шкалу](docs/guide/README.ru.md#тест-скорости-интернета-на-u1)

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

## Лицензия

GPL-3.0. См. LICENSE и NOTICE.md. Имена и авторские права Snapmaker и Fluidd сохраняются.

---

## Поддержать разработку

Нравится Print Companion? Угостите меня чашкой кофе. Ваша поддержка помогает добавлять функции, исправлять ошибки и делать приложение удобнее. Спасибо!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

[Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).
