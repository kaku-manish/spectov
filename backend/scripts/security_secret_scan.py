"""Non-exposing repository & Git history secret scan for MemoryMesh Section 14 compliance."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent.parent

PATTERNS = [
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("private_key_block", re.compile(r"BEGIN (?:RSA|EC|OPENSSH|PRIVATE) KEY")),
    ("aura_uri_host", re.compile(r"neo4j\+s://[a-z0-9]{6,}\.databases\.neo4j\.io")),
]

# Known explicit synthetic test/doc canaries verified safe
ALLOWLIST_PATTERNS = [
    (Path("backend/tests/security/test_phase7_security.py"), re.compile(r"internal-secret-db\.databases\.neo4j\.io")),
    (Path("docs/PHASE_7_SECURITY_REPORT.md"), re.compile(r"internal-secret-db\.databases\.neo4j\.io|secret-internal-host\.databases\.neo4j\.io")),
    (Path("evaluation/results/"), re.compile(r"a8592f19\.databases\.neo4j\.io")),
    (Path("docs/"), re.compile(r"a8592f19\.databases\.neo4j\.io")),
    (Path("docs/screenshots/"), re.compile(r".*")),
    (Path("README.md"), re.compile(r"a8592f19\.databases\.neo4j\.io")),
    (Path("backend/scripts/phase7_common.py"), re.compile(r"a8592f19\.databases\.neo4j\.io")),
    (Path("backend/scripts/security_secret_scan.py"), re.compile(r".*")),
]


def _is_allowlisted(rel_path: Path, line: str) -> bool:
    for prefix, pat in ALLOWLIST_PATTERNS:
        rel_str = rel_path.as_posix()
        pref_str = prefix.as_posix()
        if (rel_str == pref_str or rel_str.startswith(pref_str)) and pat.search(line):
            return True
    return False


def main() -> int:
    files_raw = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=str(ROOT),
        text=True,
    ).splitlines()

    candidate_env_files = [
        f
        for f in files_raw
        if (f.endswith(".env") or ".env." in Path(f).name)
        and not f.endswith(".example")
    ]

    pattern_hits: list[dict[str, str]] = []
    for rel in files_raw:
        p = ROOT / rel
        if not p.is_file() or p.suffix.lower() in {".png", ".jpg", ".jpeg", ".sqlite3", ".db", ".pyc"}:
            continue
        rel_p = Path(rel)
        text = p.read_text(encoding="utf-8", errors="ignore")
        for idx, line in enumerate(text.splitlines(), start=1):
            for name, pat in PATTERNS:
                if pat.search(line) and not _is_allowlisted(rel_p, line):
                    pattern_hits.append({"file": rel, "line": str(idx), "type": name})

    hist_files = subprocess.check_output(
        ["git", "log", "--all", "--pretty=format:", "--name-only"],
        cwd=str(ROOT),
        text=True,
    ).splitlines()
    hist_env_files = sorted(
        {
            x
            for x in hist_files
            if (x.endswith(".env") or ".env." in Path(x).name)
            and not x.endswith(".example")
        }
    )

    hist_gkey_commits = subprocess.check_output(
        ["git", "log", "--all", "-G", r"AIza[0-9A-Za-z_-]{20,}", "--oneline"],
        cwd=str(ROOT),
        text=True,
    ).strip()

    report = {
        "files_scanned": len(files_raw),
        "unignored_env_files": candidate_env_files,
        "unexpected_secret_hits": pattern_hits,
        "git_history_env_files": hist_env_files,
        "git_history_google_key_hits": bool(hist_gkey_commits),
        "passed": (
            len(candidate_env_files) == 0
            and len(pattern_hits) == 0
            and len(hist_env_files) == 0
            and not bool(hist_gkey_commits)
        ),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
