#!/usr/bin/env python3
"""Build one ZIP per skill from a clean Com2GPT source checkout."""

from pathlib import Path
import argparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ("com2gpt-project", "com2gpt-dispatch", "com2gpt-execute", "com2gpt-review")
RESOURCE_DIRS = {"agents", "assets", "references", "scripts"}


def build(output: Path) -> None:
    if output.exists():
        raise FileExistsError(f"Use a new output directory: {output}")
    entries = {}
    for name in SKILLS:
        root = ROOT / "skills" / name
        if not (root / "SKILL.md").is_file():
            raise FileNotFoundError(root / "SKILL.md")
        files = []
        for file in sorted(root.rglob("*")):
            rel = file.relative_to(root)
            if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
                continue
            if file.is_symlink():
                raise ValueError(f"Unexpected symlink: {file}")
            if file.is_file() and (rel.as_posix() == "SKILL.md" or rel.parts[0] in RESOURCE_DIRS):
                if file.suffix not in {".md", ".py", ".yaml", ".yml"}:
                    raise ValueError(f"Unexpected resource type; inspect first: {file}")
                files.append(file)
        entries[name] = (root, files)
    output.mkdir(parents=True)
    for name, (root, files) in entries.items():
        target = output / (name + ".zip")
        with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for file in files:
                archive.write(file, (Path(name) / file.relative_to(root)).as_posix())
        with zipfile.ZipFile(target) as archive:
            assert archive.testzip() is None
            assert set(archive.namelist()) == {
                (Path(name) / file.relative_to(root)).as_posix() for file in files
            }
        print(f"{target.name}: {len(files)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    build(parser.parse_args().output)
