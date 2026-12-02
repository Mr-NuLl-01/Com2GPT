#!/usr/bin/env python3
"""Verify a trusted Com2GPT return archive without extraction (Python 3.10+)."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import zipfile
import zlib

from package_return import CHUNK, MANIFEST, check_portable_names


def verify(path: str | Path) -> dict:
    with zipfile.ZipFile(path, "r") as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if len(set(names)) != len(names):
            raise ValueError("ZIP 含重复成员。")
        check_portable_names(names)
        if MANIFEST not in names:
            raise ValueError("ZIP 缺少回传清单。")
        for info in infos:
            mode = info.external_attr >> 16
            if (info.is_dir() or stat.S_IFMT(mode) not in (0, stat.S_IFREG)
                    or info.flag_bits & 1 or info.orig_filename != info.filename):
                raise ValueError(f"不支持的 ZIP 成员：{info.filename}")
        manifest = json.loads(archive.read(MANIFEST))
        if not isinstance(manifest, dict) or manifest.get("format") != "com2gpt-return-v1":
            raise ValueError("不支持的清单格式。")
        records = manifest.get("files")
        if not isinstance(records, list) or not records:
            raise ValueError("回传清单为空或格式错误。")
        declared = {}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("回传清单条目格式错误。")
            name, size, digest = record.get("path"), record.get("size_bytes"), record.get("sha256")
            if (not isinstance(name, str) or name == MANIFEST or name in declared
                    or type(size) is not int or size < 0
                    or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
                raise ValueError("回传清单条目无效或重复。")
            declared[name] = (size, digest)
        if set(declared) != set(names) - {MANIFEST}:
            raise ValueError("ZIP 文件集合与清单不一致。")
        total = 0
        for name, (size, digest) in declared.items():
            if archive.getinfo(name).file_size != size:
                raise ValueError(f"文件大小与清单不一致：{name}")
            actual = hashlib.sha256()
            length = 0
            with archive.open(name) as stream:
                while block := stream.read(CHUNK):
                    length += len(block)
                    actual.update(block)
            if length != size or actual.hexdigest() != digest:
                raise ValueError(f"文件内容与清单不一致：{name}")
            total += length
    return {"verified": True, "file_count": len(declared), "size_bytes": total,
            "scope": "仅回传文件完整性；不表示结果正确、来源可信或已完成任务。"}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="可信 Com2GPT 回传 ZIP 路径")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.archive), ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error) as exc:
        print(f"回传核验失败：{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
