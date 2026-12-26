"""File writes that are whole or not at all: a full disk or a killed process never leaves half a file. [stdlib only]"""

from __future__ import annotations

import contextlib
import csv
import errno
import os
import secrets
import shlex
import shutil
import time
from pathlib import Path

DISK_FULL = {errno.ENOSPC, getattr(errno, "EDQUOT", errno.ENOSPC)}


@contextlib.contextmanager
def _swap(path: Path):
    """A temp name beside `path` to fill; it replaces `path` only when the caller finished writing it."""
    path = Path(os.path.realpath(path))  # through a link, as a plain write goes
    if path.exists() and not os.access(path, os.W_OK):
        raise PermissionError(errno.EACCES, "read-only file", str(path))  # a rename would replace protected raw data
    tmp = path.with_name(f".{secrets.token_hex(8)}.tmp")  # short: the name of `path` may already be as long as allowed
    try:
        yield tmp
        if path.exists():
            shutil.copymode(path, tmp)
        for attempt in range(100):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:  # Windows: WinError 5 while another process has `path` open; wait it out (~2 s)
                if attempt == 99:
                    raise
                time.sleep(0.02)
    finally:
        if tmp.is_dir():
            shutil.rmtree(tmp, ignore_errors=True)
        elif tmp.exists():
            try:
                tmp.unlink()
            except OSError:  # macOS HFS+ needs room even to delete: give the bytes back first
                os.truncate(tmp, 0)
                tmp.unlink()


@contextlib.contextmanager
def atomic_open(path: Path):
    """Write `path` (text, utf-8, newline="") through a unique temp file, then swap it in: a crash or a full disk
    mid-write leaves the old file whole, and two processes saving at once never share one temp file."""
    with _swap(path) as tmp:
        with tmp.open("w", newline="", encoding="utf-8") as fh:
            yield fh


def atomic_write_text(path: Path, text: str) -> None:
    with atomic_open(path) as fh:
        fh.write(text)


def atomic_write_bytes(path: Path, data: bytes) -> None:
    with _swap(path) as tmp:
        tmp.write_bytes(data)


def atomic_copy(src: Path, dst: Path) -> None:
    """A file or a folder, complete under its own name or not there."""
    with _swap(dst) as tmp:
        shutil.copytree(src, tmp, symlinks=False) if Path(src).is_dir() else shutil.copyfile(src, tmp)


def copy_tree(src: Path, dst: Path) -> None:
    """A folder of the OS (or a skill) into a project. The owner can always write the copy: from a write-protected
    install a plain copytree carries the protection along and the next write into the project fails."""
    def one(a, b):
        shutil.copy2(a, b)
        os.chmod(b, os.stat(b).st_mode | 0o200)

    shutil.copytree(src, dst, dirs_exist_ok=True, copy_function=one)
    for folder, _, _ in os.walk(src):
        here = Path(dst) / os.path.relpath(folder, src)
        here.chmod(here.stat().st_mode | 0o700)


def append_text(path: Path, text: str) -> None:
    """Add whole lines: when they do not fit on the disk, the part that did is taken off again."""
    with path.open("ab", buffering=0) as fh:
        size = os.fstat(fh.fileno()).st_size
        data = text.encode("utf-8")
        try:
            while data:
                data = data[fh.write(data):]
        except OSError:
            with open(path, "rb") as now:
                now.seek(size)
                if text.encode("utf-8").startswith(now.read()):  # not when another program added its row meanwhile
                    fh.truncate(size)
            raise


class Unreadable(ValueError):
    """A project file that is damaged or saved in another encoding; the message names it and the way back."""

    def __init__(self, path: Path, why: str) -> None:
        excel = " If you edited it in Excel, save it again as `CSV UTF-8`." if path.suffix == ".csv" else ""
        super().__init__(f"{path} cannot be read: {why}.{excel} To get the last committed copy back: "
                         f"git checkout -- {shlex.quote(path.name)} (in the folder {path.parent})")


@contextlib.contextmanager
def open_csv(path: Path):
    """Read a table of the project; a damaged one is named, with the way to get it back."""
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:  # -sig: Excel writes a BOM
            yield fh
    except UnicodeDecodeError as exc:
        raise Unreadable(path, f"it is not UTF-8 text (byte {exc.start})") from None
    except csv.Error as exc:
        raise Unreadable(path, f"it is not a CSV table ({exc})") from None


def disk_full(exc: BaseException) -> bool:
    return getattr(exc, "errno", None) in DISK_FULL or isinstance(exc, shutil.Error) and "No space left" in str(exc)
