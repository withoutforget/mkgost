from __future__ import annotations

import base64
import json
import mimetypes
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ART = ROOT / "artifacts" / "docs"


def command(args: list[str], data: str | None = None) -> str:
    result = subprocess.run(
        args,
        input=data,
        cwd=DOCS,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout


def content(name: str) -> str:
    text = (DOCS / name).read_text(encoding="utf-8")
    return re.sub(r"\A# [^\n]+\n", "", text, count=1)


def convert(text: str, writer: str) -> str:
    args = ["pandoc", "-f", "markdown", "-t", writer]
    if writer == "html5":
        args.extend(["--section-divs", "--no-highlight"])
    return command(args, text)


def data_url(path: Path) -> str:
    kind = mimetypes.guess_type(path.name)[0]
    assert kind is not None, path
    encoded = base64.b64encode(path.read_bytes()).decode()
    return f"data:{kind};base64,{encoded}"


def embed_images(html: str) -> str:
    def replace(match: re.Match[str]) -> str:
        value = match[1]
        if value.startswith(("https:", "http:", "data:")):
            return match[0]
        path = (DOCS / value).resolve()
        assert path.is_relative_to(DOCS), value
        return 'src="' + data_url(path) + '"'

    return re.sub(r'src="([^"]+)"', replace, html)


def fonts() -> str:
    rules: list[str] = []
    for family, name, weight in [
        ("Book Sans", "Inter-Regular.otf", 400),
        ("Book Sans", "Inter-Bold.otf", 700),
        ("Book Mono", "DejaVuSansMono.ttf", 400),
    ]:
        source = data_url(DOCS / "fonts" / name)
        rules.append(
            "@font-face {"
            + f"font-family:'{family}';font-weight:{weight};"
            + f"font-display:swap;src:url('{source}');"
            + "}"
        )
    return "\n".join(rules)


def build_html(spec: str, guide: str) -> None:
    template = (DOCS / "book.html").read_text()
    values = {
        "FONTS": fonts(),
        "CSS": (DOCS / "book.css").read_text(),
        "JS": (DOCS / "book.js").read_text(),
        "SPEC": embed_images(convert(spec, "html5")),
        "GUIDE": embed_images(convert(guide, "html5")),
    }
    for key, value in values.items():
        token = "{{" + key + "}}"
        assert token in template, token
        template = template.replace(token, value)
    template = re.sub(
        r'href="(?:specification|guide)\.md#', 'href="#', template
    )
    (DOCS / "index.html").write_text(template, encoding="utf-8")


def typst_body(markdown: str) -> str:
    body = convert(markdown, "typst")
    return body.replace('image("assets/', 'image("/docs/assets/')


def pdf(name: str, title: str, parts: list[tuple[str, str]]) -> None:
    prelude = (DOCS / "print.typ").read_text()
    body = [
        prelude,
        '#set document(title: "mkgost — ' + title + '")',
        f"#book-cover([{title}], [Язык, настройки и практика])",
        "#outline(title: [Содержание], depth: 2)",
    ]
    for heading, markdown in parts:
        body.extend(
            ["#pagebreak()", "= " + heading, typst_body(markdown)]
        )
    source = ART / (name + ".typ")
    source.write_text("\n\n".join(body), encoding="utf-8")
    command(
        [
            "typst",
            "compile",
            "--root",
            str(ROOT),
            "--font-path",
            str(DOCS / "fonts"),
            str(source),
            str(DOCS / (name + ".pdf")),
        ]
    )


def main() -> None:
    ART.mkdir(parents=True, exist_ok=True)
    spec = content("specification.md")
    guide = content("guide.md")
    build_html(spec, guide)
    pdf("specification", "Спецификация языка", [("Язык 0.1", spec)])
    pdf(
        "handbook",
        "Спецификация и гайдбук",
        [
            ("Часть I. Спецификация языка", spec),
            ("Часть II. Практический гайдбук", guide),
        ],
    )
    stats = {
        "html_bytes": (DOCS / "index.html").stat().st_size,
        "specification_words": len(spec.split()),
        "guide_words": len(guide.split()),
        "source": ["specification.md", "guide.md"],
    }
    (ART / "build.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
