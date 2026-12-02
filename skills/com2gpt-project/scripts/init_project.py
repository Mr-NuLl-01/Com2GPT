#!/usr/bin/env python3
"""Create three project entry files without changing existing files (Python 3.10+)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import stat
import sys


FILES = ("AGENTS.md", "PROJECT.md", "STATUS.md")


def checked_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    if ".." in path.parts:
        raise ValueError(f"路径不能含有 '..'：{path}")
    path = Path(os.path.abspath(path))
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"不接受符号链接或 Windows 重解析点：{part}")
    return path


def initialize(root_value: str | Path, name: str, apply: bool = False,
               create_root: bool = False) -> dict:
    name = name.strip()
    if not name or any(ord(char) < 32 for char in name):
        raise ValueError("项目名称不能为空，也不能含换行或控制字符。")
    root = checked_path(root_value)
    root_exists = root.exists()
    if root_exists and not root.is_dir():
        raise ValueError(f"项目根目录不是目录：{root}")
    if apply and not root_exists and not create_root:
        raise ValueError(f"项目根目录不存在；若确为新项目，请核实路径后加 --create-root：{root}")
    create, existing = [], []
    templates = Path(__file__).resolve().parents[1] / "assets" / "project"
    contents = {}
    for filename in FILES:
        target = checked_path(root / filename)
        if target.exists():
            if not target.is_file():
                raise ValueError(f"目标名称被非文件占用：{target}")
            existing.append(filename)
        else:
            contents[filename] = (templates / filename).read_text(encoding="utf-8").replace(
                "{{PROJECT_NAME}}", name
            )
            create.append(filename)
    created = []
    if apply:
        if not root_exists:
            root.mkdir(parents=True, exist_ok=True)
        checked_path(root)
        for filename in create:
            target = checked_path(root / filename)
            try:
                # Exclusive creation protects a file created after preview.
                with target.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(contents[filename])
                created.append(filename)
            except OSError as exc:
                # Preserve any files already created; explicitly report partial
                # progress instead of attempting unsafe rollback.
                raise OSError(f"已创建 {created}；{filename} 未确认完成，"
                              f"请检查现有文件后继续：{exc}") from exc
    return {
        "action": "applied" if apply else "preview",
        "root": str(root),
        "root_existed": root_exists,
        "requires_create_root": not root_exists and not create_root,
        "would_create": create,
        "created": created,
        "unchanged": existing,
    }


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="已核实的项目根目录")
    parser.add_argument("--name", required=True, help="项目名称")
    parser.add_argument("--create-root", action="store_true", help="仅在确认新项目根目录时允许创建")
    parser.add_argument("--apply", action="store_true", help="实际创建；默认只预览")
    args = parser.parse_args()
    try:
        result = initialize(args.root, args.name, args.apply, args.create_root)
    except (OSError, ValueError) as exc:
        print(f"未完成初始化：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
