# -*- coding: utf-8 -*-
"""一键回归：单元测试 + 全部校验脚本。给定仓库任意位置运行均可。

用法::

    python run_all.py            # 全跑
    python run_all.py --quiet    # 只打印失败与总结

退出码：0 = 全绿；1 = 有失败。

为什么要有这个脚本：交接文档 §8 要求"改完必须跑"，而 `unittest` 必须在 `src/` 下跑
（否则 `import wushu` 失败），校验脚本又必须在仓库根跑。人记不住两条 cwd 规则，
就让脚本记住。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

VERIFY_SCRIPTS = [
    "check_calendar.py",
    "check_solar_terms.py",
    "check_ziwei.py",
    "check_qimen.py",
    "check_liuren.py",
    "check_taiyi.py",
    "check_fengshui.py",
    "check_options.py",
    "check_unified_reading.py",
    "ref_liuyao.py",
    "divergence_experiments.py",
    "inventory.py",
]


def _run(label: str, cmd: list[str], cwd: Path, quiet: bool) -> tuple[bool, float, str]:
    t0 = time.time()
    # 子进程的 stdout 是管道，Windows 下默认按本地代码页（GBK）编码；而本脚本
    # 按 UTF-8 解码并可能打印 →↔、⇄、− 等符号。显式让子进程用 UTF-8，
    # 这样 `python run_all.py` 在未设置任何环境变量的 Windows 终端也能全绿。
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", env=env,
    )
    dt = time.time() - t0
    out = proc.stdout or ""
    ok = proc.returncode == 0
    if not quiet or not ok:
        tail = "\n".join(out.strip().splitlines()[-3:])
        print(f"[{'OK  ' if ok else 'FAIL'}] {label}  ({dt:.1f}s)")
        if tail:
            for line in tail.splitlines():
                print(f"        {line}")
    return ok, dt, out


def main() -> int:
    # Windows 传统控制台使用 GBK；子进程输出里若出现无法映射的字符（替换为
    # U+FFFD），直接用默认的 strict 编码打印会抛 UnicodeEncodeError 中断回归。
    # 这里只放宽错误处理，不改变输出编码，保证任何终端都能跑到总结行。
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

    ap = argparse.ArgumentParser(description="一键回归：单元测试 + 全部校验脚本")
    ap.add_argument("--quiet", action="store_true", help="只报告失败与总结")
    args = ap.parse_args()

    print(f"仓库：{ROOT}")
    print(f"Python：{sys.version.split()[0]}\n")

    failures: list[str] = []
    total_time = 0.0

    ok, dt, out = _run(
        "单元测试（src/tests）",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        SRC, args.quiet,
    )
    total_time += dt
    if not ok:
        failures.append("unittest")
        if args.quiet:
            print(out)

    for name in VERIFY_SCRIPTS:
        script = ROOT / "verify" / name
        if not script.exists():
            failures.append(f"{name}(缺失)")
            print(f"[SKIP] verify/{name} 不存在")
            continue
        ok, dt, _ = _run(f"verify/{name}", [sys.executable, str(script)], ROOT, args.quiet)
        total_time += dt
        if not ok:
            failures.append(name)

    print("\n" + "=" * 56)
    print(f"耗时 {total_time:.1f}s")
    if failures:
        print(f"结果：失败 {len(failures)} 项 → {'、'.join(failures)}")
        return 1
    print(f"结果：全绿（1 组单元测试 + {len(VERIFY_SCRIPTS)} 个校验脚本）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
