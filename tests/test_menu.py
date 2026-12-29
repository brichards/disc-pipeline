"""A key in the disc-status prompt must not start a command that nobody chose."""

import os
import pty
import termios
import threading
import time

import pytest

from discpipe import menu


@pytest.fixture
def press(monkeypatch):
    """Send keys to a real terminal once the prompt reads single keys."""
    keyboard, terminal = pty.openpty()
    stdin = os.fdopen(terminal, "r", closefd=False)
    monkeypatch.setattr("sys.stdin", stdin)

    def send(keys):
        for _ in range(500):
            if not termios.tcgetattr(terminal)[3] & termios.ICANON:
                break
            time.sleep(0.01)
        os.write(keyboard, keys)

    def run(keys, count=12):
        thread = threading.Thread(target=send, args=(keys,))
        thread.start()
        try:
            return menu.choose("? ", count)
        finally:
            thread.join()
            assert termios.tcgetattr(terminal)[3] & termios.ICANON
    yield run
    os.close(keyboard)
    os.close(terminal)


@pytest.mark.parametrize("keys, choice", [
    (b"2\n", 2), (b"12\r", 12), (b"13\n2\n", 2), (b"0\n\n", None),
    (b"13\x7f\n", 1), (b"x3\n", 3),
    (b"\n", None), (b"\x1b", None), (b"1\x1b", None), (b"\x1b[A", None), (b"\x04", None),
])
def test_the_keys_of_the_prompt(press, keys, choice):
    assert press(keys) == choice
