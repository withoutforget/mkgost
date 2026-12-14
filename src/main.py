from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from formatter.__main__ import CommandParser

VERSION = "0.1.0"

PROFILE = """[document]
title = "Первая работа"

[layout]
cover = false
contents = false
chapter_break = false

[captions.figure]
position = "bottom"
align = "center"

[captions.table]
position = "top"
align = "left"
"""

DOCUMENT = """# Первая работа

Это учебный проект mkgost. Данные — в таблице @{tab:formats}.

:::table caption="Форматы" id="tab:formats"
| Формат | Назначение |
| --- | --- |
| PDF | Чтение и печать |
| DOCX | Редактирование |
:::

## Формула и код

$$
E = m c^2
$$

:::code path="code/sample.py" lang="python" caption="Квадрат"

![Путь документа](assets/diagram.svg)

:::slide title="Первая работа"
- Исходник хранит содержание.
- Профиль задаёт оформление.
- Программа собирает результат.
:::
"""

SAMPLE = """def square(value: int) -> int:
    return value * value


print(square(5))
"""

IMAGE = """<svg xmlns="http://www.w3.org/2000/svg"
 viewBox="0 0 640 120">
<rect x="1" y="1" width="638" height="118"
 fill="white" stroke="#18354b"/>
<text x="320" y="72" text-anchor="middle"
 font-family="Arial" font-size="25">
Исходник → Модель → Документы
</text>
</svg>
"""


def init_project(target: Path) -> int:
    if target.exists() and (
        not target.is_dir() or any(target.iterdir())
    ):
        raise ValueError("Каталог проекта должен быть новым/пустым")
    target.mkdir(parents=True, exist_ok=True)
    files = {
        "input.md": DOCUMENT,
        "conf.toml": PROFILE,
        "code/sample.py": SAMPLE,
        "assets/diagram.svg": IMAGE,
    }
    for name, content in files.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as file:
            file.write(content)
    print(f"Создан проект: {target.resolve()}")
    print("Перейдите в его папку и выполните:")
    print("mkgost build input.md --config conf.toml --out result")
    return 0


def doctor() -> int:
    print(f"mkgost {VERSION} · Python {sys.version.split()[0]}")
    missing: list[str] = []
    for name in [
        "typst",
        "pandoc",
        "pdfinfo",
        "pdffonts",
        "pdftotext",
    ]:
        path = shutil.which(name)
        print(f"{'OK' if path else 'НЕТ'} {name}: {path or 'PATH'}")
        if path is None:
            missing.append(name)
    if shutil.which("typst"):
        result = subprocess.run(
            ["typst", "fonts"],
            capture_output=True,
            text=True,
            check=False,
        )
        for font in ["Times New Roman", "Arial", "DejaVu Sans Mono"]:
            found = result.returncode == 0 and font in result.stdout
            print(f"{'OK' if found else 'НЕТ'} шрифт {font}")
            if not found:
                missing.append(font)
    else:
        print("Шрифты: проверка после установки Typst")
    if missing:
        print("Отсутствует: " + ", ".join(missing))
        print("Установка движков: docs/index.html → Установка.")
        print("Повторите mkgost doctor после изменения PATH.")
        return 1
    print("Среда готова для PDF, DOCX и PPTX.")
    return 0


def forward(arguments: list[str]) -> int:
    from formatter.__main__ import main as formatter_main

    previous = sys.argv
    sys.argv = ["mkgost", *arguments]
    try:
        return formatter_main()
    finally:
        sys.argv = previous


def main(arguments: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if arguments is None else arguments)
    if args and args[0] in {"build", "import", "check"}:
        return forward(args)
    parser = CommandParser(
        prog="mkgost",
        description="Разметка учебной работы → PDF, DOCX, PPTX",
        epilog=(
            "mkgost build SOURCE --config PROFILE --out NEW_DIR; "
            "mkgost import SOURCE --out FILE; "
            "mkgost check FILE [--config PROFILE]"
        ),
    )
    parser.add_argument(
        "--version", action="version", version=VERSION
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="Проверить движки и шрифты")
    create = commands.add_parser(
        "init", help="Создать учебный проект"
    )
    create.add_argument("path", type=Path)
    for name in ["build", "import", "check"]:
        commands.add_parser(name, help="Справка: mkgost " + name)
    namespace = parser.parse_args(args)
    try:
        if namespace.command == "doctor":
            return doctor()
        return init_project(namespace.path)
    except (OSError, ValueError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
