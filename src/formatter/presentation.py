from __future__ import annotations

import hashlib
import re
import struct
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from .config import Config
from .engine import render_png, run
from .model import Block, Document, FormatError
from .typst import caption_text, quoted
from .wordstyle import xml

A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
UNIT = 914400


def child(parent: ET.Element, tag: str, **attrs: str) -> ET.Element:
    prefix, name = tag.split(":")
    namespace = {"a": A, "p": P}[prefix]
    return ET.SubElement(parent, f"{{{namespace}}}{name}", attrs)


def transform(
    parent: ET.Element,
    x: float,
    y: float,
    width: float,
    height: float,
    tag: str = "a:xfrm",
) -> None:
    shape = child(parent, tag)
    child(shape, "a:off", x=str(int(x * UNIT)), y=str(int(y * UNIT)))
    child(
        shape,
        "a:ext",
        cx=str(int(width * UNIT)),
        cy=str(int(height * UNIT)),
    )


def text_body(
    parent: ET.Element,
    text: str,
    size: int,
    align: str = "left",
    tag: str = "p:txBody",
) -> None:
    body = child(parent, tag)
    child(child(body, "a:bodyPr", wrap="square"), "a:noAutofit")
    child(body, "a:lstStyle")
    for line in text.splitlines() or [""]:
        para = child(body, "a:p")
        child(
            para,
            "a:pPr",
            algn={
                "left": "l",
                "center": "ctr",
                "right": "r",
            }[align],
        )
        run = child(para, "a:r")
        props = child(run, "a:rPr", lang="ru-RU", sz=str(size * 100))
        child(props, "a:latin", typeface="Arial")
        child(props, "a:ea", typeface="Arial")
        child(run, "a:t").text = line
        child(para, "a:endParaRPr", lang="ru-RU", sz=str(size * 100))


class Slide:
    def __init__(self) -> None:
        self.root = ET.Element(f"{{{P}}}sld", {"showMasterSp": "0"})
        self.tree = child(child(self.root, "p:cSld"), "p:spTree")
        group = child(self.tree, "p:nvGrpSpPr")
        child(group, "p:cNvPr", id="1", name="")
        child(group, "p:cNvGrpSpPr")
        child(group, "p:nvPr")
        child(self.tree, "p:grpSpPr")
        self.rels = ET.Element(f"{{{REL}}}Relationships")
        ET.SubElement(
            self.rels,
            f"{{{REL}}}Relationship",
            {
                "Id": "layout",
                "Type": R + "/slideLayout",
                "Target": "../slideLayouts/slideLayout1.xml",
            },
        )
        self.count = 1
        self.media: dict[str, bytes] = {}

    def identity(self, parent: ET.Element, tag: str) -> None:
        self.count += 1
        props = child(parent, "p:nv" + tag + "Pr")
        child(
            props,
            "p:cNvPr",
            id=str(self.count),
            name="Элемент " + str(self.count),
        )
        child(props, "p:cNv" + tag + "Pr")
        child(props, "p:nvPr")

    def text(
        self,
        text: str,
        x: float,
        y: float,
        width: float,
        height: float,
        size: int = 28,
        align: str = "left",
    ) -> None:
        columns = max(1, int(width * 72 / (size * 0.5)))
        lines = sum(
            max(1, (len(line) + columns - 1) // columns)
            for line in text.splitlines()
        )
        if lines * size * 1.1 / 72 > height + 0.15:
            raise FormatError("Текст не помещается на слайде")
        shape = child(self.tree, "p:sp")
        self.identity(shape, "Sp")
        props = child(shape, "p:spPr")
        transform(props, x, y, width, height)
        child(child(props, "a:prstGeom", prst="rect"), "a:avLst")
        child(props, "a:noFill")
        child(child(props, "a:ln"), "a:noFill")
        text_body(shape, text, size, align)

    def picture(
        self,
        path: Path,
        x: float,
        y: float,
        width: float,
        height: float,
    ) -> None:
        data = path.read_bytes()
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise FormatError(
                "Для слайда изображение должно быть PNG"
            )
        pixels_w, pixels_h = struct.unpack(">II", data[16:24])
        scale = min(width / pixels_w, height / pixels_h)
        actual_w, actual_h = pixels_w * scale, pixels_h * scale
        name = hashlib.sha256(data).hexdigest()[:16] + ".png"
        self.media[name] = data
        identity = "image" + str(self.count + 1)
        ET.SubElement(
            self.rels,
            f"{{{REL}}}Relationship",
            {
                "Id": identity,
                "Type": R + "/image",
                "Target": "../media/" + name,
            },
        )
        picture = child(self.tree, "p:pic")
        self.identity(picture, "Pic")
        fill = child(picture, "p:blipFill")
        child(fill, "a:blip").set(f"{{{R}}}embed", identity)
        child(child(fill, "a:stretch"), "a:fillRect")
        props = child(picture, "p:spPr")
        transform(
            props,
            x + (width - actual_w) / 2,
            y + (height - actual_h) / 2,
            actual_w,
            actual_h,
        )
        child(child(props, "a:prstGeom", prst="rect"), "a:avLst")

    def table(
        self,
        rows: list[list[str]],
        x: float,
        y: float,
        width: float,
        height: float,
    ) -> None:
        columns = max(1, int(width / len(rows[0]) * 72 / 14))
        heights = [
            max(
                0.65,
                max((len(c) + columns - 1) // columns for c in row)
                * 0.49
                + 0.1,
            )
            for row in rows
        ]
        if sum(heights) > height:
            raise FormatError("Таблица не помещается на слайде")
        height = sum(heights)
        frame = child(self.tree, "p:graphicFrame")
        self.identity(frame, "GraphicFrame")
        transform(frame, x, y, width, height, "p:xfrm")
        graphic = child(frame, "a:graphic")
        data = child(
            graphic,
            "a:graphicData",
            uri=A.removesuffix("/main") + "/table",
        )
        table = child(data, "a:tbl")
        child(table, "a:tblPr", firstRow="1", bandRow="1")
        grid = child(table, "a:tblGrid")
        for _ in rows[0]:
            child(
                grid,
                "a:gridCol",
                w=str(int(width * UNIT / len(rows[0]))),
            )
        for row, row_height in zip(rows, heights, strict=True):
            cells = child(
                table, "a:tr", h=str(int(row_height * UNIT))
            )
            for value in row:
                cell = child(cells, "a:tc")
                text_body(cell, value, 28, tag="a:txBody")
                child(cell, "a:tcPr")


def clean(text: str) -> str:
    return re.sub(r"[*`]", "", text)


def create_slide(
    block: Block,
    index: int,
    document: Document,
    config: Config,
    target: Path,
    assets: dict[str, str],
) -> Slide:
    slide = Slide()
    slide.text(document.resolve(block.text), 0.6, 0.4, 12.1, 1, 32)
    slide.text(str(index), 12, 7, 0.7, 0.4, 14, "right")
    visuals = [
        b
        for b in block.children
        if b.kind
        in {
            "figure",
            "table",
            "code",
            "math",
        }
    ]
    texts: list[str] = []
    item_number = 0
    for item in block.children:
        if item in visuals:
            continue
        if item.kind == "item":
            item_number += 1
            prefix = str(item_number) + ". "
        else:
            item_number = 0
            prefix = "• " if item.kind == "bullet" else ""
        texts.append(prefix + clean(document.resolve(item.text)))
    lines = sum(max(1, (len(t) + 62) // 63) for t in texts)
    text_height = lines * 0.5
    if text_height > 5 or (visuals and text_height > 2.5):
        raise FormatError(f"Слайд {index}: сократите текст")
    if texts:
        slide.text("\n".join(texts), 0.6, 1.5, 12.1, text_height)
    height = (5 - text_height) / max(len(visuals), 1)
    for number, visual in enumerate(visuals):
        x, y = 0.6, 1.6 + text_height + number * height
        width, available = 12.1, height - 0.15
        title = caption_text(visual, config)
        if title:
            caption = config.caption(visual.kind, visual.attrs)
            title = document.resolve(title)
            if caption.position in {"top", "bottom"}:
                cap_y = (
                    y
                    if caption.position == "top"
                    else y + available - 0.6
                )
                slide.text(
                    title,
                    x,
                    cap_y,
                    width,
                    0.6,
                    align=caption.align,
                )
                if caption.position == "top":
                    y += 0.7
                available -= 0.7
            else:
                cap_x = (
                    x
                    if caption.position == "left"
                    else x + width * 0.7
                )
                slide.text(
                    title,
                    cap_x,
                    y,
                    width * 0.3,
                    available,
                    align=caption.align,
                )
                if caption.position == "left":
                    x += width * 0.3
                width *= 0.7
        if available <= 0.3:
            raise FormatError(
                f"Слайд {index}: слишком много объектов"
            )
        if visual.kind == "table":
            rows = [
                [document.resolve(c) for c in r] for r in visual.rows
            ]
            slide.table(
                rows,
                x,
                y,
                width,
                min(available, len(rows) * 0.65),
            )
        else:
            if visual.kind == "figure":
                path = target.parent / assets[visual.attrs["path"]]
                content = f"#image({quoted(path.name)})"
            elif visual.kind == "math":
                content = "$ " + visual.text + " $"
            else:
                content = (
                    "#raw(" + quoted(visual.text) + ", block: true)"
                )
            source = (
                target.parent
                / "assets"
                / f"slide{index}-{number}.typ"
            )
            path = render_png(source, content)
            slide.picture(path, x, y, width, available)
    return slide


def export(
    document: Document,
    config: Config,
    target: Path,
    assets: dict[str, str],
) -> None:
    run(["pandoc", "-f", "markdown", "-o", str(target)], "# Основа")
    with ZipFile(target) as archive:
        files = {
            name: archive.read(name) for name in archive.namelist()
        }
    slides: list[Slide] = []
    blocks = [
        Block(
            "slide",
            config.title,
            children=[
                Block(
                    "paragraph", config.author + " · " + config.group
                ),
            ],
        )
    ] + [b for b in document.blocks if b.kind == "slide"]
    blocks.append(Block("slide", "Спасибо за внимание"))
    for index, block in enumerate(blocks, 1):
        slides.append(
            create_slide(
                block, index, document, config, target, assets
            )
        )
    presentation = ET.fromstring(files["ppt/presentation.xml"])
    ids = presentation.find(f"{{{P}}}sldIdLst")
    assert ids is not None
    ids.clear()
    size = presentation.find(f"{{{P}}}sldSz")
    assert size is not None
    size.set("cx", str(int(13.333333 * UNIT)))
    size.set("cy", str(int(7.5 * UNIT)))
    rels = ET.fromstring(files["ppt/_rels/presentation.xml.rels"])
    for rel in list(rels):
        if rel.get("Type", "").endswith("/slide"):
            rels.remove(rel)
    types = ET.fromstring(files["[Content_Types].xml"])
    for item in list(types):
        if item.get("PartName", "").startswith("/ppt/slides/slide"):
            types.remove(item)
    for name in list(files):
        if name.startswith("ppt/slides/"):
            del files[name]
    for index, slide in enumerate(slides, 1):
        identity = "formatterSlide" + str(index)
        ET.SubElement(
            ids,
            f"{{{P}}}sldId",
            {
                "id": str(255 + index),
                f"{{{R}}}id": identity,
            },
        )
        ET.SubElement(
            rels,
            f"{{{REL}}}Relationship",
            {
                "Id": identity,
                "Type": R + "/slide",
                "Target": f"slides/slide{index}.xml",
            },
        )
        ET.SubElement(
            types,
            f"{{{CT}}}Override",
            {
                "PartName": f"/ppt/slides/slide{index}.xml",
                "ContentType": "application/vnd.openxmlformats-"
                "officedocument."
                "presentationml.slide+xml",
            },
        )
        files[f"ppt/slides/slide{index}.xml"] = xml(slide.root)
        files[f"ppt/slides/_rels/slide{index}.xml.rels"] = xml(
            slide.rels
        )
        for name, data in slide.media.items():
            files["ppt/media/" + name] = data
    if not any(t.get("Extension") == "png" for t in types):
        ET.SubElement(
            types,
            f"{{{CT}}}Default",
            {
                "Extension": "png",
                "ContentType": "image/png",
            },
        )
    files["ppt/presentation.xml"] = xml(presentation)
    files["ppt/_rels/presentation.xml.rels"] = xml(rels)
    files["[Content_Types].xml"] = xml(types)
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
