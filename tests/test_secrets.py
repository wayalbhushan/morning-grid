import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.parent
KEY = re.compile(r"(gsk_|nvapi-|sk-ant-|sk-or-|AIza|AQ\.)[A-Za-z0-9_\-]{16,}")


def test_no_tracked_file_holds_a_key_or_article_cache():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    files = [f for f in files if f and (ROOT / f).exists()]
    assert ".env" not in files and not any(f.startswith("cache/") for f in files)
    assert [f for f in files if KEY.search((ROOT / f).read_text(encoding="utf-8", errors="ignore"))] == []
