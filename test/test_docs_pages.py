"""Verify documentation links and example inclusions without Zensical installed."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EXAMPLE_PAGES = {
    "treloar.py": "treloar.md",
    "fiber_composit.py": "fiber_composit.md",
    "reinforced_membran.py": "reinforced_membran.md",
    "soft_elastometer.py": "soft_elastometer.md",
    "foam.py": "foam.md",
    "soft_beam.py": "soft_beam.md",
}


def test_examples_have_a_page_and_real_file():
    for script, page_name in EXAMPLE_PAGES.items():
        source = ROOT / "examples" / script
        page = DOCS / "examples" / page_name
        assert source.is_file(), source
        assert page.is_file(), page
        snippet = rf'--8<-- "examples/{re.escape(script)}(?::\d+:\d*)?"'
        assert re.search(snippet, page.read_text(encoding="utf-8")), page


def test_internal_markdown_links_point_to_files():
    for page in DOCS.rglob("*.md"):
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
            if target.startswith(("https:", "http:", "mailto:", "#")):
                continue
            path = target.partition("#")[0]
            assert (page.parent / path).is_file(), (page, target)


def test_public_skill_links_point_to_github_directories():
    pages = [ROOT / "README.md", *DOCS.rglob("*.md")]
    for page in pages:
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
            if "/skills/" not in target or "/LICENSE.txt" in target:
                continue
            prefix = "https://github.com/daruandris/rend/tree/main/skills/"
            assert target.startswith(prefix), (page, target)
            assert (ROOT / "skills" / target.removeprefix(prefix) / "SKILL.md").is_file()


def test_planar_csv_and_treloar_workflow_use_native_rows():
    csv = (DOCS / "csv.md").read_text(encoding="utf-8")
    treloar = (DOCS / "examples/treloar.md").read_text(encoding="utf-8")
    assert "planar,compression,0.90,1.00,1.04,-0.23," in csv
    assert "planar,compression,0.90,,,-0.23," in csv
    assert "`planar,pure_shear`" in treloar


def test_zensical_setup_mentions_each_example_and_matches_docs_dependencies():
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "variant: classic" in nav
    assert "zensical>=" in project and "mkdocstrings-python" in project
    assert "pymdownx.snippets" in nav
    scripts = {script.name for script in (ROOT / "examples").glob("*.py")}
    assert scripts == EXAMPLE_PAGES.keys()
    for page_name in EXAMPLE_PAGES.values():
        assert f"examples/{page_name}" in nav
