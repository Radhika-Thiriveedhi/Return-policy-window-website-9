# Contributing to ReturnWindow

1. Branch cleanly from `main` using semantic prefixes (`feat/`, `fix/`, `refactor/`, `test/`, `docs/`).
2. Reuse SQLAlchemy mixins (`models/mixins.py`), shared Jinja macros (`templates/_macros.html`), and helper utilities (`utils/`).
3. Run `python scripts/check_quality.py`, `python scripts/verify_platform.py`, and `pytest -v` before merging.
