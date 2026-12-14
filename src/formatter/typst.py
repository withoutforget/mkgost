from __future__ import annotations

import json
import re
from pathlib import Path

from .config import Config
from .model import Block, Document


def quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def inline(text: str) -> str:
    pattern = r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*|\[[^]]+\]\([^)]+\))"
    parts = re.split(pattern, text)
    result: list[str] = []
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            result.append(f"#strong({quoted(part[2:-2])})")
        elif part.startswith("`") and part.endswith("`"):
            result.append(f"#raw({quoted(part[1:-1])})")
        elif part.startswith("*") and part.endswith("*"):
            result.append(f"#emph({quoted(part[1:-1])})")
        elif match := re.fullmatch(r"\[([^]]+)\]\(([^)]+)\)", part):
            result.append(
                f"#link({quoted(match[2])})["
                f"#text({quoted(match[1])})]"
            )
        elif part:
            result.append(f"#text({quoted(part)})")
    return "".join(result)


def caption_text(block: Block, config: Config) -> str:
    names = {
        "figure": "Рисунок",
        "table": "Таблица",
        "code": "Листинг",
    }
    title = block.attrs.get("caption", "")
    if not title:
        return ""
    caption = config.caption(block.kind, block.attrs)
    number = " " + block.number if block.number else ""
    return names[block.kind] + number + caption.separator + title


class Renderer:
    def __init__(
        self,
        document: Document,
        config: Config,
        assets: dict[str, str],
    ) -> None:
        self.document = document
        self.config = config
        self.assets = assets

    def content(self, block: Block) -> str:
        kind = block.kind
        if kind == "code":
            lang = quoted(block.attrs.get("lang", ""))
            return (
                "#block(width: 100%, inset: 8pt, stroke: 0.5pt)["
                '#set text(font: "DejaVu Sans Mono", size: 10pt)\n'
                '#show raw: set text(font: "DejaVu Sans Mono", '
                "size: 10pt)\n"
                "#set par(justify: false, first-line-indent: 0pt, "
                "leading: 0.15em)\n"
                f"#raw({quoted(block.text)}, "
                f"lang: {lang}, block: true)]"
            )
        text = self.document.resolve(block.text)
        if kind == "heading":
            number = block.number + " " if block.number else ""
            title = number + text
            if block.attrs.get("unnumbered") == "true":
                title = title.upper()
                return f"#structural({quoted(title)})"
            if letter := block.attrs.get("appendix"):
                name = re.sub(
                    r"^Приложение\s+[А-ЯA-Z]\.?\s*", "", text
                )
                return (
                    "#structural(["
                    + inline("ПРИЛОЖЕНИЕ " + letter)
                    + "#linebreak()"
                    + inline(name)
                    + "])"
                )
            return f"#heading(level: {block.level})[{inline(title)}]"
        if kind == "math":
            return f"$ {block.text} $"
        if kind == "figure":
            path = self.assets[block.attrs["path"]]
            return f"#image({quoted(path)}, width: 100%)"
        if kind == "table":
            cells = ",\n".join(
                "[" + inline(self.document.resolve(cell)) + "]"
                for row in block.rows
                for cell in row
            )
            return f"#table(columns: {len(block.rows[0])}, {cells})"
        if kind == "bullet":
            return "- " + inline(text)
        if kind == "item":
            return "+ " + inline(text)
        return inline(text)

    def block(self, block: Block) -> str:
        body = self.content(block)
        if block.kind not in {"code", "figure", "table"}:
            return body
        caption = caption_text(block, self.config)
        if not caption:
            return body
        settings = self.config.caption(block.kind, block.attrs)
        text = inline(self.document.resolve(caption))
        return (
            f"#captioned([{body}], [{text}], "
            f'position: "{settings.position}", '
            f"alignment: {settings.align}, "
            f"split: {str(block.kind == 'code').lower()})"
        )

    def report(self) -> str:
        template = Path(__file__).with_name("report.typ").read_text()
        settings = "\n".join(
            [
                "#let chapter-break = "
                + str(self.config.chapter_break).lower(),
                template,
            ]
        )
        body: list[str] = [settings]
        if self.config.cover:
            fields = [
                self.config.work,
                self.config.title,
                self.config.course,
                self.config.author,
                self.config.group,
                self.config.teacher,
                self.config.department,
                self.config.city,
                self.config.year,
                self.config.teacher_position,
            ]
            body.append(
                "#cover(" + ",".join(map(quoted, fields)) + ")"
            )
        if self.config.contents:
            body.append(
                '#structural("СОДЕРЖАНИЕ", outlined: false)\n'
                "#outline(title: none, indent: auto)"
            )
        body.extend(
            self.block(block)
            for block in self.document.blocks
            if block.kind not in {"slide", "source"}
        )
        if self.document.sources:
            body.append(
                '#structural("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")'
            )
            body.extend(
                f"{source.number}. " + inline(source.text)
                for source in self.document.sources
            )
        return "\n\n".join(body) + "\n"

    def slides(self) -> str:
        prelude = Path(__file__).with_name("slides.typ").read_text()
        body = [prelude]
        author = self.config.author + " · " + self.config.group
        body.append(
            f"#slide({quoted(self.config.title)})[{inline(author)}]"
        )
        for block in self.document.blocks:
            if block.kind == "slide":
                content = "\n\n".join(
                    self.block(b) for b in block.children
                )
                body.append(
                    f"#slide({quoted(block.text)})[\n{content}\n]"
                )
        body.append('#slide("Спасибо за внимание")[]')
        return "\n\n".join(body) + "\n"
