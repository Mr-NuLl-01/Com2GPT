#!/usr/bin/env python3
"""Package explicitly selected files and their SHA-256 manifest (Python 3.10+)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import unicodedata
import stat
import sys
import tempfile
import zipfile


CHUNK = 1024 * 1024
MANIFEST = "return_manifest.json"
SECRET_NAMES = {
    "credentials", "credentials.json", "credentials.yaml", "credentials.yml",
    "credentials.toml", "credentials.txt", "secrets", "secrets.json",
    "secrets.yaml", "secrets.yml", "secrets.toml", "secrets.txt", "token",
    "token.json", "tokens.json", "passwords", "passwords.txt", "id_rsa",
    "id_ed25519", "id_ecdsa", "id_dsa",
}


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


def fingerprint(info: os.stat_result) -> tuple:
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def portable_key(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def portable_parts(name: str) -> list[str]:
    parts = name.split("/")
    for part in parts:
        stem = part.split(".", 1)[0].rstrip(" ").upper()
        if (not part or part in {".", ".."} or part.endswith((" ", "."))
                or any(ord(c) < 32 or c in '<>:"\\|?*' for c in part)
                or stem in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
                or re.fullmatch(r"(?:COM|LPT)[1-9¹²³]", stem)):
            raise ValueError(f"文件名不适合跨平台回传：{name}")
    return parts


def check_portable_names(names) -> None:
    seen = {}
    for name in names:
        parts = portable_parts(name)
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            key = portable_key(prefix)
            if key in seen and seen[key] != prefix:
                raise ValueError(f"跨平台名称冲突：{seen[key]} 与 {prefix}")
            seen[key] = prefix
    keys = {portable_key(name) for name in names}
    for name in names:
        parts = name.split("/")
        if any(portable_key("/".join(parts[:i])) in keys for i in range(1, len(parts))):
            raise ValueError(f"文件与目录路径冲突：{name}")


def check_name(path: Path) -> None:
    for part in path.parts:
        name = part.lower()
        if (name.startswith(".") or name in SECRET_NAMES
                or Path(name).suffix in {".pem", ".key", ".p12", ".pfx", ".kdbx"}
                or name.startswith(("client_secret", "service-account", "service_account"))):
            raise ValueError(f"选中内容包含隐藏项或疑似凭据，请缩小 --include：{path}")


def collect(root: Path, includes: list[str]) -> dict[str, tuple]:
    selected: dict[str, tuple] = {}

    def visit(path: Path) -> None:
        relative = path.relative_to(root)
        check_name(relative)
        portable_parts(relative.as_posix())
        checked_path(path)
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            for child in sorted(path.iterdir()):
                visit(child)
        elif stat.S_ISREG(info.st_mode):
            name = relative.as_posix()
            if name.casefold() == MANIFEST.casefold():
                raise ValueError(f"保留文件名不能作为输入：{MANIFEST}")
            selected[name] = fingerprint(info)
        else:
            raise ValueError(f"只能打包普通文件或目录：{relative}")

    for value in includes:
        relative = Path(value)
        if (relative.is_absolute() or PureWindowsPath(value).drive
                or ".." in relative.parts or not relative.parts
                or (os.name != "nt" and "\\" in value)):
            raise ValueError(f"--include 必须是明确的相对文件或目录，不能为根目录：{value}")
        visit(root / relative)
    if not selected:
        raise ValueError("没有选中普通文件。")
    check_portable_names([*selected, MANIFEST])
    return dict(sorted(selected.items()))


def stream_file(path: Path, expected: tuple, target=None) -> str:
    checked_path(path)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    digest = hashlib.sha256()
    with os.fdopen(os.open(path, flags), "rb") as source:
        if fingerprint(os.fstat(source.fileno())) != expected:
            raise ValueError(f"打包期间输入发生变化：{path.name}")
        while block := source.read(CHUNK):
            digest.update(block)
            if target is not None:
                target.write(block)
        if fingerprint(os.fstat(source.fileno())) != expected:
            raise ValueError(f"读取期间输入发生变化：{path.name}")
    return digest.hexdigest()


def publish(temp: Path, output: Path) -> None:
    # Closed archive is already on the same filesystem; never expose a partial
    # ZIP at its final filename. Neither operation replaces an existing file.
    checked_path(output)
    with temp.open("rb+") as source:
        os.fsync(source.fileno())
    if os.name == "nt":
        os.rename(temp, output)
    else:
        os.link(temp, output)


def package(root_value: str | Path, includes: list[str], output_value: str | Path,
            apply: bool = False, compression_level: int = 6) -> dict:
    if type(compression_level) is not int or not 0 <= compression_level <= 9:
        raise ValueError("压缩级别必须为 0 至 9 的整数。")
    root, output = checked_path(root_value), checked_path(output_value)
    if not root.is_dir():
        raise ValueError(f"项目根目录不存在或不是目录：{root}")
    if output == root or root in output.parents:
        raise ValueError("输出 ZIP 必须位于项目根目录之外。")
    if output.suffix.lower() != ".zip":
        raise ValueError("输出文件应以 .zip 结尾。")
    if output.exists():
        raise FileExistsError(f"不会覆盖已有输出：{output}")
    selected = collect(root, includes)
    result = {
        "action": "applied" if apply else "preview", "output": str(output),
        "files": list(selected), "file_count": len(selected),
        "size_bytes": sum(info[3] for info in selected.values()),
        "compression_level": compression_level,
        "scope": "文件传输完整性；不表示程序运行成功或科学结论成立。",
    }
    if not apply:
        return result
    output.parent.mkdir(parents=True, exist_ok=True)
    checked_path(output)
    handle, temp_name = tempfile.mkstemp(prefix=".com2gpt-", suffix=".zip", dir=output.parent)
    os.close(handle)
    temp = Path(temp_name)
    try:
        records = []
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=compression_level, allowZip64=True) as archive:
            for name, expected in selected.items():
                with archive.open(name, "w", force_zip64=True) as target:
                    digest = stream_file(root / name, expected, target)
                records.append({"path": name, "size_bytes": expected[3], "sha256": digest})
            # Re-read sources and re-enumerate selections to catch concurrent edits,
            # additions and removals before reporting a complete return package.
            for record in records:
                if stream_file(root / record["path"], selected[record["path"]]) != record["sha256"]:
                    raise ValueError(f"打包期间文件内容发生变化：{record['path']}")
            if collect(root, includes) != selected:
                raise ValueError("打包期间选定文件集合或文件属性发生变化。")
            manifest = {
                "format": "com2gpt-return-v1",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "integrity_scope": result["scope"], "files": records,
            }
            archive.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        publish(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    result["archive_size_bytes"] = output.stat().st_size
    return result


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="已核实的项目根目录")
    parser.add_argument("--include", nargs="+", required=True, help="显式选择的相对文件或目录")
    parser.add_argument("--output", required=True, help="根目录之外的新 ZIP 路径")
    parser.add_argument("--compression-level", type=int, choices=range(10), default=6,
                        help="压缩级别 0 至 9，默认 6")
    parser.add_argument("--apply", action="store_true", help="实际打包；默认只预览")
    args = parser.parse_args()
    try:
        result = package(args.root, args.include, args.output, args.apply, args.compression_level)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"未完成打包：{exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
