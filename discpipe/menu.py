"""Ask for a number in a terminal, one key at a time, so that Esc can quit."""

import os
import sys
import termios
import tty

ESC = b"\x1b"
END_OF_INPUT = (b"", b"\x04")
ENTER = (b"\r", b"\n")
DELETE = (b"\x7f", b"\x08")


def usable():
    return sys.stdin.isatty() and sys.stdout.isatty()


def choose(question, count):
    """Give a number from 1 to count, or None to quit."""
    fd = sys.stdin.fileno()
    before = termios.tcgetattr(fd)
    print(question, end="", flush=True)
    try:
        tty.setcbreak(fd)
        return _read(fd, count)
    except KeyboardInterrupt:
        return None
    finally:
        # An arrow key sends Esc and two more characters. The flush discards them.
        termios.tcsetattr(fd, termios.TCSAFLUSH, before)
        print()


def _read(fd, count):
    typed = ""
    while True:
        key = os.read(fd, 1)
        if key == ESC or key in END_OF_INPUT:
            return None
        if key in ENTER:
            if not typed:
                return None
            if 1 <= int(typed) <= count:
                return int(typed)
            _erase(len(typed))
            typed = ""
        elif key in DELETE and typed:
            _erase(1)
            typed = typed[:-1]
        elif key in b"0123456789":
            typed += key.decode()
            print(key.decode(), end="", flush=True)


def _erase(length):
    print("\b \b" * length, end="", flush=True)
