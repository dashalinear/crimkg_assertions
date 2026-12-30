"""Refinement of extracted graph values: penalties, stages, locations and legal provisions.

The modules work on the text and on the offsets of assertions that are already in the graph.
They do not change the baseline pipeline and never delete an assertion: each function returns
additional properties. All of them are rules; their accuracy has to be measured on a manually
checked sample (`crimkg_assertions.refine.sample`) before it is reported.
"""
