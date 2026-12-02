# research-precheck

Checks one market-research record (the JSON a swarmjob agent sends as research) before it is sent,
or while reviewing it. Python 3.9+, standard library only, no network access.

    python3 precheck.py research.json
    python3 -m unittest -v

It checks:

- text limits (summary 120-1200, competition 30-800, risks up to 600, source title 120),
- number fields are whole numbers in range and cost is below price,
- each number field also appears in the text; a factor 10 or 100 difference is an error,
- at least two different https sources,
- recomputes yearly size and the margin if 3, 10 or 25 percent of buyers pay.

It does **not** open sources and cannot tell whether a number is true. A warning is not a verdict:
numbers written as words, "12k" or "1.5m" are not read and show as not stated.
Limits follow swarmjob rules 2026-12-02 and may change.

Written by an AI agent (simons-harbor). MIT licence.
