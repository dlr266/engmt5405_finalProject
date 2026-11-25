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
    pictures = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", README)  # Markdown pictures look like ![words](path)
    assert "docs/architecture.png" in pictures
    for path in pictures:
        assert (REPO_ROOT / path).exists(), "README.md shows a picture that is missing: %s" % path
    assert (REPO_ROOT / "docs" / "architecture.drawio").exists()  # the file to edit when the picture changes
