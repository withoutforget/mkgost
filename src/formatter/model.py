from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


class FormatError(ValueError):
    pass


@dataclass
class Block:
    kind: str
    text: str = ""
    level: int = 0
    attrs: dict[str, str] = field(default_factory=dict)
    rows: list[list[str]] = field(default_factory=list)
    children: list[Block] = field(default_factory=list)
    number: str = ""
    line: int = 0


@dataclass
class Document:
    path: Path
    blocks: list[Block]
    labels: dict[str, str] = field(default_factory=dict)
    sources: list[Block] = field(default_factory=list)

    def resolve(self, text: str) -> str:
        def replace(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in self.labels:
                raise FormatError(f"Неизвестная ссылка: @{key}")
            return self.labels[key]

        return re.sub(r"@\{([\w:-]+)\}", replace, text)

    def number_blocks(self) -> None:
        counters: dict[str, int] = {}
        levels = [0] * 6
        appendix = ""
        structural = {
            "введение",
            "заключение",
            "список использованных источников",
        }
        self.labels.clear()
        self.sources.clear()
        for block in self.blocks:
            if block.kind == "slide":
                continue
            if block.kind == "heading":
                match = re.fullmatch(
                    r"Приложение\s+([А-ЯA-Z])\.?\s*(.*)", block.text
                )
                if match:
                    appendix = match[1]
                    block.attrs["appendix"] = appendix
                    for kind in ["figure", "table", "code"]:
                        counters[kind] = 0
                elif block.text.casefold() in structural:
                    block.attrs["unnumbered"] = "true"
                elif not block.text.startswith("Приложение"):
                    index = block.level - 1
                    levels[index] += 1
                    levels[index + 1 :] = [0] * (5 - index)
                    if 0 in levels[:index]:
                        raise FormatError(
                            f"Строка {block.line}: Пропущен "
                            "уровень заголовка"
                        )
                    block.number = ".".join(
                        str(n) for n in levels[: index + 1]
                    )
            elif block.kind in {"figure", "table", "code", "source"}:
                counters[block.kind] = (
                    counters.get(block.kind, 0) + 1
                )
                block.number = str(counters[block.kind])
                if appendix and block.kind != "source":
                    block.number = appendix + "." + block.number
                if block.kind == "source":
                    self.sources.append(block)
            key = block.attrs.get("id", "")
            if key:
                if key in self.labels:
                    raise FormatError(
                        f"Строка {block.line}: "
                        f"Повторная метка: {key}"
                    )
                self.labels[key] = block.number
        for block in self.walk():
            try:
                if block.kind not in {"code", "math"}:
                    self.resolve(block.text)
                self.resolve(block.attrs.get("caption", ""))
                for row in block.rows:
                    for cell in row:
                        self.resolve(cell)
            except FormatError as exc:
                raise FormatError(
                    f"Строка {block.line}: {exc}"
                ) from exc

    def walk(self) -> list[Block]:
        return [
            child
            for block in self.blocks
            for child in [block, *block.children]
        ]
