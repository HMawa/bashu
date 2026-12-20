#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 web/ 的前端壳打进一个单文件 html（零依赖，只用标准库）。

设计口径（v3）：
  * **不内联任何盘面数据**。页面只是壳，推演必须连 ``web/serve.py``；
    连不上就显示「未连接推演服务」的引导态，绝不伪造数据。
  * 因此产物体积只由 html + css + js 决定（100 KB 量级）。

用法（在仓库任意位置执行均可）::

    python web/build_single.py            # 生成 web/五术同盘.html
    python web/build_single.py --check    # 只检查体积与外部引用，不写文件

可重复执行：每次都现读当前的 ``index.html`` / ``style.css`` / ``app.js``，
所以前端一改，重跑本脚本即可同步。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

OUT_NAME = "五术同盘.html"
BUDGET = 330 * 1024  # 验收口径：≤330 KB

WEB = Path(__file__).resolve().parent
CSS = WEB / "style.css"
JS = WEB / "app.js"
HTML = WEB / "index.html"
OUT = WEB / OUT_NAME


def read_text(p: Path) -> str:
    # 兼容被 PowerShell 写成带 BOM 的 UTF-8：
    # BOM 若落到 <style> 中间，整张样式表会失效（曾经整页变白）
    return p.read_text(encoding="utf-8-sig").lstrip("\ufeff")


def build() -> tuple[str, dict]:
    css = read_text(CSS)
    js = read_text(JS)
    html = read_text(HTML)

    # <script> 里出现 </script 会提前闭合标签，必须转义
    js = js.replace("</script", "<\\/script")

    # 注意：re.sub 的 replacement 会解释 \n 等转义，必须用 lambda 传函数，
    # 否则 css/js 里所有字面量 \n 都会被吃掉（曾导致内联后 JS 语法错误）。
    html2, n_link = re.subn(
        r'<link[^>]*rel="stylesheet"[^>]*href="style\.css"[^>]*>',
        lambda m: "<style>\n" + css + "\n</style>",
        html,
        count=1,
    )
    if n_link != 1:
        raise SystemExit("未找到 <link rel=stylesheet href=style.css>")

    html2, n_js = re.subn(
        r'<script[^>]*src="app\.js"[^>]*>\s*</script>',
        lambda m: "<script>\n" + js + "\n</script>",
        html2,
        count=1,
    )
    if n_js != 1:
        raise SystemExit("未找到 <script src=app.js>")

    # 只校验「资源类」引用（script/img/link），<a href> 是页面跳转链接，不算外部依赖
    leftover = re.findall(r'<script[^>]*src="(?!data:|https?:)([^"]+)"', html2)
    leftover += re.findall(r'<img[^>]*src="(?!data:|https?:)([^"]+)"', html2)
    leftover += re.findall(r'<link[^>]*href="(?!data:|https?:)([^"]+)"', html2)
    if leftover:
        raise SystemExit("仍有外部引用：%s" % sorted(set(leftover)))

    info = {
        "css": len(css.encode("utf-8")),
        "js": len(js.encode("utf-8")),
        "html": len(html2.encode("utf-8")),
    }
    return html2, info


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="打包单文件前端壳")
    ap.add_argument("--check", action="store_true", help="只检查，不写文件")
    args = ap.parse_args(argv)

    out, info = build()
    raw = out.encode("utf-8")
    kb = len(raw) / 1024.0

    print("体积 %.1f KB（上限 %d KB）——html %.1f + css %.1f + js %.1f KB" % (
        kb, BUDGET // 1024,
        info["html"] / 1024.0, info["css"] / 1024.0, info["js"] / 1024.0,
    ))
    print("外部引用 0（已校验）；内联盘面数据 0 条（壳模式，不伪造数据）")
    if kb * 1024 > BUDGET:
        print("⚠ 超过 %d KB 预算" % (BUDGET // 1024))
        return 1

    if args.check:
        print("--check：不写文件")
        return 0

    OUT.write_text(out, encoding="utf-8", newline="\n")
    print("已写出：%s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
