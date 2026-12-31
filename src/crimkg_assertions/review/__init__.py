"""Manual checks of the graph: triples, retrieval judgments and exhaustive entity annotation.

Each check has two steps. `prepare` writes a private folder with a local page; the page shows
no automatic verdicts. `evaluate` reads the exported answers and writes metrics without any
text. Nothing is computed for rows that have no answer.
"""
