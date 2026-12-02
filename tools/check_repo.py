"""Check this repository's simple skill metadata and relative Markdown links.

This is not a general YAML validator, a secret scanner, or a behavior evaluator.
"""

from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"com2gpt-project", "com2gpt-dispatch", "com2gpt-execute", "com2gpt-review"}


def check() -> list[str]:
    errors = []
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    if {p.parent.name for p in skills} != EXPECTED:
        errors.append("Expected exactly the four documented skill directories.")
    for path in skills:
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
        if not match:
            errors.append(f"{path.relative_to(ROOT)}: missing frontmatter")
            continue
        fields = {}
        for line in match.group(1).splitlines():
            if ":" not in line:
                errors.append(f"{path.relative_to(ROOT)}: use simple key/value metadata")
                continue
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
        if set(fields) != {"name", "description"}:
            errors.append(f"{path.relative_to(ROOT)}: expected name and description")
        if fields.get("name") != path.parent.name:
            errors.append(f"{path.relative_to(ROOT)}: name differs from directory")
        if not fields.get("description"):
            errors.append(f"{path.relative_to(ROOT)}: empty description")
        if not re.fullmatch(r"[a-z0-9-]{1,64}", fields.get("name", "")):
            errors.append(f"{path.relative_to(ROOT)}: invalid name")
        interface = path.parent / "agents" / "openai.yaml"
        if not interface.is_file() or f"${path.parent.name}" not in interface.read_text(encoding="utf-8"):
            errors.append(f"{path.relative_to(ROOT)}: missing matching interface prompt")
        if "[TODO" in text:
            errors.append(f"{path.relative_to(ROOT)}: unfinished initializer text")
    for path in ROOT.rglob("*.md"):
        if any(part in {".git", ".local", ".venv", "__pycache__"} for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", text):
            parsed = urlsplit(target)
            if parsed.scheme or target.startswith("#"):
                continue
            candidate = (path.parent / unquote(parsed.path)).resolve()
            if not candidate.is_relative_to(ROOT):
                errors.append(f"{path.relative_to(ROOT)}: link leaves repository: {target}")
            elif not candidate.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing link target: {target}")
    return errors


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    problems = check()
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        raise SystemExit(1)
    print("OK: 4 skill manifests, interface prompts, and local Markdown links.")
