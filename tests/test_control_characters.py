"""No tracked text file holds a control character other than a tab, a
newline or a carriage return.

Such a character is invisible in an editor and in a diff, yet it changes
what the code does. Five test assertions once held a backspace (byte
0x08) where the regex word boundary ``\\b`` was meant: a backspace never
appears in the text they searched, so each passed whatever that text
said. Write any other control character as an escape (``"\\x1b"``,
``r"\\b"``).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
#: Every control character but a tab, a newline and a carriage return.
STRAY = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _tracked_files() -> list[Path]:
    """The files git tracks here, or a skip when git or the repository is not there."""
    try:
        listing = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-z"], check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git, or this repository, is not available here")
    return [REPO_ROOT / name for name in listing.decode("utf-8").split("\0") if name]


def _is_text(data: bytes) -> bool:
    """Whether ``data`` reads as UTF-8 text with no NUL byte, as no image or font does."""
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _strays(data: bytes) -> list[str]:
    """Each stray control character in ``data``, as ``line: 0xNN``."""
    found = []
    for match in STRAY.finditer(data):
        line = data.count(b"\n", 0, match.start()) + 1
        found.append(f"{line}: 0x{match.group()[0]:02x}")
    return found


def test_a_stray_control_character_is_found_and_a_tab_or_line_end_is_not():
    assert _strays(b'assert not re.search(r"\x08item\x08", text)\n') == ["1: 0x08", "1: 0x08"]
    assert _strays(b"first\r\nsecond\tcolumn\nthird \x1b[0m\n") == ["3: 0x1b"]
    assert _strays(b'assert not re.search(r"\\bitem\\b", text)\n') == []


def test_no_tracked_text_file_holds_a_stray_control_character():
    found = []
    for path in _tracked_files():
        if not path.is_file():
            # Deleted in the working tree, not yet in the index.
            continue
        data = path.read_bytes()
        if _is_text(data):
            found += [f"{path.relative_to(REPO_ROOT).as_posix()}:{stray}" for stray in _strays(data)]
    assert not found, "write these as escapes:\n" + "\n".join(found)
