from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Never
from zipfile import BadZipFile

from .checker import check_pdf
from .config import load
from .engine import compile_pdf, prepare_assets
from .importer import import_docx
from .model import FormatError
from .office import Exporter
from .parser import read
from .presentation import export as export_slides
from .typst import Renderer


class CommandParser(argparse.ArgumentParser):
    def format_help(self) -> str:
        result = super().format_help()
        for source, target in [
            ("usage:", "Запуск:"),
            ("positional arguments:", "Команды:"),
            ("options:", "Параметры:"),
            ("show this help message and exit", "Показать справку"),
        ]:
            result = result.replace(source, target)
        return result

    def error(self, message: str) -> Never:
        for source, target in [
            (
                "the following arguments are required:",
                "Нужны аргументы:",
            ),
            ("unrecognized arguments:", "Неизвестные аргументы:"),
            ("invalid choice", "неизвестное значение"),
            ("choose from", "допустимо"),
            ("argument", "аргумент"),
            ("expected one аргумент", "ожидается значение"),
        ]:
            message = message.replace(source, target)
        self.exit(2, "Ошибка параметров: " + message + "\n")


def build(
    source: Path, config_path: Path, folder: Path, formats: str
) -> list[Path]:
    kinds = set(formats.split(","))
    if not kinds or kinds - {"pdf", "docx", "pptx", "slides-pdf"}:
        raise FormatError("Форматы: pdf,docx,pptx,slides-pdf")
    document = read(source)
    config = load(config_path)
    if {"pptx", "slides-pdf"} & kinds and not any(
        block.kind == "slide" for block in document.blocks
    ):
        raise FormatError("Для презентации добавьте блоки :::slide")
    for block in document.walk():
        if block.kind in config.captions:
            config.caption(block.kind, block.attrs)
    folder = folder.resolve()
    if folder.exists() and any(folder.iterdir()):
        raise FormatError(
            "Папка результата должна быть новой или пустой"
        )
    folder.mkdir(parents=True, exist_ok=True)
    assets = prepare_assets(document, folder / "assets")
    renderer = Renderer(document, config, assets)
    report = folder / "report.typ"
    report.write_text(renderer.report(), encoding="utf-8")
    results = [report]
    if "pdf" in kinds:
        compile_pdf(report, folder / "report.pdf")
        results.append(folder / "report.pdf")
        errors = check_pdf(folder / "report.pdf", config.cover)
        (folder / "check.json").write_text(
            json.dumps(errors, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if errors:
            raise FormatError("Проверка PDF: " + "; ".join(errors))
    exporter = Exporter(document, config, folder, assets)
    if "docx" in kinds:
        target = folder / "report.docx"
        exporter.export(target)
        results.append(target)
    if "slides-pdf" in kinds:
        slides = folder / "slides.typ"
        slides.write_text(renderer.slides(), encoding="utf-8")
        compile_pdf(slides, folder / "slides.pdf")
        results.extend([slides, folder / "slides.pdf"])
    if "pptx" in kinds:
        target = folder / "slides.pptx"
        export_slides(document, config, target, assets)
        results.append(target)
    (folder / "resolved.json").write_text(
        json.dumps(
            {
                "source": str(document.path),
                "labels": document.labels,
                "outputs": [str(path.name) for path in results],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    parser = CommandParser(
        description="Форматтер учебных работ: Markdown → документы"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", help="Собрать документы")
    make.add_argument("source", type=Path)
    make.add_argument("--config", type=Path, required=True)
    make.add_argument("--out", type=Path, required=True)
    make.add_argument(
        "--formats", default="pdf,docx,pptx,slides-pdf"
    )
    importer = commands.add_parser(
        "import", help="Импортировать DOCX"
    )
    importer.add_argument("source", type=Path)
    importer.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("check", help="Проверить PDF отчёта")
    check.add_argument("source", type=Path)
    check.add_argument("--config", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "build":
            results = build(
                args.source, args.config, args.out, args.formats
            )
            for path in results:
                print(f"Создан: {path}")
        elif args.command == "import":
            warnings = import_docx(args.source, args.out)
            print(f"Создан: {args.out}")
            for warning in warnings:
                print("Проверьте: " + warning)
        else:
            cover = load(args.config).cover if args.config else False
            errors = check_pdf(args.source, cover)
            for error in errors:
                print(error)
            if errors:
                return 1
            print(
                "A4, шрифты и границы текста: нарушений не найдено"
            )
    except (
        OSError,
        ValueError,
        BadZipFile,
        tomllib.TOMLDecodeError,
    ) as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
