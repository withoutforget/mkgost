from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .model import FormatError


@dataclass
class Caption:
    position: str = "bottom"
    align: str = "center"
    separator: str = " — "


@dataclass
class Config:
    title: str = ""
    author: str = ""
    group: str = ""
    course: str = ""
    teacher: str = ""
    teacher_position: str = ""
    department: str = ""
    city: str = ""
    year: str = ""
    work: str = "ОТЧЁТ ОБ УЧЕБНОЙ РАБОТЕ"
    cover: bool = True
    contents: bool = True
    chapter_break: bool = True
    captions: dict[str, Caption] = field(
        default_factory=lambda: {
            "figure": Caption(),
            "table": Caption("top", "left"),
            "code": Caption("top", "left"),
        }
    )

    def caption(self, kind: str, attrs: dict[str, str]) -> Caption:
        base = self.captions[kind]
        result = Caption(
            attrs.get("position", base.position),
            attrs.get("align", base.align),
            base.separator,
        )
        if result.position not in {"top", "bottom", "left", "right"}:
            raise FormatError(
                "Положение подписи: top/bottom/left/right"
            )
        if result.align not in {"left", "center", "right"}:
            raise FormatError(
                "Выравнивание подписи: left/center/right"
            )
        return result


def section(data: dict[str, object], key: str) -> dict[str, object]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise FormatError(f"{key}: ожидалась таблица TOML")
    return {str(k): v for k, v in value.items()}


def load(path: Path) -> Config:
    raw: dict[str, object] = tomllib.loads(path.read_text("utf-8"))
    if set(raw) - {"document", "layout", "captions"}:
        raise FormatError("Неизвестный раздел настроек")
    result = Config()
    document = section(raw, "document")
    allowed = {
        "title",
        "author",
        "group",
        "course",
        "teacher",
        "teacher_position",
        "department",
        "city",
        "year",
        "work",
    }
    for key, value in document.items():
        if key not in allowed or not isinstance(value, str):
            raise FormatError(f"Недопустимый реквизит: {key}")
        setattr(result, key, value)
    for key, value in section(raw, "layout").items():
        if key not in {"cover", "contents", "chapter_break"}:
            raise FormatError(f"Неизвестная настройка: {key}")
        if not isinstance(value, bool):
            raise FormatError(f"{key}: ожидалось true/false")
        setattr(result, key, value)
    for kind, value in section(raw, "captions").items():
        if kind not in result.captions or not isinstance(
            value, dict
        ):
            raise FormatError(f"Неизвестный тип подписи: {kind}")
        attrs: dict[str, str] = {}
        for key, text in value.items():
            if key not in {"position", "align", "separator"}:
                raise FormatError(f"Неизвестное свойство: {key}")
            if not isinstance(text, str):
                raise FormatError(f"{key}: ожидалась строка")
            attrs[str(key)] = text
        caption = result.caption(kind, attrs)
        caption.separator = attrs.get("separator", caption.separator)
        result.captions[kind] = caption
    return result
