from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from .model import Document, FormatError


def run(args: list[str], data: str | None = None) -> str:
    if shutil.which(args[0]) is None:
        raise FormatError(f"Не найдена программа: {args[0]}")
    result = subprocess.run(
        args,
        input=data,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise FormatError(result.stderr.strip() or "Ошибка сборки")
    return result.stdout


def compile_pdf(source: Path, target: Path) -> None:
    run(
        [
            "typst",
            "compile",
            "--root",
            str(source.parent),
            str(source),
            str(target),
        ]
    )


def prepare_assets(
    document: Document, folder: Path
) -> dict[str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    assets: dict[str, str] = {}
    for block in document.walk():
        if block.kind != "figure":
            continue
        source = Path(block.attrs["path"])
        data = source.read_bytes()
        name = hashlib.sha256(data).hexdigest()[:16] + source.suffix
        target = folder / name
        target.write_bytes(data)
        assets[str(source)] = str(target.relative_to(folder.parent))
    return assets


def render_png(source: Path, content: str) -> Path:
    source.write_text(
        "#set page(width: auto, height: auto, margin: 8pt)\n"
        '#set text(font: "Times New Roman", size: 18pt)\n' + content,
        encoding="utf-8",
    )
    target = source.with_suffix(".png")
    run(
        [
            "typst",
            "compile",
            "--root",
            str(source.parent),
            "--ppi",
            "180",
            str(source),
            str(target),
        ]
    )
    return target
