"""The write guard is checked without a database connection."""

import pytest

from crimkg_assertions.graph.readonly import WriteAttempt, assert_read_only


@pytest.mark.parametrize(
    "cypher",
    [
        "MATCH (c:Case) RETURN count(c)",
        "MATCH (c:Case)-[:HAS_SENTENCE]->(s) RETURN c.id, count(s)",
        "MATCH (c:Case) WHERE c.note = 'CREATE' RETURN c",  # keyword inside a string literal
    ],
)
def test_read_queries_pass(cypher):
    assert_read_only(cypher)


@pytest.mark.parametrize(
    "cypher",
    [
        "CREATE (n:Case)",
        "MATCH (c:Case) SET c.status = 'IMPOSED'",
        "MATCH (c) DETACH DELETE c",
        "MERGE (n:Case {id: 1})",
        "match (c) remove c.x",
        "LOAD CSV FROM 'file:///x.csv' AS row RETURN row",
    ],
)
def test_write_queries_rejected(cypher):
    with pytest.raises(WriteAttempt):
        assert_read_only(cypher)
