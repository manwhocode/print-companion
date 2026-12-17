# Print Companion Home

[English](README.md) · **Русский** · [Deutsch](README.de.md)

Дополнение открывает Companion по основному адресу Snapmaker U1. Выбор принтера и ссылки на остальные вкладки Fluidd сохраняются.

1. Установите [Print Companion через Bespok3d](../../docs/bespok3d/INSTALL.ru.md) на U1 со штатным Fluidd. Нужен штатный путь `/` в nginx без других правил точного совпадения `location = /`.
2. Выберите `print-companion-home` в Bespok3d или добавьте `--with-home` к команде установки. CLI и EXE автоматически обновляют уже установленный Home.
3. Откройте адрес принтера и проверьте Companion. Штатный Fluidd доступен по пути `/index.html#/`. Чтобы вернуть исходную главную страницу, удалите только Home.
