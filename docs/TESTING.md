# Testing & Quality Verification Guide

```bash
# Offline AST, security-header, JS sink, and policy checks
python scripts/check_quality.py

# Isolated Flask & API smoke verification
python scripts/verify_platform.py

# Complete pytest suite
pytest -v
```
