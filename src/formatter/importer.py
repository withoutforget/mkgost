from __future__ import annotations

import posixpath
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from .model import FormatError
from .wordstyle import R, W

A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def text(element: ET.Element, code: bool = False) -> str:
    parts: list[str] = []
    for child in element.iter():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "t" and child.text:
            parts.append(child.text)
        elif tag == "br":
            parts.append("\n" if code else " ")
        elif tag == "tab":
            parts.append("\t" if code else " ")
    return "".join(parts)


def import_docx(source: Path, target: Path) -> list[str]:
    try:
        return read_docx(source, target)
    except (BadZipFile, ET.ParseError, KeyError) as exc:
        raise FormatError(
            f"Повреждённый DOCX {source}: {exc}"
        ) from exc


def read_docx(source: Path, target: Path) -> list[str]:
    if source.suffix.lower() != ".docx":
        raise FormatError("Поддерживается Word в формате DOCX")
    if target.exists():
        raise FormatError(f"Файл уже существует: {target}")
    warnings: list[str] = []
    lines: list[str] = []
    media = target.parent / (target.stem + "-media")
    if media.exists():
        raise FormatError(f"Каталог уже существует: {media}")
    with ZipFile(source) as archive:
        own = False
        if "docProps/app.xml" in archive.namelist():
            app = ET.fromstring(archive.read("docProps/app.xml"))
            own = any(
                item.text == "Учебный форматтер 1"
                for item in app.findall(".//{*}Application")
            )
        document = ET.fromstring(archive.read("word/document.xml"))
        rels = ET.fromstring(
            archive.read("word/_rels/document.xml.rels")
        )
        links = {
            rel.get("Id", ""): rel.get("Target", "")
            for rel in rels
            if rel.get("TargetMode") != "External"
        }
        body = document.find(f"{{{W}}}body")
        if body is None:
            raise FormatError(
                "В DOCX не найдено содержимое документа"
            )
        for index, block in enumerate(body, 1):
            tag = block.tag.rsplit("}", 1)[-1]
            if tag == "sectPr":
                continue
            if tag == "tbl":
                rows = [
                    [
                        text(cell).replace("|", "/")
                        for cell in row.findall(f"{{{W}}}tc")
                    ]
                    for row in block.findall(f"{{{W}}}tr")
                ]
                if not rows or not rows[0]:
                    continue
                width = max(map(len, rows))
                rows = [
                    row + [""] * (width - len(row)) for row in rows
                ]
                for i, row in enumerate(rows):
                    lines.append("| " + " | ".join(row) + " |")
                    if i == 0:
                        lines.append(
                            "| " + " | ".join(["---"] * width) + " |"
                        )
                lines.append("")
                if block.find(f".//{{{W}}}gridSpan") is not None:
                    warnings.append(
                        f"Блок {index}: объединения ячеек сняты"
                    )
                continue
            if tag != "p":
                warnings.append(
                    f"Блок {index}: не поддерживается {tag}"
                )
                continue
            style = block.find(f"{{{W}}}pPr/{{{W}}}pStyle")
            name = (
                style.get(f"{{{W}}}val", "")
                if style is not None
                else ""
            )
            value = text(block, code=name in {"SourceCode", "Code"})
            if match := re.fullmatch(
                r"(?:Heading|Заголовок)([1-6])", name
            ):
                numbered = re.match(r"^\d+(?:\.\d+)*\s+", value)
                if numbered:
                    if own:
                        value = value[numbered.end() :]
                    else:
                        warnings.append(
                            f"Блок {index}: проверьте номер "
                            "заголовка"
                        )
                value = "#" * int(match[1]) + " " + value
            elif name == "Structural":
                value = "# " + value
            elif name in {"SourceCode", "Code"}:
                value = "```\n" + value + "\n```"
            elif block.find(f"{{{W}}}pPr/{{{W}}}numPr") is not None:
                value = "- " + value
                warnings.append(
                    f"Блок {index}: список стал маркированным"
                )
            if value:
                lines.extend([value, ""])
            for blip in block.findall(f".//{{{A}}}blip"):
                key = blip.get(f"{{{R}}}embed", "")
                location = posixpath.normpath(
                    "word/" + links.get(key, "")
                )
                if not location.startswith("word/media/"):
                    warnings.append(
                        f"Блок {index}: внешний рисунок пропущен"
                    )
                    continue
                suffix = Path(location).suffix.lower()
                if suffix not in {".png", ".jpg", ".jpeg", ".svg"}:
                    warnings.append(
                        f"Блок {index}: формат {suffix} пропущен"
                    )
                    continue
                media.mkdir(parents=True, exist_ok=True)
                name = (
                    f"image{len(list(media.iterdir())) + 1}{suffix}"
                )
                (media / name).write_bytes(archive.read(location))
                lines.extend([f"![]({media.name}/{name})", ""])
            if block.find(".//{*}oMath") is not None:
                warnings.append(
                    f"Блок {index}: формула Word требует переноса"
                )
            if block.find(f".//{{{W}}}fldChar") is not None:
                warnings.append(
                    f"Блок {index}: динамическое поле стало текстом"
                )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    warnings.append("Колонтитулы и оформление Word не импортируются")
    return warnings
