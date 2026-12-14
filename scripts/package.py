from __future__ import annotations

import hashlib
import stat
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def files() -> list[Path]:
    result = [ROOT / "README.md", ROOT / "pyproject.toml"]
    for folder in ["src", "scripts", "tests", "examples", "docs"]:
        result.extend(
            path
            for path in (ROOT / folder).rglob("*")
            if path.is_file()
            and "__pycache__" not in path.parts
            and not path.name.endswith(".pyc")
        )
    return sorted(result)


def main() -> None:
    data: dict[str, object] = tomllib.loads(
        (ROOT / "pyproject.toml").read_text()
    )
    project = data["project"]
    assert isinstance(project, dict)
    version: object = project["version"]
    assert isinstance(version, str)
    target = ROOT / "dist" / f"mkgost-{version}.zip"
    target.parent.mkdir(exist_ok=True)
    checksums: list[str] = []
    with zipfile.ZipFile(
        target, "w", zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in files():
            assert not path.is_symlink(), path
            name = "mkgost/" + str(path.relative_to(ROOT))
            info = zipfile.ZipInfo(name, (2026, 12, 14, 0, 0, 0))
            mode = stat.S_IFREG | stat.S_IMODE(path.stat().st_mode)
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            payload = path.read_bytes()
            archive.writestr(info, payload)
            digest = hashlib.sha256(payload).hexdigest()
            checksums.append(digest + "  " + name)
        info = zipfile.ZipInfo(
            "CHECKSUMS.sha256", (2026, 12, 14, 0, 0, 0)
        )
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, "\n".join(checksums) + "\n")
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
    print(target)
    print(f"Файлов: {len(checksums)}, байт: {target.stat().st_size}")


if __name__ == "__main__":
    main()
