"""Quick checks on the repository's own files."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [p for p in ROOT.rglob("*.md") if not {"node_modules", ".esphome"} & set(p.parts) and "out" not in p.parts]


def test_changelog_has_this_version():
    version = (ROOT / "VERSION").read_text().strip()
    assert f"## [{version}]" in (ROOT / "CHANGELOG.md").read_text()


def test_local_links_exist():
    missing = []
    for doc in DOCS:
        for link in re.findall(r"\]\(([^)#]+)", doc.read_text()):
            if "://" not in link and not (doc.parent / link).exists():
                missing.append(f"{doc.relative_to(ROOT)}: {link}")
    assert not missing


def test_prototype_loads_nothing_but_the_font():
    page = (ROOT / "prototype" / "index.html").read_text()
    hosts = set(re.findall(r"https?://([^/\"')\s]+)", page)) - {"www.w3.org"}
    assert hosts <= {"fonts.googleapis.com", "fonts.gstatic.com"}
