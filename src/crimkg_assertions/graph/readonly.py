"""Read-only access to the CrimKG-RU Neo4j snapshot.

Queries run in read sessions with timeouts. Write detection is two-fold:
the query text is checked for write clauses before it is sent, and every result summary is
checked for update counters. READ_ACCESS alone is not treated as protection.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from neo4j import READ_ACCESS, GraphDatabase, Query

_WRITE_CLAUSE = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD\s+CSV|FOREACH)\b", re.I
)


class WriteAttempt(RuntimeError):
    pass


class TargetUnavailable(RuntimeError):
    """Connection/database failure; callers must report 'unavailable', not 0."""


def assert_read_only(cypher: str) -> None:
    stripped = re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"", "''", cypher)
    if _WRITE_CLAUSE.search(stripped):
        raise WriteAttempt("write clause in read-only query")


class ReadOnlyGraph:
    def __init__(self, uri: str, database: str, auth: Any = None, timeout_s: float = 300.0):
        self.uri, self.database, self.timeout_s = uri, database, timeout_s
        self._driver = GraphDatabase.driver(uri, auth=auth, connection_timeout=15)
        try:
            self._driver.verify_connectivity()
        except Exception as exc:  # noqa: BLE001 - report class only, never credentials
            raise TargetUnavailable(f"{type(exc).__name__}") from None

    def close(self) -> None:
        self._driver.close()

    def __enter__(self) -> ReadOnlyGraph:
        return self

    def __exit__(self, *a: Any) -> None:
        self.close()

    def _check_summary(self, summary: Any) -> None:
        c = summary.counters
        if c.contains_updates or c.contains_system_updates:
            raise WriteAttempt("update counters non-zero")

    def rows(self, cypher: str, **params: Any) -> list[dict]:
        assert_read_only(cypher)
        with self._driver.session(database=self.database, default_access_mode=READ_ACCESS) as s:
            res = s.run(Query(cypher, timeout=self.timeout_s), **params)
            data = [r.data() for r in res]
            self._check_summary(res.consume())
            return data

    def stream(self, cypher: str, fetch_size: int = 500, **params: Any) -> Iterator[dict]:
        assert_read_only(cypher)
        with self._driver.session(database=self.database, default_access_mode=READ_ACCESS,
                                  fetch_size=fetch_size) as s:
            res = s.run(Query(cypher, timeout=None), **params)
            for r in res:
                yield r.data()
            self._check_summary(res.consume())
