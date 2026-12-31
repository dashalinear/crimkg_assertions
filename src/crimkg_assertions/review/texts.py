"""Selected documents of the local corpus, checked against the hashes of a sample."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from crimkg_assertions.io_utils import sha256_text


def load_documents(corpus: Path, wanted: Mapping[str, str] | Iterable[str]) -> dict[str, dict]:
    """Corpus records by document id; a missing document or a changed text is an error."""
    hashes = dict(wanted) if isinstance(wanted, Mapping) else dict.fromkeys(wanted)
    found: dict[str, dict] = {}
    with open(corpus, encoding="utf-8-sig") as f:
        for line in f:
            record = json.loads(line)
            if record["doc_id"] in hashes:
                found[record["doc_id"]] = record
    changed = sum(1 for d, h in hashes.items()
                  if h and d in found and sha256_text(found[d]["text"]) != h.lower())
    if len(found) < len(hashes) or changed:
        raise SystemExit(f"missing documents: {len(hashes) - len(found)}; changed: {changed}")
    return found
