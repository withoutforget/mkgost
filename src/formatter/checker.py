from __future__ import annotations

import re
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .engine import run


def check_pdf(path: Path, cover: bool = False) -> list[str]:
    errors: list[str] = []
    info = run(["pdfinfo", str(path)])
    match = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    if match is None or abs(float(match[1]) - 595.28) > 1:
        errors.append("Формат страницы отличается от A4")
    elif abs(float(match[2]) - 841.89) > 1:
        errors.append("Высота страницы отличается от A4")
    fonts = run(["pdffonts", str(path)])
    if "TimesNewRoman" not in fonts:
        errors.append("Не найден встроенный Times New Roman")
    with tempfile.TemporaryDirectory() as temp:
        xml = Path(temp) / "bounds.xml"
        run(["pdftotext", "-bbox", str(path), str(xml)])
        root = ET.parse(xml).getroot()
        for number, page in enumerate(root.findall(".//{*}page"), 1):
            for word in page.findall(".//{*}word"):
                left = float(word.get("xMin", "0"))
                right = float(word.get("xMax", "0"))
                top = float(word.get("yMin", "0"))
                bottom = float(word.get("yMax", "0"))
                if top > 790:
                    continue
                right_limit = 568 if cover and number == 1 else 554
                if left < 84 or right > right_limit:
                    errors.append(
                        f"Страница {number}: выход за боковое поле"
                    )
                    break
                if top < 55 or bottom > 787:
                    errors.append(
                        f"Страница {number}: выход за верх/низ"
                    )
                    break
    return errors
