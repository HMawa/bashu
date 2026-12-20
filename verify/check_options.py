#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_options.py —— 口径包（Options）独立校验

目的：把 docs/10 四个"会改变盘面"的分歧从"文档里说过"变成"脚本可复现"。

校验思路刻意与 test_unified.py 不同：
  * 测试用引擎自身的输出做断言（回归）；
  * 本脚本尽量**不依赖引擎的中间结构**，只用 (a) 公开可核对的数字、
    (b) 闭式关系、(c) 穷举不变量 这三类证据。

约定：任一断言失败 → 打印 FAIL 行并以 exit 1 退出。
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from wushu import core, arts                       # noqa: E402
from wushu.options import (                        # noqa: E402
    MUTAGEN_TABLES, Options, DEFAULT_OPTIONS,
    ZHIRUN_DEFAULT_EPOCH,
)

PASS = FAIL = 0
FAILS = []


def ck(cond, label, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % label)
    else:
        FAIL += 1
        FAILS.append(label)
        print("FAIL %s  %s" % (label, detail))


def sect(t):
    print("\n== %s ==" % t)


# --------------------------------------------------------------------------
# 1. 四化三表：差异必须恰为 (庚,科)(庚,忌) 两格
# --------------------------------------------------------------------------
sect("1. 庚干四化三口径")

names = list(MUTAGEN_TABLES)
ck(len(names) == 3, "三张表齐全", names)

diff = []
for gan in MUTAGEN_TABLES["quanshu"]:
    for i, field_name in enumerate(["禄", "权", "科", "忌"]):
        if len({MUTAGEN_TABLES[t][gan][i] for t in names}) > 1:
            diff.append((gan, field_name))
ck(diff == [("庚", "科"), ("庚", "忌")], "差异恰为 2 格：(庚,科)(庚,忌)", diff)

# 每张表内部：十干四化互异（同一干不能把两个化给同一颗星）
bad = []
for t in names:
    for gan, quad in MUTAGEN_TABLES[t].items():
        if len(set(quad)) != 4:
            bad.append((t, gan, quad))
ck(not bad, "每表十干四化四星互异", bad)

# 三表的"禄/权"两化必须完全一致（否则就不是"庚干科忌之争"）
lk_diff = [gan for gan in MUTAGEN_TABLES["quanshu"]
           if len({MUTAGEN_TABLES[t][gan][:2] for t in names}) > 1]
ck(not lk_diff, "禄/权 两化三表全等", lk_diff)

# 换表必须真的改变盘面（用庚年出生盘验证，不只是查表）
g_maps = {}
for t in names:
    inst = core.Instant(2020, 9, 15, 12, 0, lon=116.4)
    z = arts.ziwei(inst, Options(mutagen_table=t))
    g_maps[t] = dict(z["四化"])
ck(g_maps["quanshu"]["化科"] != g_maps["tianfu_ke"]["化科"],
   "换表改变庚年化科星", g_maps["quanshu"]["化科"] + " vs " + g_maps["tianfu_ke"]["化科"])
ck(g_maps["quanshu"]["化忌"] != g_maps["tianxiang_ji"]["化忌"],
   "换表改变庚年化忌星", g_maps["quanshu"]["化忌"] + " vs " + g_maps["tianxiang_ji"]["化忌"])
ck(g_maps["quanshu"]["化禄"] == g_maps["tianxiang_ji"]["化禄"], "化禄不受表影响")

# --------------------------------------------------------------------------
# 2. 斗君闭式：B − A ≡ bri(生时支) (mod 12)，与流年、生月无关
# --------------------------------------------------------------------------
sect("2. 斗君 A/B 闭式")

bri = {z: i for i, z in enumerate(core.ZHI)}
bad = []
for liunian in core.ZHI:
    for month_index in range(12):
        for hour_zhi in core.ZHI:
            a = arts.doujun_index(liunian, month_index, month_index + 1, hour_zhi, "A")
            b = arts.doujun_index(liunian, month_index, month_index + 1, hour_zhi, "B")
            if core.fix(b - a) != bri[hour_zhi]:
                bad.append((liunian, month_index, hour_zhi, a, b))
ck(not bad, "12 流年 × 12 生月 × 12 时支 = 1728 组闭式恒成立", bad[:3])

# "差 1 宫"只在丑时
one = [z for z in core.ZHI
       if core.fix(arts.doujun_index("午", 3, 4, z, "B") - arts.doujun_index("午", 3, 4, z, "A")) == 1]
ck(one == ["丑"], "两版差 1 宫当且仅当丑时", one)

# 输出段必须带自检，且自检为真
inst = core.Instant(2026, 11, 1, 16, 27, lon=116.4)
z = arts.ziwei(inst, DEFAULT_OPTIONS)
ck(z["斗君"]["自检"] is True, "斗君输出自检通过", z["斗君"])
ck(z["斗君"]["B−A"] == z["斗君"]["期望差"], "B−A 与期望差一致", z["斗君"])

# --------------------------------------------------------------------------
# 3. 置闰法：外部锚点（docs/05 例 5b）+ 闰元事件
# --------------------------------------------------------------------------
sect("3. 奇门置闰法")

inst5 = core.Instant(2002, 4, 7, 8, 0, lon=116.4)
cb = arts.qimen(inst5, None, Options(qimen_method="chaibu"))
zr = arts.qimen(inst5, None, Options(qimen_method="zhirun"))

ck(cb["局"] == "阳遁7局", "拆补：阳遁 7 局", cb["局"])
ck(cb["值符宫"] == 9 and cb["值使落宫"] == 2,
   "拆补：值符宫离9 / 值使落宫坤2", (cb["值符宫"], cb["值使落宫"]))

ck(zr["局"] == "阳遁6局", "置闰：阳遁 6 局", zr["局"])
ck(zr["节气"] == "春分" and zr["三元"] == "下元",
   "置闰：盘面节气春分下元（符头主导，滞后于真实交节）", (zr["节气"], zr["三元"]))
ck(zr["值符宫"] == 8 and zr["值使落宫"] == 4,
   "置闰：值符宫艮8 / 值使落宫巽4", (zr["值符宫"], zr["值使落宫"]))
ck(zr["驿马宫"] == 8, "置闰：驿马在艮8", zr["驿马宫"])
ck(zr["口径"]["定局法"] == "zhirun", "置闰：口径回显定局法")
ck(zr["口径"]["实际节气"] == "清明" and zr["口径"]["漂移日"] == 6,
   "置闰：漂移 +6 日、实际节气清明（接气）", zr["口径"])
ck("接气" in zr["口径"]["漂移方向"], "置闰：漂移方向=接气（标签偏晚）", zr["口径"]["漂移方向"])

# 同一天两法地盘必须全不同（中宫外 8 宫）
d_cb = {v["宫"]: v["地盘干"] for v in cb["九宫"]}
d_zr = {v["宫"]: v["地盘干"] for v in zr["九宫"]}
same = [p for p in d_cb if p != 5 and d_cb[p] == d_zr[p]]
ck(len(same) == 0, "两法地盘中宫外 8 宫全不同", same)

# 闰元事件：2015–2030 共 6 个首日
segs = arts.zhirun_segments(ZHIRUN_DEFAULT_EPOCH, core.jdn(2030, 12, 31), 9)
ck(len(segs) > 1000, "三元段数 > 1000（一次遍历产全表）", len(segs))
firsts = sorted(s[0] for s in segs if s[3] and s[0] >= core.jdn(2015, 1, 1))
got = [core.ymd_from_jdn(f) for f in firsts]
want = [(2016, 12, 8), (2019, 6, 11), (2021, 12, 12),
        (2024, 12, 11), (2027, 12, 11), (2030, 12, 10)]
ck(got == want, "2015–2030 闰元首日 6 个、日期全对", got)

# 逐段自洽：段长 15 或 30（首尾闭区间 ⇒ 差 14/29），且首尾相接
bad = []
for i, (a, b, t, leap, d) in enumerate(segs):
    if (b - a) not in (14, 29):
        bad.append((i, b - a))
    if i and segs[i - 1][1] + 1 != a:
        bad.append((i, "断裂"))
ck(not bad, "每段 15/30 日且首尾相接", bad[:3])

# 漂移符号即方向
term_idx, is_leap, drift = arts.zhirun_label(core.jdn(2026, 11, 1), ZHIRUN_DEFAULT_EPOCH, 9)
ck(drift < 0, "2026-11-01 漂移为负（超神：标签偏早）", (term_idx, is_leap, drift))

# 早于原点 → 回退，不得静默按置闰算
early = arts.qimen(core.Instant(1900, 6, 1, 12, 0), None, Options(qimen_method="zhirun"))
ck("回退" in early["口径"], "早于原点回退为拆补法并回显", early["口径"])

# --------------------------------------------------------------------------
# 4. 换日 / 换年：只改该改的
# --------------------------------------------------------------------------
sect("4. 换日与换年")

late = core.Instant(2024, 2, 4, 23, 30, lon=116.4, day_divide="zi23")
a23 = late
a00 = core.Instant(2024, 2, 4, 23, 30, lon=116.4, day_divide="zi00")
ck(a23.pillars()["日柱"] != a00.pillars()["日柱"], "23:30 两换日口径日柱不同",
   (a23.pillars()["日柱"], a00.pillars()["日柱"]))
ck(a23.pillars()["年柱"] == a00.pillars()["年柱"], "换日口径不改年柱")
ck(a23.pillars()["月柱"] == a00.pillars()["月柱"], "换日口径不改月柱")

# 立春前后换年
before = core.Instant(2024, 2, 3, 12, 0, lon=116.4)
after = core.Instant(2024, 2, 5, 12, 0, lon=116.4)
ck(before.pillars()["年柱"] != after.pillars()["年柱"], "立春前后年柱不同",
   (before.pillars()["年柱"], after.pillars()["年柱"]))
ck(core.Instant(2024, 2, 3, 12, 0, lon=116.4, year_divide="lunar").pillars()["年柱"] ==
   core.Instant(2024, 2, 5, 12, 0, lon=116.4, year_divide="lunar").pillars()["年柱"],
   "按正月初一换年时两者同一年柱")

# 别名归一 + 非法值
ck(core.Instant(2024, 6, 1, 23, 30, day_divide="midnight").day_divide == "zi00",
   "别名 midnight → zi00")
ck(core.Instant(2024, 6, 1, year_divide="zheng").year_divide == "lunar",
   "别名 zheng → lunar")

rejected = 0
for kw in ({"day_divide": "23"}, {"year_divide": "spring_festival"},
           {"mutagen_table": "wangting"}, {"doujun_scheme": "C"},
           {"qimen_method": "zhirun2"}, {"zhirun_threshold": 0},
           {"zhirun_threshold": 99}):
    try:
        Options(**kw)
    except ValueError:
        rejected += 1
ck(rejected == 7, "7 组非法值全部 ValueError（无静默降级）", rejected)

# --------------------------------------------------------------------------
# 5. 口径回显：一个都不能少
# --------------------------------------------------------------------------
sect("5. 口径回显")

opts = Options(mutagen_table="tianfu_ke", doujun_scheme="A",
               qimen_method="zhirun", zhirun_threshold=9, day_divide="zi00")
desc = opts.describe()
# 11 项是时间/流派口径（四化表、斗君、定局、置闰、换日换年…），
# 另加 3 项坐向（坐山 / 朝向 / 坐向说明），共 14 项。
ck(len(desc) == 14, "describe() 回显 14 项（含坐向三键）", len(desc))
for k in ("四化表", "斗君方案", "奇门定局", "置闰原点JDN", "置闰阈值日",
          "换日口径", "换年口径", "坐山", "朝向", "坐向说明"):
    ck(k in desc, "回显含「%s」" % k, list(desc))
# 未给坐向时必须是"未提供"，而不是编一个默认山向
ck("未提供坐向" in str(desc.get("坐向说明")), "无坐向时回显「未提供坐向」", desc.get("坐向说明"))
with_shan = Options(shan="乾").describe()
ck(with_shan.get("坐山") == "乾", "给了坐山就回显坐山", with_shan.get("坐山"))

# --------------------------------------------------------------------------
print("\n%s" % ("All options checks PASS." if FAIL == 0 else "FAILED: %d" % FAIL))
print("PASS %d / FAIL %d" % (PASS, FAIL))
sys.exit(0 if FAIL == 0 else 1)
