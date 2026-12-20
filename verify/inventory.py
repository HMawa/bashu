# -*- coding: utf-8 -*-
"""文档结构与表格清点（lead 核查用）。"""
import os
import re

# 相对脚本定位仓库根，避免硬编码 Windows 路径（Linux 服务器上也能跑）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "docs")

for f in sorted(os.listdir(D)):
    p = os.path.join(D, f)
    t = open(p, encoding="utf-8", errors="replace").read()
    lines = t.split("\n")
    heads = [l for l in lines if re.match(r"^#{1,3} ", l)]
    tables = len([l for l in lines if l.strip().startswith("|---")])
    fences = t.count("```")
    print(f"== {f}: {len(lines)} 行, {len(heads)} 标题, {tables} 表, 围栏{fences}(偶数={fences % 2 == 0})")
    for h in heads:
        print("   ", h[:72])
    print()
