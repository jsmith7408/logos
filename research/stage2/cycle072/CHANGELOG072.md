# Cycle 072 — Governed dataset integrity repair

- Reuse Cycle 069 provenance validation and SQLite registration instead of the separate Cycle 071 database.
- Recompute the canonical SHA-256 from submitted cases and reject changed content.
- Require current, scoped, unrevoked reviewer keys valid at review time; reject malformed, future or pre-acquisition review times.
- Return signature verification separately from independent authorship; stage promotion remains false.
- 39 combined source tests passed; 12 installed-package tests passed. Offline wheel built; fresh virtual environment used system-site dependencies.
- Cycle 071 remote tests were not executed verbatim. Older registration APIs remain accessible; evaluator integration, full regression and independently authored datasets are outstanding.
