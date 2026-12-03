#!/usr/bin/env python3
"""Fix convert_tabs closer handling; restore & reconvert damaged pages."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def patch_converter() -> None:
    path = ROOT / "scripts" / "convert-retype-syntax.py"
    text = path.read_text()
    start = text.index("def convert_tabs(text: str) -> str:")
    end = text.index("\ndef youtube_id", start)
    fixed = '''def convert_tabs(text: str) -> str:
    """Convert ReType ==- / +++ tab blocks to pymdownx.tabbed (=== "Title").

    ReType closes ==- groups with a bare === line; +++ groups with a bare +++ line.
    """
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0

    def consume(marker: str) -> bool:
        nonlocal i
        start = re.compile(rf"^{re.escape(marker)}\\s+")
        # ==- groups terminate with === ; +++ groups terminate with +++
        closers = [re.compile(r"^===\\s*$")] if marker == "==-" else []
        closers.append(re.compile(rf"^{re.escape(marker)}\\s*$"))
        if not start.match(lines[i]):
            return False
        tabs: list[tuple[str, list[str]]] = []
        while i < len(lines) and start.match(lines[i]):
            title = re.sub(rf"^{re.escape(marker)}\\s+", "", lines[i]).rstrip("\\n")
            i += 1
            body_lines: list[str] = []
            while i < len(lines):
                line = lines[i]
                if start.match(line) or any(c.match(line) for c in closers):
                    break
                body_lines.append(line)
                i += 1
            tabs.append((title, body_lines))
        if i < len(lines) and any(c.match(lines[i]) for c in closers):
            i += 1
        for title, body_lines in tabs:
            title = re.sub(r'\\[!badge\\s+text="([^"]+)"\\]', r'(\\1)', title)
            out.append(f'=== "{title}"\\n')
            body = "".join(body_lines).rstrip("\\n")
            out.append(indent_block(body) + "\\n")
            out.append("\\n")
        return True

    while i < len(lines):
        if consume("==-") or consume("+++"):
            continue
        out.append(lines[i])
        i += 1
    return "".join(out)
'''
    # The above has double-escaped content because of writing through a string.
    # Build the real function without double escapes:
    fixed = r'''def convert_tabs(text: str) -> str:
    """Convert ReType ==- / +++ tab blocks to pymdownx.tabbed (=== "Title").

    ReType closes ==- groups with a bare === line; +++ groups with a bare +++ line.
    """
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0

    def consume(marker: str) -> bool:
        nonlocal i
        start = re.compile(rf"^{re.escape(marker)}\s+")
        # ==- groups terminate with === ; +++ groups terminate with +++
        closers = [re.compile(r"^===\s*$")] if marker == "==-" else []
        closers.append(re.compile(rf"^{re.escape(marker)}\s*$"))
        if not start.match(lines[i]):
            return False
        tabs: list[tuple[str, list[str]]] = []
        while i < len(lines) and start.match(lines[i]):
            title = re.sub(rf"^{re.escape(marker)}\s+", "", lines[i]).rstrip("\n")
            i += 1
            body_lines: list[str] = []
            while i < len(lines):
                line = lines[i]
                if start.match(line) or any(c.match(line) for c in closers):
                    break
                body_lines.append(line)
                i += 1
            tabs.append((title, body_lines))
        if i < len(lines) and any(c.match(lines[i]) for c in closers):
            i += 1
        for title, body_lines in tabs:
            title = re.sub(r'\[!badge\s+text="([^"]+)"\]', r'(\1)', title)
            out.append(f'=== "{title}"\n')
            body = "".join(body_lines).rstrip("\n")
            out.append(indent_block(body) + "\n")
            out.append("\n")
        return True

    while i < len(lines):
        if consume("==-") or consume("+++"):
            continue
        out.append(lines[i])
        i += 1
    return "".join(out)
'''
    path.write_text(text[:start] + fixed + text[end:])
    print("patched convert_tabs")


def restore_and_reconvert() -> None:
    spec = importlib.util.spec_from_file_location(
        "conv", ROOT / "scripts" / "convert-retype-syntax.py"
    )
    conv = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(conv)

    pairs = [
        ("docs/README.md", "docs/index.md"),
        ("docs/User Guide/databases.md", "docs/user-guide/databases.md"),
        ("docs/User Guide/pagemaker.md", "docs/user-guide/pagemaker.md"),
        ("docs/User Guide/general.md", "docs/user-guide/general.md"),
        ("docs/User Guide/image.md", "docs/user-guide/image.md"),
    ]
    for src, dst in pairs:
        raw = subprocess.check_output(
            ["git", "show", f"origin/main:{src}"], text=True, cwd=ROOT
        )
        out = ROOT / dst
        out.write_text(raw)
        changed = conv.convert_file(out)
        bad = [
            i
            for i, line in enumerate(out.read_text().splitlines(), 1)
            if line.startswith("    ## ")
        ]
        print(f"{dst}: converted={changed} indented_headings={bad}")


def main() -> int:
    patch_converter()
    restore_and_reconvert()
    return 0


if __name__ == "__main__":
    sys.exit(main())
