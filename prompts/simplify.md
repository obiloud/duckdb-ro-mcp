---
description: Simplify the current changes
composer-button: true
hotkey: s
---
Review your complete body of work for the current slice/diff.
Identify missed opportunities for simplicity, and apply them.
Code that made sense halfway through may not anymore.
Reuse code that makes sense to be shared across module boundaries (e.g., `db.py`, `config.py`, `server.py`, `cli.py`).
Remove code that is now dead.
Find leftovers from previous attempts.
Find shortcuts you took, and do them properly (no loose `Any`, no swallowed exceptions, proper chaining).

Follow `CONVENTIONS.md` strictly (88-char limit, type safety, Ruff, Pyright).
Do not add new features, change public contracts unless required to remove a shortcut, or edit files outside the active slice.
