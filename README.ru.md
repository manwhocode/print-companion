## Новое в 0.1.46-pre · Установка через Bespok3d Staging

> **Установка через Bespok3d уже доступна для Snapmaker U1.** Пока заявка в каталог на рассмотрении, используйте Windows EXE или CLI из выпуска ниже. Оба установщика работают через Bespok3d на привязанном принтере.
>
> [Заявка на добавление в каталог Staging №104](https://github.com/Bespok3d/main-index/pull/104) прошла автоматическую проверку. Ждём решения команды Bespok3d.

[Скачать Print Companion 0.1.46-pre](https://github.com/manwhocode/print-companion/releases/tag/v0.1.46-pre) · [Инструкция](docs/bespok3d/INSTALL.ru.md) · [Дополнение Home](print-companion-home/doc/README.md) · [Исходники и авторы](docs/bespok3d/SOURCE.md)

Для этой тестовой версии нужны Bespok3d 0.7.8 Staging и адаптер U1. Дополнение Home открывает Companion по адресу принтера. Штатный Fluidd остаётся по пути `/index.html#/`.

Перед переходом экспортируйте резервную копию и удалите автономную версию. Дождитесь окончания печати и остывания принтера. Распакуйте ZIP и проверьте свободную память командой `python install.py --ip IP_ПРИНТЕРА --check`. Нужно не менее 384 МиБ свободной ОЗУ. При установке перезапускаются Klipper и веб-сервер. Инструкции SSH ниже относятся только к автономной версии.

**Print Companion работает прямо на Snapmaker U1.** Для основных функций не нужны отдельный сервер, постоянно включённый компьютер или дополнительное оборудование. Для Alexa, Telegram и GPT используются соответствующие сервисы и аккаунты. Интерфейс можно открыть в браузере на телефоне или компьютере. Авторство и лицензии исходных компонентов Fluidd и Snapmaker сохранены.

## Голосовое управление принтером через Alexa

В Print Companion v0.1.1-beta.8 можно голосом запустить калибровку стола, динамического потока одной или всех головок и компенсации вибраций по осям X и Y. Alexa также сообщает статус печати, ставит её на паузу, продолжает и зачитывает список команд. Калибровки требуют голосового подтверждения. Поддерживаются английский (США) и немецкий. [Настройка личного навыка Alexa](alexa-skill/README.ru.md).

## Посмотрите Print Companion в работе

[![Print Companion — Смотреть полную демонстрацию на YouTube · 18:37](docs/assets/u1-companion-video.jpg)](https://www.youtube.com/watch?v=a3_lz2_JgmM)

**[▶ Смотреть полную демонстрацию на YouTube · 18:37](https://www.youtube.com/watch?v=a3_lz2_JgmM)**

## Внутри Print Companion

На новой главной странице видны управление печатью, текущая скорость, статистика принтера и четыре головки. В настройках можно выбрать один из семи акцентных цветов. На скриншотах показан работающий интерфейс с демонстрационными данными.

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


---

<p align="center"><img src="docs/assets/u1-companion.png" width="144" height="144" alt="Print Companion" /></p>

**Публичная бета v0.1.1-beta.8.**

Скачать универсальные установщики: **[Windows EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe)** · **[macOS ZIP](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip)**. Доступны установка, обновление и удаление. Это бета-версия; восстановление печати остаётся экспериментальным.


# Print Companion

**Your smart 3D printing assistant · Ваш умный помощник для 3D-печати.**

Катушки, печать и обслуживание Snapmaker U1. Неофициальное дополнение на основе Snapmaker Fluidd.

Доступен **полный установщик через SSH, ранняя версия**. Установка, удаление и обновление успешно проверены автором на физическом U1. Большинство функций также уже протестированы и работают. Автоматические проверки Linux покрывают установку и откат. Неизвестную прошивку или конфликтующие изменения установщик отклоняет до установки.

## В планах

- Возобновление печати после отмены и длительной остановки.
- Запуск печати с выбранного слоя, а не с первого.

Эти возможности запланированы или находятся в разработке и пока не заявляются как полностью проверенные.

## Установка

**Windows:** [скачать универсальный EXE](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-Setup.exe). Прочитайте соглашение, поставьте галочку, укажите IP принтера. Если SSH-пароль меняли, отметьте соответствующую галочку и введите свой пароль; иначе стандартный пароль используется автоматически. Доступны «Установить», «Обновить» и «Удалить». EXE каждый раз получает актуальный установщик — менять его при выпуске новой версии модуля не нужно.

Программа переносная, Python и SSH-клиент уже внутри. Пароль не сохраняется. EXE пока без цифровой подписи; Windows может показать неизвестного издателя. Проверяйте контрольную сумму и скачивайте только из этого репозитория.

**Командная строка:** способ через SSH ниже остаётся доступным.

Включите SSH/root-доступ на U1, остановите печать и выключите нагрев. Откройте Терминал Windows или macOS и подключитесь, заменив `IP_ПРИНТЕРА` своим адресом:

```sh
ssh root@IP_ПРИНТЕРА
```

Введите SSH-пароль принтера. Затем вставьте **в открытое SSH-подключение** одну команду:

```sh
curl -fL https://raw.githubusercontent.com/manwhocode/print-companion/main/install.sh -o /userdata/u1-companion-install.sh && sh /userdata/u1-companion-install.sh
```

Подтвердите показанный план один раз. Установщик сам загрузит все компоненты, проверит контрольные суммы, сохранит резервную копию, установит дополнение, перезапустит свободный Klipper и покажет ссылку для браузера. Отдельные приложения на ПК не нужны.

[Подробная инструкция и откат](INSTALL.ru.md) · [English](README.md)

Личные библиотеки после новой установки пустые. Встроен только публичный каталог Snapmaker. Почты, аккаунты, ключи, катушки и история автора в поставку не входят. Alexa, GPT и внешний доступ каждый пользователь подключает сам.

Возможности: мои цвета и катушки, вес пустых катушек и остаток пластика, QR/NFC, учёт расхода и стоимости, печать и паузы, калибровка K, температуры, обслуживание, сушка, вентиляторы крышки, необязательные Alexa и GPT, внешний вход по коду. Интерфейс переведён на 21 язык.

Текущие исходники интерфейса находятся в frontend/, сервисов — в backend/, голосового моста — в alexa/. Настоящих ключей, кодов входа, данных катушек, сертификатов, моделей печати, журналов и резервных копий в репозитории нет. Исторические установщики в tools/legacy/ не устанавливают весь текущий функционал.

Изменения предлагайте через Pull Request из своей копии. Право записи в этот репозиторий и решение о слиянии остаются у владельца. Лицензия GPL-3.0 сохраняется: она разрешает людям изменять и распространять их собственные копии. Подробности сборки и ограничений — в README.md.

---

## Поддержать разработку

Нравится Print Companion? Угостите меня чашкой кофе! Ваша поддержка помогает мне развивать продукт, добавлять полезные функции, исправлять ошибки и делать приложение удобнее для всех. Спасибо, что поддерживаете проект!

<a href="https://www.buymeacoffee.com/snapIV"><picture><source srcset="frontend/src/assets/buy-me-a-coffee.svg" type="image/svg+xml"><img src="https://img.buymeacoffee.com/button-api/?text=Buy me a coffee&emoji=&slug=snapIV&button_colour=FFDD00&font_colour=000000&font_family=Cookie&outline_colour=000000&coffee_colour=ffffff" /></picture></a>

Мои проекты и модели: [Instagram](https://www.instagram.com/3dlabstorex/) · [MakerWorld](https://makerworld.com/ru/@user_110109506) · [Snapmaker Space](https://space.snapmaker.com/en/creator/75133?tab=models).

**Установщик macOS:** [U1-Companion-macOS.zip](https://github.com/manwhocode/print-companion/releases/latest/download/U1-Companion-macOS.zip). Распакуйте ZIP и откройте U1-Companion.command в Терминале. Встроенный SSH, установка, обновление и удаление. Запуск на Mac ещё не проверен.

[Голосовые команды Alexa](alexa-skill/README.ru.md): управление, состояние и таймеры; немецкие и английские варианты фраз. Нужны личный навык Alexa-hosted и привязка. Проверка на Echo ещё предстоит.
