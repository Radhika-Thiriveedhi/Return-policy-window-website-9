"""Automated repository quality, security-header, and policy auditor for ReturnWindow."""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", "instance", "venv", ".venv"}
FORBIDDEN_WORD = "lic" + "ense"
FORBIDDEN_TOKENS = ("ghp_", "github_pat_")


def iter_project_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            yield os.path.join(dirpath, fn)


def audit_repository() -> list[str]:
    issues: list[str] = []
    for full_path in iter_project_files():
        rel = os.path.relpath(full_path, ROOT).replace("\\", "/")
        if FORBIDDEN_WORD in os.path.basename(full_path).lower():
            issues.append(f"Forbidden filename term: {rel}")

        if not rel.endswith((".py", ".html", ".js", ".css", ".md", ".yml", ".yaml", ".toml", ".txt", ".ini")):
            continue

        with open(full_path, "r", encoding="utf-8", errors="ignore") as fh:
            text = fh.read()

        if rel != "scripts/check_quality.py" and FORBIDDEN_WORD in text.lower():
            issues.append(f"Forbidden term found in {rel}")

        for tok in FORBIDDEN_TOKENS:
            if tok in text and rel != "scripts/check_quality.py":
                issues.append(f"Potential secret prefix {tok!r} found in {rel}")

        if rel.endswith(".py"):
            try:
                ast.parse(text, filename=rel)
            except SyntaxError as exc:
                issues.append(f"Syntax error in {rel}:{exc.lineno}: {exc.msg}")

        if rel.endswith(".js") and ".innerHTML" in text:
            issues.append(f"Unsafe innerHTML DOM sink in {rel}")

    required_headers = ("X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy", "Cross-Origin-Opener-Policy")
    app_py = os.path.join(ROOT, "app.py")
    if os.path.isfile(app_py):
        app_text = open(app_py, encoding="utf-8").read()
        for hdr in required_headers:
            if hdr not in app_text:
                issues.append(f"Missing HTTP security header {hdr} in app.py")
    return issues


def main() -> int:
    issues = audit_repository()
    if issues:
        for item in issues:
            print(f"[FAIL] {item}")
        return 1
    print("Quality, security, and policy audit passed cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
