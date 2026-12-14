# mkgost

Учебные документы из одного исходника Markdown и профиля TOML.
Собирает PDF/DOCX отчёта и PDF/PPTX слайдов. Код подключается
прямо из файлов; положение подписей меняется в профиле.

## Читать

Откройте **[docs/index.html](docs/index.html)** в браузере.
Это одна статическая книга: спецификация языка и практический
гайдбук. Она работает офлайн, содержит поиск, копирование
примеров, светлую, тёмную и чёрно-белую темы.

- [Спецификация в PDF](docs/specification.pdf).
- [Спецификация и гайдбук одним PDF](docs/handbook.pdf).
- [Учебные проекты](examples/).

Документация оформлена для чтения. Правила оформления
выходных учебных работ задаёт отдельный профиль программы.

## Установить

Linux, из распакованной папки:

```sh
bash scripts/install.sh
```

Windows: запустите `scripts\install.bat`.

Из GitHub в Linux одной командой:

```sh
curl -fsSL \
  https://raw.githubusercontent.com/withoutforget/mkgost/main/scripts/bootstrap.sh \
  | bash
```

Установщик создаёт `.venv`, предлагает подключить команду
к `PATH` и создать учебный проект. Права администратора
не требуются. Нужен Python 3.13+; при наличии `uv` можно
получить подходящий Python через него. Движки и шрифты
проверяются отдельно: установка описана в первом уроке.

После добавления в `PATH` откройте новый терминал:

```text
mkgost --version
mkgost doctor
mkgost init my-work
```

Перейдите в `my-work` и выполните:

```text
mkgost build input.md --config conf.toml --out result
```

Будут созданы отчёт PDF/DOCX и слайды PDF/PPTX.
Папка результата должна быть новой или пустой.
Без изменения `PATH` используйте `scripts/mkgost`
или `scripts\mkgost.bat` из папки приложения.

## Зависимости

Python-код использует стандартную библиотеку. Для сборки
нужны Typst и Pandoc, для проверки PDF — Poppler.
Стандартный профиль отчёта использует Times New Roman,
слайды — Arial, листинги — DejaVu Sans Mono.
Эти шрифты не следует путать со шрифтами самой книги.
`mkgost doctor` показывает, чего не хватает в вашей системе.

Собственный формат — подмножество Markdown с директивами,
а не полная реализация CommonMark. Точное описание:
[docs/specification.md](docs/specification.md).

## Разработка

Точка входа — `src/main.py`, реализация — `src/formatter`.
Установщик запускает её через своё окружение без установки
пакетов из PyPI. Исходники книги — `docs/*.md`.

Проверки из корня проекта:

```sh
PYTHONPATH=src python tests/core.py
PYTHONPATH=src python tests/package.py
```

Пересборка документации требует Pandoc и Typst:

```sh
python scripts/build_docs.py
```

Лицензии встроенных шрифтов книги находятся в `docs/fonts`.
