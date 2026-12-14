from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from .config import Config

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P = "http://schemas.openxmlformats.org/package/2006/relationships"
C = "http://schemas.openxmlformats.org/package/2006/content-types"
ET.register_namespace("w", W)
ET.register_namespace("r", R)


def element(
    parent: ET.Element, tag: str, **attrs: str
) -> ET.Element:
    child = parent.find(f"{{{W}}}{tag}")
    if child is None:
        child = ET.SubElement(parent, f"{{{W}}}{tag}")
    for key, value in attrs.items():
        child.set(f"{{{W}}}{key}", value)
    return child


def xml(root: ET.Element) -> bytes:
    namespace = root.tag.partition("}")[0].removeprefix("{")
    if namespace in {P, C}:
        ET.register_namespace("", namespace)
    result = ET.tostring(
        root, encoding="utf-8", xml_declaration=True
    )
    assert isinstance(result, bytes)
    return result


def cover_xml(config: Config) -> str:
    def para(
        text: str,
        before: int = 0,
        size: int = 24,
        align: str = "center",
    ) -> str:
        return (
            '<w:p><w:pPr><w:jc w:val="' + align + '"/>'
            '<w:ind w:firstLine="0"/><w:spacing w:before="'
            + str(before)
            + '" w:after="0" w:line="280"/>'
            '</w:pPr><w:r><w:rPr><w:sz w:val="'
            + str(size)
            + '"/></w:rPr><w:t xml:space="preserve">'
            + escape(text)
            + "</w:t></w:r></w:p>"
        )

    def fields(values: list[str], widths: list[int]) -> str:
        cells = "".join(
            '<w:tc><w:tcPr><w:tcW w:w="'
            + str(width)
            + '" w:type="dxa"/><w:tcBorders><w:bottom '
            'w:val="single" w:sz="4"/></w:tcBorders></w:tcPr>'
            + para(value)
            + "</w:tc>"
            for value, width in zip(values, widths, strict=True)
        )
        return "<w:tbl><w:tr>" + cells + "</w:tr></w:tbl>"

    return "".join(
        [
            para("ГУАП"),
            para("КАФЕДРА № " + config.department, 480),
            para("ОТЧЕТ", 1200, align="left"),
            para("ЗАЩИЩЕН С ОЦЕНКОЙ", align="left"),
            para("ПРЕПОДАВАТЕЛЬ", 120, align="left"),
            fields(
                [config.teacher_position, "", config.teacher],
                [3260, 2835, 3028],
            ),
            para(config.work, 960, 28),
            para(config.title.upper(), 720, 28),
            para("по курсу: " + config.course.upper(), 840),
            para("РАБОТУ ВЫПОЛНИЛ", 2540, align="left"),
            fields(
                ["СТУДЕНТ гр. №", config.group, "", config.author],
                [2167, 1732, 2639, 2629],
            ),
            para(config.city + " " + config.year, 3400),
            '<w:p><w:r><w:br w:type="page"/></w:r></w:p>',
        ]
    )


def font(run: ET.Element, name: str, size: str) -> None:
    fonts = element(run, "rFonts")
    fonts.attrib.clear()
    for key in ["ascii", "hAnsi", "cs"]:
        fonts.set(f"{{{W}}}{key}", name)
    element(run, "sz", val=size)


def place_contents(document: ET.Element, config: Config) -> None:
    body = document.find(f"{{{W}}}body")
    assert body is not None
    contents = body.find(f"{{{W}}}sdt")
    if contents is None:
        return
    for text in contents.findall(f".//{{{W}}}t"):
        if text.text == "Table of Contents":
            text.text = "СОДЕРЖАНИЕ"
    if not config.cover:
        return
    body.remove(contents)
    for index, node in enumerate(body):
        if any(
            br.get(f"{{{W}}}type") == "page"
            for br in node.findall(f".//{{{W}}}br")
        ):
            body.insert(index + 1, contents)
            return


def style_document(path: Path, config: Config) -> None:
    with ZipFile(path) as archive:
        files = {
            name: archive.read(name) for name in archive.namelist()
        }
    styles = ET.fromstring(files["word/styles.xml"])
    defaults = element(styles, "docDefaults")
    run = element(element(defaults, "rPrDefault"), "rPr")
    font(run, "Times New Roman", "24")
    for style in styles.findall(f"{{{W}}}style"):
        name = style.get(f"{{{W}}}styleId", "")
        para = element(style, "pPr")
        run = element(style, "rPr")
        mono = name in {
            "SourceCode",
            "VerbatimChar",
        } or name.endswith("Tok")
        font(
            run,
            "DejaVu Sans Mono" if mono else "Times New Roman",
            "20" if mono else "24",
        )
        if not mono:
            color = element(run, "color")
            color.attrib.clear()
            color.set(f"{{{W}}}val", "000000")
        element(para, "spacing", line="360", lineRule="auto")
        element(para, "jc", val="both")
        element(para, "ind", firstLine="709", left="0", right="0")
        if name.startswith("Heading"):
            element(run, "b")
            element(para, "keepNext")
            if name == "Heading1" and config.chapter_break:
                element(para, "pageBreakBefore")
        if mono:
            element(para, "jc", val="left")
            element(para, "ind", firstLine="0")
            element(para, "spacing", line="240", lineRule="auto")
        if name == "Title":
            element(para, "jc", val="center")
            element(para, "ind", firstLine="0")
        if name == "TOCHeading":
            element(para, "jc", val="center")
            element(para, "ind", firstLine="0")
            element(run, "b")
        if name == "Structural":
            element(para, "jc", val="center")
            element(para, "ind", firstLine="0")
            element(para, "outlineLvl", val="0")
            element(run, "b")
            if config.chapter_break:
                element(para, "pageBreakBefore")
    for align in ["left", "center", "right"]:
        existing = styles.find(
            f"{{{W}}}style[@{{{W}}}styleId='Caption{align.title()}']"
        )
        if existing is not None:
            styles.remove(existing)
        style = ET.SubElement(
            styles,
            f"{{{W}}}style",
            {
                f"{{{W}}}type": "paragraph",
                f"{{{W}}}styleId": "Caption" + align.title(),
            },
        )
        element(style, "name", val="Caption" + align.title())
        para = element(style, "pPr")
        element(para, "jc", val=align)
        element(para, "ind", firstLine="0")
        element(para, "spacing", line="240", lineRule="auto")
    document = ET.fromstring(files["word/document.xml"])
    place_contents(document, config)
    for item in document.iter():
        for key in list(item.attrib):
            if key.endswith("}Ignorable"):
                del item.attrib[key]
    for para in document.findall(f".//{{{W}}}tbl//{{{W}}}p"):
        props = element(para, "pPr")
        element(props, "ind", firstLine="0", left="0", right="0")
    for para in document.findall(f".//{{{W}}}p"):
        if para.find(f".//{{{W}}}drawing") is not None:
            props = element(para, "pPr")
            element(props, "ind", firstLine="0")
            element(props, "jc", val="center")
    section = document.find(f".//{{{W}}}sectPr")
    assert section is not None
    element(section, "pgSz", w="11906", h="16838")
    element(
        section,
        "pgMar",
        top="1134",
        bottom="1134",
        left="1701",
        right="850",
        footer="567",
        header="567",
    )
    element(section, "footerReference", type="default").set(
        f"{{{R}}}id", "formatterFooter"
    )
    if config.cover:
        element(section, "titlePg")
    footer = ET.Element(f"{{{W}}}ftr")
    para = ET.SubElement(footer, f"{{{W}}}p")
    element(element(para, "pPr"), "jc", val="center")
    field = ET.SubElement(
        para,
        f"{{{W}}}fldSimple",
        {
            f"{{{W}}}instr": "PAGE",
        },
    )
    element(element(field, "r"), "t").text = "1"
    rels = ET.fromstring(files["word/_rels/document.xml.rels"])
    ET.SubElement(
        rels,
        f"{{{P}}}Relationship",
        {
            "Id": "formatterFooter",
            "Type": R + "/footer",
            "Target": "formatter-footer.xml",
        },
    )
    types = ET.fromstring(files["[Content_Types].xml"])
    ET.SubElement(
        types,
        f"{{{C}}}Override",
        {
            "PartName": "/word/formatter-footer.xml",
            "ContentType": "application/vnd.openxmlformats-"
            "officedocument."
            "wordprocessingml.footer+xml",
        },
    )
    files["word/document.xml"] = xml(document)
    files["word/styles.xml"] = xml(styles)
    files["word/_rels/document.xml.rels"] = xml(rels)
    files["word/formatter-footer.xml"] = xml(footer)
    files["[Content_Types].xml"] = xml(types)
    settings = ET.fromstring(files["word/settings.xml"])
    element(settings, "updateFields", val="true")
    files["word/settings.xml"] = xml(settings)
    app = ET.fromstring(files["docProps/app.xml"])
    application = app.find(".//{*}Application")
    if application is not None:
        application.text = "Учебный форматтер 1"
    files["docProps/app.xml"] = xml(app)
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
