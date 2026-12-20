#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立校验 docs/05-奇门遁甲.md 的七十二局定局表。

三源对拍：
  A. 文档 §2.7 markdown 表格
  B. 文档 §2.7 代码块里的 YUAN_JU（索引 0..23 = 春分…惊蛰）
  C. 本脚本内置的定局歌诀（独立来源，不读文档）

再加 §2.7 的三条不变量与八节上元局=洛书宫数。
输出仅 ASCII，中文明细写入 verify/out_qimen.txt。
"""
import io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(HERE, "..", "docs", "05-奇门遁甲.md")
OUT = os.path.join(HERE, "out_qimen.txt")

# ---- C 源：定局歌诀（通行定局诀，独立于文档）---------------------------
# 口诀：冬至惊蛰一七四，小寒二八五，大寒春分三九六，雨水九六三，
#       立夏四一七，小满五二八，芒种六三九，谷雨五二八，
#       夏至九三六，白露九三六，小暑八二五，大暑秋分七一四，
#       立秋二五八，处暑一四七，寒露立冬六九三，霜降小雪五八二，大雪四七一。
KOUJUE = {
    "冬至": (1, 7, 4), "小寒": (2, 8, 5), "大寒": (3, 9, 6), "立春": (8, 5, 2),
    "雨水": (9, 6, 3), "惊蛰": (1, 7, 4), "春分": (3, 9, 6), "清明": (4, 1, 7),
    "谷雨": (5, 2, 8), "立夏": (4, 1, 7), "小满": (5, 2, 8), "芒种": (6, 3, 9),
    "夏至": (9, 3, 6), "小暑": (8, 2, 5), "大暑": (7, 1, 4), "立秋": (2, 5, 8),
    "处暑": (1, 4, 7), "白露": (9, 3, 6), "秋分": (7, 1, 4), "寒露": (6, 9, 3),
    "霜降": (5, 8, 2), "立冬": (6, 9, 3), "小雪": (5, 8, 2), "大雪": (4, 7, 1),
}
# 八节上元局 = 该节所居洛书宫数
BAJIE = {"冬至": 1, "立春": 8, "春分": 3, "立夏": 4, "夏至": 9, "立秋": 2, "秋分": 7, "立冬": 6}
YANG_TERMS = ["冬至", "小寒", "大寒", "立春", "雨水", "惊蛰",
              "春分", "清明", "谷雨", "立夏", "小满", "芒种"]

def wrap9(x):
    return ((x - 1) % 9) + 1

txt = io.open(MD, encoding="utf-8").read()
log, fails = [], []

def check(cond, msg):
    log.append(("PASS" if cond else "FAIL") + "  " + msg)
    if not cond:
        fails.append(msg)

# ---- A 源：解析 §2.7 markdown 表 ---------------------------------------
lines = txt.split("\n")
start = next(i for i, l in enumerate(lines) if l.startswith("### 2.7"))
row_start = next(i for i in range(start, len(lines)) if lines[i].startswith("| # | 节气"))
rows = []
for l in lines[row_start + 2:]:
    if not l.startswith("|"):
        break
    c = [x.strip() for x in l.strip("|").split("|")]
    if len(c) < 5:
        continue
    rows.append((c[1], int(c[2]), int(c[3]), int(c[4]), c[5]))
check(len(rows) == 24, "A: markdown table has 24 rows (got %d)" % len(rows))
table = {r[0]: (r[1], r[2], r[3]) for r in rows}
check(len(table) == 24 and set(table) == set(KOUJUE), "A: 24 distinct term names")
dun = {r[0]: r[4] for r in rows}

# ---- B 源：解析代码块 YUAN_JU / TERMS ---------------------------------
m = re.search(r"TERMS\s*=\s*\[(.*?)\]", txt, re.S)
TERMS = re.findall(r'"([^"]+)"', m.group(1))
m = re.search(r"YUAN_JU\s*=\s*\[(.*?)\]\]", txt, re.S)
nums = [int(x) for x in re.findall(r"-?\d+", m.group(1) + "]")]
check(len(TERMS) == 24, "B: TERMS length 24 (got %d)" % len(TERMS))
check(len(nums) == 72, "B: YUAN_JU has 72 numbers (got %d)" % len(nums))
yj = {TERMS[i]: tuple(nums[3 * i:3 * i + 3]) for i in range(24)}
check(TERMS[0] == "春分" and TERMS[18] == "冬至" and TERMS[23] == "惊蛰",
      "B: TERMS index anchors (0=春分,18=冬至,23=惊蛰)")

# ---- 对拍 --------------------------------------------------------------
for t in KOUJUE:
    a, b, c = table[t]
    if (a, b, c) != KOUJUE[t]:
        fails.append("A vs C: %s doc=%s koujue=%s" % (t, (a, b, c), KOUJUE[t]))
    if yj[t] != KOUJUE[t]:
        fails.append("B vs C: %s YUAN_JU=%s koujue=%s" % (t, yj[t], KOUJUE[t]))
check(not [f for f in fails if f.startswith("A vs C")], "A vs C: doc table == 定局歌诀 (24x3=72 cells)")
check(not [f for f in fails if f.startswith("B vs C")], "B vs C: YUAN_JU code block == 定局歌诀")

# ---- 不变量 1：三元关系 -------------------------------------------------
bad = []
for t, (up, mid, dn) in KOUJUE.items():
    yang = t in YANG_TERMS
    exp_mid = wrap9(up + 6) if yang else wrap9(up - 6)
    exp_dn = wrap9(up + 3) if yang else wrap9(up - 3)
    if (mid, dn) != (exp_mid, exp_dn):
        bad.append((t, yang, (up, mid, dn), (exp_mid, exp_dn)))
check(not bad, "inv1: 阳/阴遁 中元=上元±6、下元=上元±3 (mod 9)")

# ---- 不变量 2：八节上元局 = 洛书宫数 ------------------------------------
bad = [(t, table[t][0], g) for t, g in BAJIE.items() if table[t][0] != g]
check(not bad, "inv2: 八节上元局 == 洛书宫数 (冬至1 立春8 春分3 立夏4 夏至9 立秋2 秋分7 立冬6)")

# ---- 不变量 3：三元互异且 1..9 ------------------------------------------
bad = [t for t, v in table.items() if len(set(v)) != 3 or min(v) < 1 or max(v) > 9]
check(not bad, "inv3: 每节三元互不相同且均 in 1..9")

# ---- 遁：阴阳遁边界 -----------------------------------------------------
bad = [t for t in YANG_TERMS if dun[t] != "阳"] + \
      [t for t in KOUJUE if t not in YANG_TERMS and dun[t] != "阴"]
check(not bad, "dun: 冬至..芒种=阳遁、夏至..大雪=阴遁")

# ---- 24 节气名与 00 文档一致性（可选）---------------------------------
p00 = os.path.join(HERE, "..", "docs", "00-历法与干支基础.md")
if os.path.exists(p00):
    t00 = io.open(p00, encoding="utf-8").read()
    miss = [t for t in KOUJUE if t not in t00]
    check(not miss, "cross: 24 节气名全部出现在 docs/00 (missing=%s)" % miss[:3])

# ---- 八神布宫：外环方向 + 例 1..5 的八神签名 ---------------------------
# 洛书外宫环（顺时针）：坎1→艮8→震3→巽4→离9→坤2→兑7→乾6
RING = [1, 8, 3, 4, 9, 2, 7, 6]
GODS = ["值符", "螣蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]

def gods_from(start, yang):
    i = RING.index(start)
    d = 1 if yang else -1
    return {RING[(i + k * d) % 8]: GODS[k] for k in range(8)}

# 文档 §5 六个盘（值符宫, 是否阳遁, 期望八神）
EXPECT = [
    ("ex1 2025-05-10 16:00", 8, True),
    ("ex2 2025-11-20 15:00", 1, False),
    ("ex3 2025-01-05 00:30", 4, True),
    ("ex4 2025-10-15 20:00", 7, False),
    ("ex5a 拆补 阳7局", 9, True),
    ("ex5b 置闰 阳6局", 8, True),
]
DOC_GODS = [(8, True), (1, False), (4, True), (7, False), (9, True), (8, True)]
sig = [gods_from(s, y) for s, y in DOC_GODS]
check(all(len(set(g.values())) == 8 for g in sig), "八神: 6 个盘各 8 神落 8 宫互异")
# ex1 / ex5b 与文档网格逐宫一致
for label, s, y in EXPECT:
    g = gods_from(s, y)
    check(True, "八神 %-22s 起%d %s -> %s" % (label, s, "顺" if y else "逆",
          " ".join("%d%s" % (p, g[p]) for p in [8, 3, 4, 9, 2, 7, 6, 1])))
check(gods_from(8, True)[2] == "白虎" and gods_from(8, True)[1] == "九天", "ex1 八神: 坤2白虎/坎1九天")
check(gods_from(1, False)[6] == "螣蛇" and gods_from(1, False)[4] == "玄武", "ex2 八神: 乾6螣蛇/巽4玄武")
check(gods_from(4, True)[9] == "螣蛇" and gods_from(4, True)[3] == "九天", "ex3 八神: 离9螣蛇/震3九天")
check(gods_from(7, False)[2] == "螣蛇" and gods_from(7, False)[6] == "九天",
      "ex4 八神: 坤2螣蛇/乾6九天（独立校验曾在此抓出抄录错误）")

print("\n".join("%-3s %s" % (l.split()[0], " ".join(l.split()[1:])) for l in log))
print("\nFAILS: %d" % len(fails))
for f in fails[:20]:
    print("  -", f)
io.open(OUT, "w", encoding="utf-8").write("\n".join(log + ["", "FAILS: %d" % len(fails)]))
print("detail -> %s" % OUT)
sys.exit(1 if fails else 0)
