from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from .config import Config
from .engine import render_png, run
from .model import Block, Document
from .typst import caption_text, quoted
from .wordstyle import cover_xml, style_document

type Node = dict[str, object]


def node(tag: str, content: object = None) -> Node:
    return (
        {"t": tag} if content is None else {"t": tag, "c": content}
    )


def inlines(text: str) -> list[Node]:
    pattern = r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*|\[[^]]+\]\([^)]+\))"
    result: list[Node] = []
    for part in re.split(pattern, text):
        if part.startswith("**") and part.endswith("**"):
            result.append(node("Strong", inlines(part[2:-2])))
        elif part.startswith("`") and part.endswith("`"):
            result.append(node("Code", [["", [], []], part[1:-1]]))
        elif part.startswith("*") and part.endswith("*"):
            result.append(node("Emph", inlines(part[1:-1])))
        elif match := re.fullmatch(r"\[([^]]+)\]\(([^)]+)\)", part):
            result.append(
                node(
                    "Link",
                    [
                        ["", [], []],
                        inlines(match[1]),
                        [match[2], ""],
                    ],
                )
            )
        else:
            for token in re.split(r"(\s+)", part):
                if token:
                    result.append(
                        node("Space")
                        if token.isspace()
                        else node("Str", token)
                    )
    return result


def paragraph(text: str, style: str = "") -> Node:
    result = node("Para", inlines(text))
    if style:
        return node(
            "Div", [["", [], [["custom-style", style]]], [result]]
        )
    return result


def table(
    rows: list[list[list[Node]]],
    header: bool = True,
    widths: list[float] | None = None,
) -> Node:
    attr: list[object] = ["", [], []]

    def row(cells: list[list[Node]]) -> list[object]:
        return [
            attr,
            [
                [attr, node("AlignDefault"), 1, 1, cell]
                for cell in cells
            ],
        ]

    heads = [row(rows[0])] if header else []
    bodies = rows[1:] if header else rows
    columns = (
        [
            [node("AlignDefault"), node("ColWidth", width)]
            for width in widths
        ]
        if widths
        else [
            [node("AlignDefault"), node("ColWidthDefault")]
            for _ in rows[0]
        ]
    )
    return node(
        "Table",
        [
            attr,
            [None, []],
            columns,
            [attr, heads],
            [[attr, 0, [], [row(cells) for cells in bodies]]],
            [attr, []],
        ],
    )


class Exporter:
    def __init__(
        self,
        document: Document,
        config: Config,
        folder: Path,
        assets: dict[str, str],
    ) -> None:
        self.document = document
        self.config = config
        self.folder = folder
        self.assets = assets
        self.math_count = 0

    def image(
        self, path: Path, title: str, width: str = "5.6in"
    ) -> Node:
        if path.suffix.casefold() == ".svg":
            temp = (
                self.folder / "assets" / (path.stem + "-office.typ")
            )
            path = render_png(temp, f"#image({quoted(path.name)})")
        attrs = ["", [], [["width", width]]]
        return node(
            "Para",
            [
                node(
                    "Image",
                    [
                        attrs,
                        inlines(title),
                        [str(path), ""],
                    ],
                )
            ],
        )

    def content(self, block: Block) -> Node:
        kind = block.kind
        if kind == "code":
            return node(
                "CodeBlock",
                [
                    ["", [block.attrs.get("lang", "")], []],
                    block.text,
                ],
            )
        text = self.document.resolve(block.text)
        if kind == "heading":
            if block.attrs.get("unnumbered") == "true":
                return paragraph(text.upper(), "Structural")
            if "appendix" in block.attrs:
                return paragraph(text, "Structural")
            number = block.number + " " if block.number else ""
            return node(
                "Header",
                [
                    block.level,
                    ["", [], []],
                    inlines(number + text),
                ],
            )
        if kind == "math":
            self.math_count += 1
            path = (
                self.folder
                / "assets"
                / f"formula{self.math_count}.typ"
            )
            image = render_png(path, "$ " + block.text + " $")
            pixels = struct.unpack(">I", image.read_bytes()[16:20])[
                0
            ]
            width = str(min(5.6, pixels / 180 * 2 / 3)) + "in"
            return self.image(image, "Формула", width)
        if kind == "figure":
            path = self.folder / self.assets[block.attrs["path"]]
            position = self.config.caption(
                kind, block.attrs
            ).position
            width = (
                "3.8in" if position in {"left", "right"} else "5.6in"
            )
            return self.image(
                path.resolve(), block.attrs.get("caption", ""), width
            )
        if kind == "table":
            return table(
                [
                    [
                        [paragraph(self.document.resolve(cell))]
                        for cell in row
                    ]
                    for row in block.rows
                ]
            )
        if kind == "bullet":
            return node("BulletList", [[paragraph(text)]])
        if kind == "item":
            return node(
                "OrderedList",
                [
                    [1, node("Decimal"), node("Period")],
                    [[paragraph(text)]],
                ],
            )
        return paragraph(text)

    def blocks(self, blocks: list[Block]) -> list[Node]:
        result: list[Node] = []
        ordered = 0
        for block in blocks:
            if block.kind in {"source", "slide"}:
                continue
            if block.kind == "item":
                ordered += 1
                result.append(
                    paragraph(
                        str(ordered)
                        + ". "
                        + self.document.resolve(block.text)
                    )
                )
                continue
            ordered = 0
            content = self.content(block)
            if block.kind not in {"figure", "table", "code"}:
                result.append(content)
                continue
            text = caption_text(block, self.config)
            if not text:
                result.append(content)
                continue
            cap = self.config.caption(block.kind, block.attrs)
            caption = paragraph(
                self.document.resolve(text),
                "Caption" + cap.align.title(),
            )
            if cap.position == "top":
                result.extend([caption, content])
            elif cap.position == "bottom":
                result.extend([content, caption])
            else:
                cells = [[caption], [content]]
                if cap.position == "right":
                    cells.reverse()
                widths = (
                    [0.3, 0.7]
                    if cap.position == "left"
                    else [0.7, 0.3]
                )
                result.append(
                    table([cells], header=False, widths=widths)
                )
        return result

    def export(self, target: Path) -> None:
        blocks: list[Node] = []
        if self.config.cover:
            blocks.append(
                node(
                    "RawBlock",
                    [
                        "openxml",
                        cover_xml(self.config),
                    ],
                )
            )
        blocks.extend(self.blocks(self.document.blocks))
        if self.document.sources:
            blocks.append(
                paragraph(
                    "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "Structural"
                )
            )
            blocks.extend(
                paragraph(f"{b.number}. {b.text}")
                for b in self.document.sources
            )
        version_data: object = json.loads(
            run(
                [
                    "pandoc",
                    "-f",
                    "markdown",
                    "-t",
                    "json",
                ],
                "",
            )
        )
        assert isinstance(version_data, dict)
        ast = {
            "pandoc-api-version": version_data["pandoc-api-version"],
            "meta": {},
            "blocks": blocks,
        }
        args = ["pandoc", "-f", "json", "-o", str(target)]
        if self.config.contents:
            args.append("--toc")
        run(args, json.dumps(ast, ensure_ascii=False))
        style_document(target, self.config)
