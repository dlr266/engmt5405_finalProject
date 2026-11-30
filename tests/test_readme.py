"""The README must not point at things that do not exist.

A grader follows the README alone. These tests fail when a file it names is moved or deleted,
or when a command it gives names a module that is gone.
"""
import importlib.util
import re

from src.common.config import REPO_ROOT

README = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

# Things the README names that are not in a fresh clone. They are made on the reader's own computer.
LOCAL_FILES = (".env", "result.json")
LOCAL_FOLDERS = (".cache/", "data/curated/", "~/")   # "~/" is the reader's home folder


def names_in_backticks():
    """Return every piece of text the README puts between two backticks, for example `docs/contracts.md`."""
    return re.findall(r"`([^`\n]+)`", README)


def test_every_file_the_readme_names_exists():
    missing = []
    for name in names_in_backticks():
        looks_like_a_path = "/" in name or name.endswith((".md", ".toml", ".json", ".lock", ".example"))
        has_other_text = " " in name or "(" in name or "=" in name or name.startswith("http")  # code or a web address
        if not looks_like_a_path or has_other_text:
            continue
        if name in LOCAL_FILES or name.startswith(LOCAL_FOLDERS):
            continue
        if not (REPO_ROOT / name).exists():
            missing.append(name)
    assert missing == [], "README.md names files that are not in the repository: %s" % missing


def test_every_command_in_the_readme_names_a_real_module():
    # A command looks like:  uv run python -m src.graph.run 31630602
    modules = set(re.findall(r"uv run python -m ([\w.]+)", README))
    assert "src.graph.run" in modules  # the pattern above still finds the commands
    missing = [name for name in sorted(modules) if importlib.util.find_spec(name) is None]
    assert missing == [], "README.md gives commands for modules that do not exist: %s" % missing


def test_the_architecture_picture_and_its_drawing_are_both_committed():
    shown = re.findall(r'<img[^>]*\ssrc="([^"]+)"', README)
    assert "docs/architecture-dark.png" in shown  # the dark card, which reads well on both GitHub themes
    for name in ("architecture-dark.png", "architecture.png", "architecture.drawio", "make_architecture_images.py"):
        assert (REPO_ROOT / "docs" / name).exists(), "docs/%s is missing" % name
    for path in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", README):  # Markdown pictures look like ![words](path)
        assert (REPO_ROOT / path).exists(), "README.md shows a picture that is missing: %s" % path


def test_the_readme_uses_only_what_the_github_phone_app_can_show():
    # Seen in the phone app on November 30: a <picture> tag showed a broken picture, and so did
    # GitHub's own tests badge. A <video> tag is removed by GitHub everywhere.
    for tag in ("<picture", "<source", "<video"):
        assert tag not in README, "README.md must not use %s" % tag
    assert "badge.svg" not in README


def test_every_local_picture_in_an_html_tag_exists():
    # The top of the README uses HTML tags: <img src="docs/dashboard.png">. Web addresses are skipped.
    # A link in the header opens the demo clip: <a href="docs/demo.mp4">. Links inside the page (#...) are skipped.
    sources = re.findall(r'<img[^>]*\ssrc="([^"]+)"', README) + re.findall(r'<a[^>]*\shref="([^"]+)"', README)
    local = [source for source in sources if not source.startswith(("http", "#"))]
    for path in ("docs/banner.png", "docs/dashboard.png", "docs/demo.mp4"):
        assert path in local
    assert not [source for source in local if source.endswith(".svg")], "README.md must show PNG files, not SVG files"
    missing = [source for source in local if not (REPO_ROOT / source).exists()]
    assert missing == [], "README.md shows pictures that are not in the repository: %s" % missing


def test_the_readme_links_to_files_that_exist():
    # Markdown links to files in this repository look like [words](docs/contracts.md).
    targets = re.findall(r"(?<!!)\[[^\]]*\]\(([^)#][^)]*)\)", README)
    local = [target for target in targets if not target.startswith(("http", "mailto:"))]
    assert "CONTRIBUTING.md" in local and "docs/strategy_rules.md" in local
    missing = [target for target in local if not (REPO_ROOT / target).exists()]
    assert missing == [], "README.md links to files that are not in the repository: %s" % missing
