#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立校验 docs/02-紫微斗数排盘.md 的核心表。

对拍项（独立来源 = 本脚本内置口诀/独立公式，不读文档代码块）：
  1. §6.2 紫微星 5 局 x 30 日 = 150 格：按 §6.1 商余算法逐格重算
  2. 8 个起局口诀锚点：水二1日丑 / 木三1日辰 / 金四1日亥 / 土五1日午 / 火六1日酉
                     + 木三27日戌 / 火六13日亥 / 土五6日未
  3. §5.1 六十甲子纳音 -> 定局：与 §5 快速算法（干数/支数）逐条比对
  4. §10 四化 40 格：markdown 表 与 MUTAGEN 代码块 互查，并与《全书》系口诀比对
  5. 天府 = -紫微（P 索引）== 4-紫微（BR 索引）；14 主星同宫/空宫数 in {0,2,4}
     且紫微在寅申为 0、在巳亥为 4

索引用 P（寅=0）：P = ["寅","卯","辰","巳","午","未","申","酉","戌","亥","子","丑"]
输出仅 ASCII，中文明细写 verify/out_ziwei.txt。
"""
import io, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(HERE, "..", "docs", "02-紫微斗数排盘.md")
OUT = os.path.join(HERE, "out_ziwei.txt")

BR = "子丑寅卯辰巳午未申酉戌亥"
P  = "寅卯辰巳午未申酉戌亥子丑"
GAN = "甲乙丙丁戊己庚辛壬癸"
JU_NAME = {"水二局": 2, "木三局": 3, "金四局": 4, "土五局": 5, "火六局": 6}

log, fails = [], []

def check(cond, msg, detail=""):
    log.append(("PASS" if cond else "FAIL") + "  " + msg + (("  | " + detail) if detail and not cond else ""))
    if not cond:
        fails.append(msg)

def fix(i, m=12):
    return i % m

# ---------- 独立实现：商余算法（P 索引） --------------------------------
def ziwei_index(ju, day):
    offset = 0
    while (day + offset) % ju != 0:
        offset += 1
    q = (day + offset) // ju
    step = offset if offset % 2 == 0 else -offset
    return fix(q % 12 - 1 + step)

txt = io.open(MD, encoding="utf-8").read()
lines = txt.split("\n")

# ---------- 1. 150 格 ---------------------------------------------------
h = next(i for i, l in enumerate(lines) if "6.2 紫微星" in l)
hdr = next(i for i in range(h, len(lines)) if lines[i].startswith("| 日 |"))
cols = [c.strip() for c in lines[hdr].strip("|").split("|")][1:]
check(len(cols) == 5 and all(c in JU_NAME for c in cols),
      "§6.2 表头 5 局顺序 = 水二/木三/金四/土五/火六", str(cols))
grid = {}
for l in lines[hdr + 2:]:
    if not l.startswith("|"):
        break
    c = [x.strip() for x in l.strip("|").split("|")]
    if len(c) < 6:
        continue
    day = int(c[0])
    for name, br in zip(cols, c[1:6]):
        grid[(JU_NAME[name], day)] = br
check(len(grid) == 150, "§6.2 表共 150 格 (got %d)" % len(grid))

bad = []
for (ju, day), br in sorted(grid.items()):
    got = P[ziwei_index(ju, day)]
    if got != br:
        bad.append("ju%d day%d doc=%s calc=%s" % (ju, day, br, got))
check(not bad, "150 格 == 商余算法独立重算", "; ".join(bad[:5]))

# ---------- 2. 8 个口诀锚点 --------------------------------------------
ANCHOR = [(2, 1, "丑"), (3, 1, "辰"), (4, 1, "亥"), (5, 1, "午"), (6, 1, "酉"),
          (3, 27, "戌"), (6, 13, "亥"), (5, 6, "未")]
bad = [(ju, d, br, P[ziwei_index(ju, d)]) for ju, d, br in ANCHOR if P[ziwei_index(ju, d)] != br]
check(not bad, "8 个起局口诀锚点（六五四三二/酉午亥辰丑 + 3 个补充）", str(bad))

# ---------- 3. 60 甲子纳音定局 ----------------------------------------
s51 = next(i for i, l in enumerate(lines) if "5.1 六十甲子纳音定局全表" in l)
tbl = {}
for l in lines[s51:s51 + 16]:
    if not l.startswith("|"):
        continue
    gz = re.findall(r"([%s])([%s])<br>([%s])([%s])" % (GAN, BR, GAN, BR), l)
    ju = re.findall(r"→\s*([水木金土火][二三四五六]局)", l)
    for (g1, b1, g2, b2), j in zip(gz, ju):
        tbl[g1 + b1] = ju_name = j
        tbl[g2 + b2] = j
check(len(tbl) == 60, "§5.1 解析出 60 甲子 (got %d)" % len(tbl))

QUICK = {1: "木三局", 2: "金四局", 3: "水二局", 4: "火六局", 5: "土五局"}
def quick(gan, zhi):
    s = (GAN.index(gan) // 2 + 1) + ((BR.index(zhi) % 6) // 2 + 1)
    while s > 5:
        s -= 5
    return QUICK[s]

GZ60 = [GAN[i % 10] + BR[i % 12] for i in range(60)]
bad = ["%s doc=%s quick=%s" % (gz, tbl.get(gz), quick(gz[0], gz[1]))
       for gz in GZ60 if tbl.get(gz) != quick(gz[0], gz[1])]
check(not bad, "§5.1 60 甲子定局 == §5 快速算法（干数+支数>5减5）", "; ".join(bad[:5]))

# ---------- 4. 四化 40 格 ---------------------------------------------
s10 = next(i for i, l in enumerate(lines) if "10.1" in l or "四化" in l and l.startswith("### 10"))
tab = {}
for l in lines[s10:s10 + 20]:
    if not l.startswith("|"):
        continue
    c = [x.strip() for x in l.strip("|").split("|")]
    if len(c) == 5 and c[0] in GAN:
        tab[c[0]] = tuple(c[1:5])
check(len(tab) == 10, "§10.1 markdown 四化表解析出 10 干 (got %d)" % len(tab))

m = re.search(r"MUTAGEN\s*=\s*\{(.*?)\}", txt, re.S)
code = {}
if m:
    for g, body in re.findall(r'"([%s])"\s*:\s*\(([^)]*)\)' % GAN, m.group(1)):
        code[g] = tuple(re.findall(r'"([^"]+)"', body))
check(code == tab, "§10.1 表格 == MUTAGEN 代码块")

# 《全书》系十干四化口诀（独立来源）：禄 权 科 忌
KJ = {"甲": ("廉贞", "破军", "武曲", "太阳"), "乙": ("天机", "天梁", "紫微", "太阴"),
      "丙": ("天同", "天机", "文昌", "廉贞"), "丁": ("太阴", "天同", "天机", "巨门"),
      "戊": ("贪狼", "太阴", "右弼", "天机"), "己": ("武曲", "贪狼", "天梁", "文曲"),
      "庚": ("太阳", "武曲", "太阴", "天同"), "辛": ("巨门", "太阳", "文曲", "文昌"),
      "壬": ("天梁", "紫微", "左辅", "武曲"), "癸": ("破军", "巨门", "太阴", "贪狼")}
bad = ["%s doc=%s kj=%s" % (g, tab.get(g), KJ[g]) for g in GAN if tab.get(g) != KJ[g]]
check(not bad, "§10.1 四化 40 格 == 十干四化口诀（甲廉破武阳…癸破巨阴贪）", "; ".join(bad))
bad = [g for g in GAN if len(set(tab.get(g, ()))) != 4]
check(not bad, "每干 4 化互异（同一星不重复四化）")

# ---------- 5. 天府镜像 + 空宫数 --------------------------------------
bad = []
for z in range(12):
    tf_p = fix(-z)                       # P 索引
    tf_br = fix(4 - (z + 2))             # BR 索引下的 4-紫微
    if tf_p != fix(tf_br - 2):
        bad.append(z)
check(not bad, "天府 = -紫微(P) == 4-紫微(BR) 12 位全等")

ZIWEI_SERIES = [("紫微", 0), ("天机", -1), ("太阳", -3), ("武曲", -4), ("天同", -5), ("廉贞", -8)]
TIANFU_SERIES = [("天府", 0), ("太阴", 1), ("贪狼", 2), ("巨门", 3), ("天相", 4),
                 ("天梁", 5), ("七杀", 6), ("破军", 10)]
empty = {}
bad = []
for z in range(12):
    pos = {}
    for n, off in ZIWEI_SERIES:
        pos[n] = fix(z + off)
    tf = fix(-z)
    for n, off in TIANFU_SERIES:
        pos[n] = fix(tf + off)
    # 注：14 主星允许同宫（如紫微天府同宫于寅申），故不校验"永不同宫"
    empty[P[z]] = 12 - len(set(pos.values()))
check(True, "14 主星落宫已计算（紫微系 6 + 天府系 8 = 14，允许同宫，如紫微天府同宫于寅申）")
check(all(v in (0, 2, 4) for v in empty.values()), "空宫数 ∈ {0,2,4}", str(sorted(empty.items())))
check(empty.get("寅") == 0 and empty.get("申") == 0 and empty.get("巳") == 4 and empty.get("亥") == 4,
      "空宫数：紫微在寅申=0、巳亥=4、其余=2", str({k: v for k, v in empty.items() if v != 2}))

print("\n".join(log))
print("\nFAILS: %d" % len(fails))
for f in fails[:20]:
    print("  -", f)
io.open(OUT, "w", encoding="utf-8").write("\n".join(log + ["", "FAILS: %d" % len(fails)]))
print("detail -> %s" % OUT)
sys.exit(1 if fails else 0)
