#!/usr/bin/env python3
"""变异自证：证明 AC2 的测试真能抓住“附件没删”的回归。

- A 相：原样全量 pytest，全过。
- B 相：复制一份仓，把 anonymize.py 里删除附件的循环删掉（只改这一处），
  跑 tests/test_ac2_attachments.py，AC2 的断言必须变红，且变红原因
  必须是附件仍在对象存储 mock 里（不是别的错）。
- C 相：原样全量 pytest 再跑一遍，全过；并核对迁移文件 SHA256 变异
  前后一致（变异只动 anonymize.py，不动迁移）。

变异实验只在临时目录里做，不改本仓任何文件。
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANONYMIZE = os.path.join(ROOT, "src", "pii_retention", "anonymize.py")
MIGRATION = os.path.join(
    ROOT, "migrations", "versions", "0001_create_pii_tables.py"
)

REMOVED_BLOCK = """    for key in list(app.attachments):
        storage.delete(key)
"""


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def run(cmd: list[str], cwd: str) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def main() -> int:
    before = sha256(MIGRATION)
    print(f"migration sha256 before: {before}")

    print("=== PHASE A: 原迁移全量 pytest ===")
    code_a, out_a = run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT)
    print(out_a, end="")
    print(f"PHASE A exit={code_a}")
    if code_a != 0:
        print("MUTATION CHECK: FAIL（A 相原样测试未全过）")
        return 1

    print("=== PHASE B: 变异（删附件删除循环）跑 test_ac2_attachments.py ===")
    code_b, out_b = -1, ""
    with tempfile.TemporaryDirectory(prefix="3092-mutation-") as tmp:
        copy_root = os.path.join(tmp, "repo")
        shutil.copytree(
            ROOT,
            copy_root,
            ignore=shutil.ignore_patterns(
                ".venv", ".git", "__pycache__", ".pytest_cache", "evidence"
            ),
        )
        mutated = os.path.join(
            copy_root, "src", "pii_retention", "anonymize.py"
        )
        with open(mutated, encoding="utf-8") as f:
            text = f.read()
        assert REMOVED_BLOCK in text, "变异目标行在复制仓里找不到，变异未生效"
        with open(mutated, "w", encoding="utf-8") as f:
            f.write(text.replace(REMOVED_BLOCK, ""))
        code_b, out_b = run(
            [sys.executable, "-m", "pytest", "tests/test_ac2_attachments.py", "-q"],
            cwd=copy_root,
        )
        print(out_b, end="")
        print(f"PHASE B exit={code_b}")
    if code_b == 0:
        print("MUTATION CHECK: FAIL（B 相变异后测试仍全过，门禁是恒真）")
        return 1
    if "assert storage.exists" not in out_b and "assert False" not in out_b:
        print("MUTATION CHECK: FAIL（B 相变红原因不是附件断言）")
        return 1

    print("=== PHASE C: 原样全量 pytest 再跑一遍 ===")
    code_c, out_c = run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT)
    print(out_c, end="")
    print(f"PHASE C exit={code_c}")
    if code_c != 0:
        print("MUTATION CHECK: FAIL（C 相原样测试未全过）")
        return 1

    after = sha256(MIGRATION)
    print(f"migration sha256 after: {after}")
    if after != before:
        print("MUTATION CHECK: FAIL（迁移文件 SHA 变了）")
        return 1

    print("MUTATION CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
