"""The flag table on each command page lists the flags that the command accepts."""

import argparse
import re
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
COMMANDS = sorted(p.name for p in (PROJECT / "bin").glob("disc-*"))
FLAG_ROW = re.compile(r"^\| `(-[\w-]+)( [^`]+)?` \|", re.MULTILINE)


@pytest.fixture
def accepted(script, monkeypatch):
    """Read the flags from the parser that main() builds. True means a flag takes a value."""
    def read(command):
        parsers = []

        def stop(parser, *args):
            parsers.append(parser)
            raise SystemExit

        monkeypatch.setattr(argparse.ArgumentParser, "parse_args", stop)
        with pytest.raises(SystemExit):
            script(command).main()
        return {flag: action.nargs != 0 for action in parsers[0]._actions
                for flag in action.option_strings if action.dest != "help"}
    return read


@pytest.mark.parametrize("command", COMMANDS)
def test_the_flag_table_matches_the_command(accepted, command):
    page = (PROJECT / "docs" / f"{command}.md").read_text(encoding="utf-8")
    documented = {flag: bool(value) for flag, value in FLAG_ROW.findall(page)}

    assert documented == accepted(command)
