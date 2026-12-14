from __future__ import annotations

import contextlib
import io
import tempfile
from pathlib import Path

from formatter.parser import read
from main import VERSION, init_project, main


def project_creation(folder: Path) -> None:
    target = folder / "проект с пробелами"
    assert init_project(target) == 0
    assert (target / "input.md").is_file()
    assert (target / "conf.toml").is_file()
    assert (target / "code/sample.py").is_file()
    assert (target / "assets/diagram.svg").is_file()
    document = read(target / "input.md")
    assert "tab:formats" in document.labels
    assert any(block.kind == "slide" for block in document.blocks)
    previous = (target / "input.md").read_bytes()
    assert main(["init", str(target)]) == 2
    assert (target / "input.md").read_bytes() == previous
    file_target = folder / "existing.txt"
    file_target.write_text("keep")
    assert main(["init", str(file_target)]) == 2
    assert file_target.read_text() == "keep"
    empty = folder / "empty"
    empty.mkdir()
    assert init_project(empty) == 0


def command_help() -> None:
    for args, expected in [(["--version"], VERSION), ([], "Ошибка")]:
        output = io.StringIO()
        with (
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            try:
                main(args)
            except SystemExit as error:
                assert error.code == (0 if args else 2)
            else:
                raise AssertionError("Ожидался выход argparse")
        assert expected in output.getvalue()
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            main(["build", "--help"])
        except SystemExit as error:
            assert error.code == 0
        else:
            raise AssertionError("Ожидалась справка build")
    assert "--formats" in output.getvalue()
    assert "mkgost build" in output.getvalue()


def run() -> None:
    with tempfile.TemporaryDirectory() as temp:
        project_creation(Path(temp))
    command_help()
    print("Пакет: init, коллизии, пустой каталог, справка — OK")


if __name__ == "__main__":
    run()
