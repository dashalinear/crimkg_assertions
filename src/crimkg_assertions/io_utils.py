"""File helpers: hashing, atomic writes, CSV, JSON and JSON Lines.

CSV files are written as UTF-8 with BOM so that they open correctly in Excel, which is used
for manual annotation.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import time
from collections.abc import Iterable, Iterator, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def shuffle_key(priority: str) -> str:
    """Display order that is independent of the sampling priority.

    Records kept by the smallest priority have smaller values in larger strata, so sorting a
    page by the priority itself would group the strata.
    """
    return sha256_text(f"order|{priority}")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def atomic_write_text(path: Path, text: str, retries: int = 20) -> None:
    """Write via a temporary file and os.replace.

    On Windows the replace may be denied for a moment while an indexer or antivirus holds the
    target, so it is retried.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(retries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(0.25 * (attempt + 1))


def write_json(path: Path, obj: Any) -> None:
    atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path) -> Any:
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_csv(path: Path, fieldnames: Sequence[str], rows: Iterable[dict]) -> int:
    """Write a UTF-8-BOM CSV atomically and return the number of records written."""
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf, fieldnames=list(fieldnames), extrasaction="raise", lineterminator="\r\n"
    )
    writer.writeheader()
    n = 0
    for row in rows:
        writer.writerow({k: "" if row.get(k) is None else row.get(k) for k in fieldnames})
        n += 1
    atomic_write_text(path, "﻿" + buf.getvalue())
    return n


def read_csv(path: Path) -> list[dict]:
    """Read a CSV file written by Excel or by write_csv.

    The delimiter (comma, semicolon or tab) is detected, because Excel with Russian regional
    settings saves CSV with semicolons. Quoted multi-line fields are supported.
    """
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(65536)
        f.seek(0)
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            delimiter = ","
        return list(csv.DictReader(f, delimiter=delimiter))


def iter_jsonl(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path: Path, rows: Iterable[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    n = 0
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    os.replace(tmp, path)
    return n


def safe_div(num: float, den: float) -> float | None:
    """Division that returns None instead of a number when the denominator is zero."""
    return None if den == 0 else num / den


def code_revision() -> str:
    """Short git commit of the working tree, with '+dirty' if there are local changes."""
    import subprocess

    root = Path(__file__).resolve().parents[2]
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True,
            text=True, check=True, timeout=20,
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no", "--", "src"], cwd=root,
            capture_output=True, text=True, check=True, timeout=20,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return commit + ("+dirty" if status else "")


def console_utf8() -> None:
    """Make the Windows console print Cyrillic text."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
