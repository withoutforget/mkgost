from __future__ import annotations

import re
import shlex
from pathlib import Path

from .model import Block, Document, FormatError

DIRECTIVES = {"code", "figure", "table", "slide", "source"}
ATTRS = {
    "path",
    "lang",
    "caption",
    "id",
    "position",
    "align",
    "start",
    "end",
    "title",
}


def attributes(text: str) -> tuple[str, dict[str, str]]:
    tokens = shlex.split(text)
    kind = tokens.pop(0) if tokens else ""
    if kind not in DIRECTIVES:
        raise FormatError(f"Неизвестная директива: {kind}")
    attrs: dict[str, str] = {}
    for token in tokens:
        key, mark, value = token.partition("=")
        if not mark or key not in ATTRS or key in attrs:
            raise FormatError(f"Неверное свойство: {token}")
        attrs[key] = value
    return kind, attrs


def asset(base: Path, value: str) -> Path:
    path = (base / value).resolve()
    if not value or not path.is_file():
        raise FormatError(f"Файл не найден: {value}")
    return path


def code_file(base: Path, attrs: dict[str, str]) -> str:
    path = asset(base, attrs.get("path", ""))
    text = path.read_text(encoding="utf-8")
    if "start" not in attrs and "end" not in attrs:
        return text
    lines = text.splitlines(keepends=True)
    try:
        start = int(attrs.get("start", "1"))
        end = int(attrs.get("end", str(len(lines))))
    except ValueError as exc:
        raise FormatError("Номера строк должны быть целыми") from exc
    if not 1 <= start <= end <= len(lines):
        raise FormatError("Диапазон строк выходит за границы файла")
    return "".join(lines[start - 1 : end])


def cells(line: str) -> list[str]:
    return [
        part.strip() for part in line.strip().strip("|").split("|")
    ]


def table(lines: list[str], attrs: dict[str, str]) -> Block:
    if len(lines) < 2 or not all(
        re.fullmatch(r":?-{3,}:?", cell) for cell in cells(lines[1])
    ):
        raise FormatError("В таблице нужна строка | --- |")
    rows = [cells(line) for i, line in enumerate(lines) if i != 1]
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise FormatError("Разное число ячеек в строках таблицы")
    return Block("table", attrs=attrs, rows=rows)


class Parser:
    def __init__(
        self,
        text: str,
        base: Path,
        source: Path | None = None,
        offset: int = 0,
    ) -> None:
        self.lines = text.splitlines()
        self.base = base
        self.index = 0
        self.source = source or base
        self.offset = offset
        self.line = offset + 1

    def fenced(self, close: str) -> list[str]:
        result: list[str] = []
        depth = 0
        literal = ""
        while self.index < len(self.lines):
            line = self.lines[self.index]
            self.index += 1
            stripped = line.strip()
            if close == ":::" and (
                stripped.startswith("```") or stripped == "$$"
            ):
                marker = (
                    "```" if stripped.startswith("```") else "$$"
                )
                if not literal:
                    literal = marker
                elif marker == literal:
                    literal = ""
            if not literal and stripped == close:
                if depth == 0:
                    return result
                depth -= 1
            elif (
                close == ":::"
                and not literal
                and re.match(
                    r"::: ?(?:slide|table|source)(?:\s|$)", stripped
                )
            ):
                depth += 1
            result.append(line)
        raise FormatError(f"Не закрыт блок: {close}")

    def directive(self, line: str) -> Block:
        kind, attrs = attributes(line[3:])
        if kind == "code":
            text = code_file(self.base, attrs)
            return Block(kind, text, attrs=attrs)
        if kind == "figure":
            path = asset(self.base, attrs.get("path", ""))
            attrs["path"] = str(path)
            return Block(kind, attrs=attrs)
        lines = self.fenced(":::")
        if kind == "table":
            return table(lines, attrs)
        if kind == "source":
            return Block(kind, " ".join(lines), attrs=attrs)
        children = Parser(
            "\n".join(lines), self.base, self.source, self.line
        ).parse()
        if any(b.kind in {"slide", "source"} for b in children):
            raise FormatError("Слайды и источники нельзя вкладывать")
        return Block(
            kind,
            attrs.get("title", ""),
            attrs=attrs,
            children=children,
        )

    def parse(self) -> list[Block]:
        try:
            return self.parse_blocks()
        except ValueError as exc:
            raise FormatError(
                f"{self.source}: строка {self.line}: {exc}"
            ) from exc

    def parse_blocks(self) -> list[Block]:
        blocks: list[Block] = []
        while self.index < len(self.lines):
            line = self.lines[self.index].strip()
            self.line = self.index + self.offset + 1
            self.index += 1
            if not line:
                continue
            if line == ":::":
                raise FormatError("Закрывающая директива без начала")
            if line.startswith(":::"):
                blocks.append(self.directive(line))
            elif line.startswith("```"):
                body = "\n".join(self.fenced("```"))
                blocks.append(
                    Block(
                        "code",
                        body,
                        attrs={
                            "lang": line[3:].strip(),
                        },
                    )
                )
            elif line == "$$":
                blocks.append(
                    Block("math", "\n".join(self.fenced("$$")))
                )
            elif match := re.fullmatch(r"(#{1,6})\s+(.+)", line):
                blocks.append(
                    Block("heading", match[2], len(match[1]))
                )
            elif match := re.fullmatch(r"!\[(.*)\]\((.+)\)", line):
                path = asset(self.base, match[2])
                blocks.append(
                    Block(
                        "figure",
                        attrs={
                            "path": str(path),
                            "caption": match[1],
                        },
                    )
                )
            elif line.startswith("|"):
                lines = [line]
                while self.index < len(self.lines):
                    row = self.lines[self.index].strip()
                    if not row.startswith("|"):
                        break
                    lines.append(row)
                    self.index += 1
                blocks.append(table(lines, {}))
            elif match := re.fullmatch(
                r"(?:[-*]|\d+\.)\s+(.+)", line
            ):
                kind = "bullet" if line[0] in "-*" else "item"
                blocks.append(Block(kind, match[1]))
            else:
                lines = [line]
                while self.index < len(self.lines):
                    next_line = self.lines[self.index].strip()
                    if not next_line or re.match(
                        r"(?:#|:::|```|\$\$|\||!\[|[-*] |\d+\. )",
                        next_line,
                    ):
                        break
                    lines.append(next_line)
                    self.index += 1
                blocks.append(Block("paragraph", " ".join(lines)))
            blocks[-1].line = self.line
        return blocks


def read(path: Path) -> Document:
    document = Document(
        path.resolve(),
        Parser(
            path.read_text(encoding="utf-8"),
            path.resolve().parent,
            path.resolve(),
        ).parse(),
    )
    try:
        document.number_blocks()
    except FormatError as exc:
        raise FormatError(f"{path}: {exc}") from exc
    return document
