from __future__ import annotations

import contextlib
import io
import sys
import tempfile
from collections.abc import Callable
from functools import partial
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from formatter.__main__ import build
from formatter.__main__ import main as cli
from formatter.checker import check_pdf
from formatter.config import Config, load
from formatter.engine import compile_pdf, run
from formatter.importer import import_docx
from formatter.model import Block, Document, FormatError
from formatter.parser import (
    Parser,
    attributes,
    code_file,
    read,
    table,
)
from formatter.typst import Renderer, inline
from formatter.wordstyle import W


def fails(action: Callable[[], object], message: str) -> None:
    try:
        action()
    except (FormatError, ValueError) as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError("Ожидалась ошибка: " + message)


def parser_blocks(folder: Path) -> None:
    source = "# Раздел\n\nАбзац\nпродолжение\n\n- пункт\n1. номер"
    blocks = Parser(source, folder).parse()
    assert [b.kind for b in blocks] == [
        "heading",
        "paragraph",
        "bullet",
        "item",
    ]
    assert blocks[1].text == "Абзац продолжение"


def parser_fences(folder: Path) -> None:
    blocks = Parser("```py\na=1\n```\n$$\nx^2\n$$", folder).parse()
    assert blocks[0].text == "a=1"
    assert blocks[1].kind == "math"
    for source in ["```\na", "$$\nx", ":::slide title=x\na"]:
        fails(Parser(source, folder).parse, "Не закрыт")


def parser_errors(folder: Path) -> None:
    fails(lambda: attributes("bad x=1"), "Неизвестная директива")
    fails(lambda: attributes("code path=a path=b"), "Неверное")
    fails(lambda: attributes("figure unknown=x"), "Неверное")
    fails(lambda: Parser(":::", folder).parse(), "без начала")
    fails(lambda: table(["| a |", "| b |"], {}), "строка")
    fails(lambda: table(["|a|b|", "|---|---|", "|1|"], {}), "Разное")


def code_inclusion(folder: Path) -> None:
    path = folder / "module.py"
    original = 'x = "@{literal}"\ny = 2\nz = 3\n'
    path.write_text(original)
    assert code_file(folder, {"path": path.name}) == original
    assert (
        code_file(
            folder,
            {
                "path": path.name,
                "start": "2",
                "end": "3",
            },
        )
        == "y = 2\nz = 3\n"
    )
    for attrs, message in [
        ({"path": "missing"}, "не найден"),
        ({"path": path.name, "start": "0"}, "Диапазон"),
        ({"path": path.name, "end": "4"}, "Диапазон"),
        ({"path": path.name, "start": "a"}, "целыми"),
    ]:
        fails(partial(code_file, folder, attrs), message)
    source = folder / "code.md"
    source.write_text(':::code path="module.py" lang="python"')
    assert read(source).blocks[0].text == original
    path.write_text("changed = True\n")
    assert read(source).blocks[0].text == "changed = True\n"


def references(folder: Path) -> None:
    document = Document(
        folder,
        [
            Block("heading", "Введение", 1),
            Block("heading", "Раздел", 1),
            Block("heading", "Часть", 2),
            Block("paragraph", "См. @{fig:a}"),
            Block("figure", attrs={"id": "fig:a"}),
            Block("source", "Источник", attrs={"id": "src:a"}),
        ],
    )
    document.number_blocks()
    assert document.blocks[1].number == "1"
    assert document.blocks[2].number == "1.1"
    assert document.resolve("[@{src:a}]") == "[1]"
    fails(lambda: document.resolve("@{missing}"), "Неизвестная")
    document.blocks.append(Block("figure", attrs={"id": "fig:a"}))
    fails(document.number_blocks, "Повторная")
    document = Document(folder, [Block("heading", "Пропуск", 2)])
    fails(document.number_blocks, "Пропущен")
    document = Document(
        folder,
        [
            Block("code", "a"),
            Block("heading", "Приложение А. Исходный код", 1),
            Block("code", "b", attrs={"id": "appendix:code"}),
        ],
    )
    document.number_blocks()
    assert document.resolve("@{appendix:code}") == "А.1"


def config_profiles(folder: Path) -> None:
    path = folder / "conf.toml"
    path.write_text(
        '[document]\ntitle="Тест"\n'
        '[captions.figure]\nposition="left"\nalign="right"'
    )
    config = load(path)
    assert config.title == "Тест"
    assert config.caption("figure", {}).position == "left"
    assert (
        config.caption("figure", {"position": "top"}).align
        == "right"
    )
    for source in [
        '[captions.figure]\nposition="wrong"',
        '[captions.code]\nalign="wrong"',
        '[layout]\ncover="yes"',
        "[unknown]\na=1",
        '[document]\nfoo="x"',
        "[layout]\nfoo=true",
        '[captions.nope]\nposition="top"',
        '[captions.table]\nfoo="x"',
    ]:
        path.write_text(source)
        fails(lambda: load(path), "")


def title_page(folder: Path) -> None:
    source = folder / "input.md"
    source.write_text("# Введение\n\nПроверка титульного листа.")
    config = folder / "conf.toml"
    config.write_text(
        '[document]\ntitle="Проверка титульника"\n'
        'author="Учебный автор"\ngroup="У-01"\n'
        'city="Учебный город"\nyear="2026"\n'
        "[layout]\ncover=true\ncontents=true"
    )
    outputs = build(source, config, folder / "out", "pdf,docx")
    assert len(outputs) == 3
    text = run(["pdftotext", str(folder / "out/report.pdf"), "-"])
    assert "РАБОТУ ВЫПОЛНИЛ" in text
    assert "Учебный автор" in text
    with ZipFile(folder / "out/report.docx") as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        body = document.find(f"{{{W}}}body")
        assert body is not None
        elements = list(body)
        contents_index = next(
            i
            for i, item in enumerate(elements)
            if item.tag == f"{{{W}}}sdt"
        )
        break_index = next(
            i
            for i, item in enumerate(elements)
            if item.find(f".//{{{W}}}br") is not None
        )
        assert contents_index > break_index
        contents_text = "".join(elements[contents_index].itertext())
        assert "СОДЕРЖАНИЕ" in contents_text
        assert "Table of Contents" not in contents_text
    dest = folder / "native"
    dest.mkdir()
    run(
        [
            "libreoffice",
            "-env:UserInstallation=" + (folder / "profile").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(dest),
            str(folder / "out/report.docx"),
        ]
    )
    first = run(
        [
            "pdftotext",
            "-f",
            "1",
            "-l",
            "1",
            str(dest / "report.pdf"),
            "-",
        ]
    )
    assert "ГУАП" in first and "СОДЕРЖАНИЕ" not in first
    assert "Учебный город 2026" in " ".join(first.split())


def typography(folder: Path) -> None:
    text = inline("Символы # [ ] $ и **жирный**, *курсив*, `код`")
    assert '#strong("жирный")' in text
    assert '#text("Символы # [ ] $ и ")' in text
    assert "#link" in inline("[Сайт](https://example.org)")
    config = Config(cover=False, contents=False)
    document = Document(folder, [Block("paragraph", "#not-code")])
    renderer = Renderer(document, config, {})
    assert '#text("#not-code")' in renderer.report()
    assert "Спасибо за внимание" in renderer.slides()


def integration(folder: Path) -> None:
    sample = (
        Path(__file__).resolve().parent / "fixtures/course-example"
    )
    target = folder / "build"
    outputs = build(
        sample / "input.md",
        sample / "conf.toml",
        target,
        "pdf,docx,pptx,slides-pdf",
    )
    assert len(outputs) == 6
    assert all(path.stat().st_size > 100 for path in outputs)
    assert check_pdf(target / "report.pdf") == []
    bounds = ET.fromstring(
        run(
            [
                "pdftotext",
                "-bbox",
                str(target / "report.pdf"),
                "-",
            ]
        )
    )
    words = bounds.findall(".//{*}word")
    first = next(word for word in words if word.text == "Разметка")
    assert abs(float(first.get("xMin", "0")) - 120.47) < 0.5
    intro = next(word for word in words if word.text == "ВВЕДЕНИЕ")
    middle = (
        float(intro.get("xMin", "0")) + float(intro.get("xMax", "0"))
    ) / 2
    assert abs(middle - 318.9) < 1
    page2 = bounds.findall(".//{*}page")[1]
    heading = next(
        word
        for word in page2.findall(".//{*}word")
        if word.text == "1" and float(word.get("yMin", "999")) < 80
    )
    assert abs(float(heading.get("xMin", "0")) - 120.47) < 0.5
    subsection = next(word for word in words if word.text == "1.1")
    assert abs(float(subsection.get("xMin", "0")) - 120.47) < 0.5
    font_xml = ET.fromstring(
        run(
            [
                "pdftohtml",
                "-xml",
                "-zoom",
                "1",
                "-i",
                "-stdout",
                str(target / "report.pdf"),
            ]
        )
    )
    code_fonts = [
        font
        for font in font_xml.findall(".//fontspec")
        if "DejaVuSansMono" in font.get("family", "")
    ]
    assert code_fonts
    assert all(
        float(font.get("size", "0")) == 10 for font in code_fonts
    )
    fails(
        lambda: build(
            sample / "input.md", sample / "conf.toml", target, "pdf"
        ),
        "пустой",
    )
    fails(
        lambda: build(
            sample / "input.md", sample / "conf.toml", target, "exe"
        ),
        "Форматы",
    )
    with ZipFile(target / "report.docx") as archive:
        assert b"<Types xmlns=" in archive.read(
            "[Content_Types].xml"
        )
        document = ET.fromstring(archive.read("word/document.xml"))
        content = "".join(document.itertext())
        assert "Разметка преобразуется" in content
        assert "def merge(" in content
        assert len(document.findall(f".//{{{W}}}tbl")) == 1
        assert document.find(f".//{{{W}}}pgMar") is not None
        assert "word/formatter-footer.xml" in archive.namelist()
        bibliography = next(
            para
            for para in document.findall(f".//{{{W}}}p")
            if "".join(para.itertext())
            == "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"
        )
        style = bibliography.find(f"{{{W}}}pPr/{{{W}}}pStyle")
        assert style is not None
        assert style.get(f"{{{W}}}val") == "Structural"
        styles = ET.fromstring(archive.read("word/styles.xml"))
        for name, font in [
            ("Heading1", "Times New Roman"),
            ("SourceCode", "DejaVu Sans Mono"),
        ]:
            style = styles.find(
                f"{{{W}}}style[@{{{W}}}styleId='{name}']"
            )
            assert style is not None
            fonts = style.find(f"{{{W}}}rPr/{{{W}}}rFonts")
            assert fonts is not None
            assert fonts.get(f"{{{W}}}ascii") == font
            assert not any(
                key.endswith("Theme") for key in fonts.attrib
            )
        extents = [
            int(item.get("cx", "0"))
            for item in document.findall(".//{*}extent")
        ]
        assert min(extents) < 4 * 914400
    with ZipFile(target / "slides.pptx") as archive:
        assert b"<Types xmlns=" in archive.read(
            "[Content_Types].xml"
        )
        slides = [
            name
            for name in archive.namelist()
            if name.startswith("ppt/slides/slide")
            and name.endswith(".xml")
        ]
        assert len(slides) == 5
        slide = ET.fromstring(archive.read("ppt/slides/slide4.xml"))
        assert slide.find(".//{*}tbl") is not None
        data = slide.find(".//{*}graphicData")
        assert data is not None
        assert data.get("uri", "").endswith("/2006/table")
    imported = folder / "imported.md"
    warnings = import_docx(target / "report.docx", imported)
    assert warnings
    result = read(imported)
    assert any(b.kind == "heading" for b in result.blocks)
    assert any(b.kind == "figure" for b in result.blocks)
    assert any(b.kind == "table" for b in result.blocks)
    assert any(b.kind == "code" for b in result.blocks)
    imported_table = next(
        b for b in result.blocks if b.kind == "table"
    )
    assert imported_table.rows[0] == ["Формат", "Назначение"]
    imported_code = next(
        b for b in result.blocks if b.kind == "code"
    )
    assert (
        imported_code.text.splitlines()
        == (sample / "sample.py").read_text().splitlines()
    )
    assert any(
        b.kind == "heading" and b.text == "Структура документа"
        for b in result.blocks
    )
    assert not any(
        b.kind == "heading" and b.text.startswith("1 ")
        for b in result.blocks
    )
    fails(
        lambda: import_docx(target / "report.docx", imported),
        "уже существует",
    )


def office_readback(folder: Path) -> None:
    sample = (
        Path(__file__).resolve().parent / "fixtures/course-example"
    )
    build(
        sample / "input.md",
        sample / "conf.toml",
        folder / "build",
        "docx,pptx",
    )
    for name in ["report.docx", "slides.pptx"]:
        dest = folder / Path(name).stem
        dest.mkdir()
        profile = (folder / (Path(name).stem + "-profile")).as_uri()
        run(
            [
                "libreoffice",
                "-env:UserInstallation=" + profile,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(dest),
                str(folder / "build" / name),
            ]
        )
        output = dest / (Path(name).stem + ".pdf")
        assert output.is_file(), "Редактор не открыл " + name
        text = run(["pdftotext", str(output), "-"])
        expected = (
            "Форматтер" if name.endswith("pptx") else "Разметка"
        )
        assert expected in text
        assert "DOCX" in text


def caption_layouts(folder: Path) -> None:
    image = folder / "image.svg"
    image.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="80" height="50"><rect width="80" '
        'height="50" fill="blue"/></svg>'
    )
    for position in ["top", "bottom", "left", "right"]:
        source = folder / f"{position}.md"
        source.write_text(
            f':::figure path="image.svg" caption="Подпись" '
            f'position="{position}" align="right"'
        )
        config = folder / "layout.toml"
        config.write_text("[layout]\ncover=false\ncontents=false")
        out = folder / position
        build(source, config, out, "pdf,docx")
        assert "Подпись" in run(
            ["pdftotext", str(out / "report.pdf"), "-"]
        )
        with ZipFile(out / "report.docx") as archive:
            xml = archive.read("word/document.xml")
            assert (b"<w:tbl>" in xml) == (
                position in {"left", "right"}
            )


def checker_rejects(folder: Path) -> None:
    source = folder / "bad.typ"
    source.write_text(
        "#set page(width: 10cm, height: 10cm, margin: 0pt)"
        "\nНеверный шрифт и поля"
    )
    pdf = folder / "bad.pdf"
    compile_pdf(source, pdf)
    assert check_pdf(pdf)
    fails(
        lambda: run(["formatter-command-does-not-exist"]),
        "Не найдена",
    )
    fails(lambda: run(["typst", "compile", "missing.typ"]), "")


def cli_commands(folder: Path) -> None:
    previous = sys.argv
    try:
        sys.argv = [
            "formatter",
            "build",
            str(folder / "missing.md"),
            "--config",
            "missing.toml",
            "--out",
            "unused",
        ]
        with contextlib.redirect_stderr(io.StringIO()):
            assert cli() == 2
        pdf = folder / "valid.pdf"
        source = folder / "valid.typ"
        source.write_text(
            '#set text(font: "Times New Roman")\n'
            "#set page(margin: (left: 3cm, right: 1.5cm,"
            "top: 2cm, bottom: 2cm))\nПроверка"
        )
        compile_pdf(source, pdf)
        sys.argv = ["formatter", "check", str(pdf)]
        with contextlib.redirect_stdout(io.StringIO()):
            assert cli() == 0
        for argv, expected in [
            (["formatter", "--help"], 0),
            (["formatter"], 2),
        ]:
            sys.argv = argv
            output = io.StringIO()
            with (
                contextlib.redirect_stdout(output),
                contextlib.redirect_stderr(output),
            ):
                try:
                    cli()
                except SystemExit as exc:
                    assert exc.code == expected
                else:
                    raise AssertionError("Ожидался выход argparse")
            assert "Запуск:" in output.getvalue() or (
                "Ошибка параметров:" in output.getvalue()
            )
    finally:
        sys.argv = previous


def importer_errors(folder: Path) -> None:
    fails(
        lambda: import_docx(folder / "a.doc", folder / "out.md"),
        "DOCX",
    )
    path = folder / "unsupported.docx"
    body = (
        f'<w:document xmlns:w="{W}"><w:body>'
        "<w:sdt/><w:p><w:r><w:t>Текст</w:t></w:r>"
        '<m:oMath xmlns:m="urn:test"/></w:p>'
        "<w:sectPr/></w:body></w:document>"
    )
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", body)
        archive.writestr("word/_rels/document.xml.rels", "<rels/>")
    warnings = import_docx(path, folder / "unsupported.md")
    assert any("sdt" in warning for warning in warnings)
    assert any("формула" in warning for warning in warnings)


def diagnostics(folder: Path) -> None:
    source = folder / "broken.md"
    source.write_text('# Заголовок\n\n:::code path="missing.py"')
    try:
        read(source)
    except FormatError as exc:
        assert "broken.md" in str(exc)
        assert "строка 3" in str(exc)
    else:
        raise AssertionError("Ожидалась ошибка с номером строки")
    broken = folder / "broken.docx"
    broken.write_bytes(b"not a zip")
    fails(
        lambda: import_docx(broken, folder / "out.md"),
        "Повреждённый",
    )
    with ZipFile(broken, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "<invalid")
    fails(
        lambda: import_docx(broken, folder / "out.md"),
        "Повреждённый",
    )
    nested = Parser(
        ':::slide title="Таблица"\n:::table caption="Пример"\n'
        "| A | B |\n| --- | --- |\n| 1 | 2 |\n:::\n:::",
        folder,
    ).parse()
    assert nested[0].children[0].rows[1] == ["1", "2"]


def presentation_lists(folder: Path) -> None:
    source = folder / "input.md"
    source.write_text(
        ':::slide title="Шаги"\n1. Первый шаг.\n2. Второй шаг.\n:::'
    )
    config = folder / "conf.toml"
    config.write_text("[layout]\ncover=false\ncontents=false")
    build(source, config, folder / "out", "pptx")
    with ZipFile(folder / "out/slides.pptx") as archive:
        root = ET.fromstring(archive.read("ppt/slides/slide2.xml"))
        texts = [item.text for item in root.findall(".//{*}t")]
        assert "1. Первый шаг." in texts
        assert "2. Второй шаг." in texts
    image = folder / "image.svg"
    image.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="30" height="30"><circle cx="15" '
        'cy="15" r="10"/></svg>'
    )
    source.write_text(
        ':::slide title="Много рисунков"\n'
        + (':::figure path="image.svg" caption="Подпись"\n') * 9
        + ":::"
    )
    fails(
        lambda: build(source, config, folder / "overloaded", "pptx"),
        "слишком много объектов",
    )


def word_code_tabs(folder: Path) -> None:
    path = folder / "code.docx"
    body = (
        f'<w:document xmlns:w="{W}"><w:body><w:p>'
        '<w:pPr><w:pStyle w:val="SourceCode"/></w:pPr>'
        "<w:r><w:t>if True:</w:t><w:br/><w:tab/>"
        "<w:t>print(1)</w:t></w:r></w:p></w:body></w:document>"
    )
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", body)
        archive.writestr("word/_rels/document.xml.rels", "<rels/>")
    target = folder / "code.md"
    import_docx(path, target)
    code = read(target).blocks[0]
    assert code.text == "if True:\n\tprint(1)"


def main() -> None:
    checks = [
        parser_blocks,
        parser_fences,
        parser_errors,
        code_inclusion,
        references,
        config_profiles,
        title_page,
        typography,
        integration,
        office_readback,
        caption_layouts,
        checker_rejects,
        cli_commands,
        importer_errors,
        diagnostics,
        presentation_lists,
        word_code_tabs,
    ]
    with tempfile.TemporaryDirectory() as temporary:
        for i, check in enumerate(checks):
            folder = Path(temporary) / str(i)
            folder.mkdir()
            check(folder)
            print(f"Пройдено: {check.__name__}")
    print(f"Форматтер: пройдено {len(checks)} из {len(checks)}")


if __name__ == "__main__":
    main()
