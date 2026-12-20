#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docs/10-流派口径差异实验.md 的可复现实验脚本。

四个 A/B 口径对照实验（纯标准库，Python 3.12）：
  EXP1  庚干四化三口径（《全书》系 / 天府科 / 天同科天相忌）
  EXP2  流年斗君起点两版（docs/02 §12.4 方案 A / 方案 B / 口诀逐字重建）
  EXP3  奇门定局：拆补法（arts.qimen 现状）vs 置闰法（本文重建）
  EXP4  晚子时归属：day_divide="zi23"（晚子归次日）vs "zi00"（00:00 换日）

约定：
  * 直接复用 src/wushu/core.py 与 src/wushu/arts.py，不复制其算法；
  * 全部中文细节写入 verify/out_divergence.txt，stdout 只打摘要；
  * 退出码 0 表示所有断言全过（PASS）。

用法：python verify/divergence_experiments.py
"""
import io
import os
import sys
import time
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
OUT = os.path.join(HERE, "out_divergence.txt")
sys.path.insert(0, SRC)

import wushu.core as _core  # noqa: E402
from wushu.core import (  # noqa: E402
    GAN, ZHI, TERMS24, Instant, day_gz_index, fix, gz_of, gz_str, jdn,
    lunar_from_jdn, solar_term_jd, ymd_from_jdn,
)
from wushu.arts import (  # noqa: E402
    MUTAGEN, STEM_SEQ, YUAN_JU, is_yang_dun, liuyao, qimen, qimen_yuan, ziwei,
)

# lunar_from_jdn 是纯函数但单次约 10ms（内含定朔迭代）。本脚本在进程内给它加一层
# lru_cache，避免逐日扫描时重复计算同一天，**不修改任何源文件、不改变结果**。
_core.lunar_from_jdn = lru_cache(maxsize=None)(_core.lunar_from_jdn)
lunar_from_jdn = _core.lunar_from_jdn

# =====================================================================
# 日志与断言
# =====================================================================
LOG = []
PASS_N = [0]
FAIL_N = [0]


def out(line=""):
    LOG.append(line)


def ck(cond, msg):
    if cond:
        PASS_N[0] += 1
        out("  PASS  " + msg)
        return True
    FAIL_N[0] += 1
    out("  FAIL  " + msg)
    return False


def sec(title):
    out("")
    out("=" * 78)
    out(title)
    out("=" * 78)


def table(rows, head):
    """等宽对齐表（中文按 2 列宽近似，仅用于人读）。"""
    def w(s):
        return sum(2 if ord(c) > 127 else 1 for c in str(s))

    widths = [max(w(h), max((w(r[i]) for r in rows), default=0))
              for i, h in enumerate(head)]
    fmt = "  ".join("{:<%d}" % (x + 0) for x in widths)
    out("  " + fmt.format(*head))
    out("  " + "-" * (sum(widths) + 2 * (len(widths) - 1)))
    for r in rows:
        out("  " + fmt.format(*r))


# =====================================================================
# 公共工具
# =====================================================================
TERM_IDX = {n: i for i, n in enumerate(TERMS24)}
BR = ZHI                      # 地支序：子=0


def bri(zhi):
    return BR.index(zhi)


def pi(branch):
    """地支 → 紫微宫位序 P（0=寅，见 docs/02 §0）。"""
    return (bri(branch) - 2) % 12


def pstr(p):
    """P 序 → 宫支。"""
    return ZHI[(p + 2) % 12]


@lru_cache(maxsize=None)
def _term_day_in_year(idx, year):
    """公历 year 年内视黄经 = idx*15° 的那一天（东八区日期 JDN）。"""
    jd_ut = solar_term_jd(year, idx * 15.0)
    return int(jd_ut + 8.0 / 24.0 + 0.5)


def term_day(idx, near_jdn):
    """视黄经 = idx*15° 的那一天（东八区日期 JDN），取离 near_jdn 最近者。"""
    y0, _, _ = ymd_from_jdn(near_jdn)
    best = None
    for y in (y0 - 1, y0, y0 + 1):
        d = _term_day_in_year(idx, y)
        if best is None or abs(d - near_jdn) < abs(best - near_jdn):
            best = d
    return best


def lunar_safe(inst):
    """农历三元组；core.lunar_from_jdn 在农历年尾会抛 KeyError，此处兜底为 None。"""
    try:
        L = inst.lunar
    except KeyError:
        return None
    return (L.year, L.month, L.day, L.is_leap)


# =====================================================================
# EXP1  庚干四化三口径
# =====================================================================
GAN_ORDER = list(GAN)
HUA = ["化禄", "化权", "化科", "化忌"]

# 口径 A：《全书》系「庚阳武阴同」——本仓库现用表（docs/02 §10.1，arts.MUTAGEN）
VAR_A = {g: tuple(MUTAGEN[g]) for g in GAN}
# 口径 B：天府化科（庚：阳 武 府 同）
VAR_B = {g: tuple(MUTAGEN[g]) for g in GAN}
VAR_B["庚"] = ("太阳", "武曲", "天府", "天同")
# 口径 C：天同化科、天相化忌（庚：阳 武 同 相）
VAR_C = {g: tuple(MUTAGEN[g]) for g in GAN}
VAR_C["庚"] = ("太阳", "武曲", "天同", "天相")

VARIANTS = [("A 全书系(阳武阴同)", VAR_A),
            ("B 天府化科", VAR_B),
            ("C 天同化科/天相化忌", VAR_C)]


def star_palaces(z):
    """星 → [(P, 宫名)]，覆盖主星/辅星/杂曜。"""
    m = {}
    for g in z["十二宫"]:
        for s in g["主星"] + g["辅星"] + g["杂曜"]:
            m.setdefault(s, []).append((g["P"], g["宫名"]))
    return m


def exp1():
    sec("EXP1  庚干四化三口径")
    out("定义：四化 = 干 → (化禄, 化权, 化科, 化忌) 四颗星。十干中 9 干三口径完全一致，")
    out("      分歧只在庚干。出处：本仓库 docs/02 §10.1 第 482 行与 §17 #5（《全书》系为默认）；")
    out("      另两表为二手资料所述异说，未取得原书逐字 → ⚠️依据不足。")
    for name, tbl in VARIANTS:
        out("  %-22s 庚 → 禄%s 权%s 科%s 忌%s" % (name, *tbl["庚"]))

    # --- 40 格差异矩阵 ---
    out("")
    out("[1] 40 格四化差异矩阵（10 干 × 4 化；列出三口径下出现过的不同星）")
    rows = []
    n_diff_cell = 0
    n_diff_stem = set()
    for g in GAN_ORDER:
        cells = []
        for k in range(4):
            stars = []
            for _, tbl in VARIANTS:
                s = tbl[g][k]
                if s not in stars:
                    stars.append(s)
            if len(stars) > 1:
                n_diff_cell += 1
                n_diff_stem.add(g)
            cells.append("|".join(stars))
        rows.append([g] + cells)
    table(rows, ["干"] + HUA)
    out("  分歧格数 = %d，涉及干 = %s" % (n_diff_cell, "、".join(sorted(n_diff_stem))))
    ck(n_diff_cell == 2, "40 格中只有 2 格分歧（庚 化科、庚 化忌）")
    ck(n_diff_stem == {"庚"}, "分歧只在庚干，其余 9 干三口径完全相同")
    lu_quan_same = all(VAR_A[g][:2] == VAR_B[g][:2] == VAR_C[g][:2] for g in GAN)
    ck(lu_quan_same, "三口径的化禄/化权在十干上恒同（分歧不触及禄权）")
    out("  庚干分歧星汇总：")
    out("    化科：%s" % "，".join(sorted({t["庚"][2] for _, t in VARIANTS})))
    out("    化忌：%s" % "，".join(sorted({t["庚"][3] for _, t in VARIANTS})))

    # --- 落宫影响：庚年生人 ---
    out("")
    out("[2] 对「某化落某宫」的影响：庚年出生盘 50 例（立春换年，取 3–12 月 10 日 10:00）")
    charts = []
    for y in (1980, 1990, 2000, 2010, 2020):
        for m in range(3, 13):
            inst = Instant(y, m, 10, 10, 0)
            if inst.year_gz % 10 != GAN.index("庚"):
                continue
            charts.append(inst)
    ck(len(charts) == 50, "构造庚年盘 %d 例" % len(charts))
    n_ke = n_ji = n_both = n_same_all = 0
    detail = []
    for inst in charts:
        z = ziwei(inst)
        sp = star_palaces(z)
        pos = []
        for name, tbl in VARIANTS:
            ke, ji = tbl["庚"][2], tbl["庚"][3]
            pk = sp.get(ke, [])
            pj = sp.get(ji, [])
            pos.append(((pk[0][1] if pk else "?"), (pj[0][1] if pj else "?")))
        ke_set = {p[0] for p in pos}
        ji_set = {p[1] for p in pos}
        if len(ke_set) > 1:
            n_ke += 1
        if len(ji_set) > 1:
            n_ji += 1
        if len(ke_set) > 1 and len(ji_set) > 1:
            n_both += 1
        if len(set(pos)) == 1:
            n_same_all += 1
        detail.append(((inst.y, inst.m), [VARIANTS[i][1]["庚"][2] + "@" + pos[i][0] for i in range(3)],
                       [VARIANTS[i][1]["庚"][3] + "@" + pos[i][1] for i in range(3)]))
    for d in detail[:8]:
        out("     %s 化科 %s | 化忌 %s" % (d[0], " / ".join(d[1]), " / ".join(d[2])))
    out("     ……（共 %d 例，完整表见下）" % len(detail))
    for d in detail:
        out("     %-8s 化科 %-34s 化忌 %s" % (d[0], " / ".join(d[1]), " / ".join(d[2])))
    ck(n_ke == len(charts), "化科落宫在 %d/%d 例上不同（太阴/天府/天同三宫互异）" % (n_ke, len(charts)))
    ck(n_ji >= len(charts) * 0.8, "化忌落宫在 %d/%d 例上不同（天同 vs 天相）" % (n_ji, len(charts)))
    ck(n_same_all == 0, "没有任何庚年盘在三口径下四化完全相同（0 例）")
    # 对照组：非庚年必须完全无差异
    ctrl = 0
    for y in (1981, 1991, 2001, 2011, 2021):
        for m in (3, 6, 9, 12):
            inst = Instant(y, m, 10, 10, 0)
            if inst.year_gz % 10 == GAN.index("庚"):
                continue
            ctrl += 1
            g = GAN[inst.year_gz % 10]
            pos = {(tbl[g][2], tbl[g][3]) for _, tbl in VARIANTS}
            ck(len(pos) == 1,
               "非庚年盘（年干 %s）%s 三口径的化科/化忌落星完全相同" % (g, (inst.y, inst.m)))
    ck(ctrl == 20, "对照组 %d 例非庚年盘全部无差异" % ctrl)
    out("")
    out("结论：庚干分歧 = 2 格 = 化科(太阴|天府|天同)、化忌(天同|天相)；")
    out("      只要盘面年干、大限宫干、流年干、小限宫干中任一为庚，且断语用到了化科/化忌，")
    out("      就必须显式选定口径；十干中庚年占 1/10，即约 10%% 的盘受影响。")


# =====================================================================
# EXP2  流年斗君起点两版
# =====================================================================
def doujun_A(year_zhi, month_index):
    """docs/02 §12.4 方案 A 的字面公式：斗君 = pi(流年支) − month_index。"""
    return fix(pi(year_zhi) - month_index)


def doujun_B(year_zhi, lunar_month, hour_zhi):
    """docs/02 §12.4 方案 B（iztro），取流月 m=正月=1。"""
    return fix(pi(year_zhi) - lunar_month + bri(hour_zhi) + 1)


def doujun_C(year_zhi, lunar_month, hour_zhi):
    """口诀逐字重建：太岁宫起正月 → 逆数至生月 → 再起子时顺数至生时。"""
    return fix(pi(year_zhi) - (lunar_month - 1) + bri(hour_zhi))


def exp2():
    sec("EXP2  流年斗君起点两版（+ 口诀逐字重建）")
    out("公式（P 序 0=寅，pi(支)=(支序−2)%%12，bri(支)=支序）：")
    out("  A  doujun_A = fix(pi(流年支) − month_index)，month_index = 生月−1（含闰月修正）")
    out("  B  doujun_B = fix(pi(流年支) − 农历月 + bri(生时支) + 1)   # docs/02 §12.4 方案 B，m=正月")
    out("  C  doujun_C = fix(pi(流年支) − (生月−1) + bri(生时支))      # 口诀逐字（太岁起正月→逆数生月→子时顺数生时）")
    out("")

    YEARS = list(range(2020, 2036))
    out("[1] 全组合扫描：生月 1–12 × 生时支 12 = 144 种盘 × 流年 %d–%d（%d 年）= %d 组"
        % (YEARS[0], YEARS[-1], len(YEARS), 144 * len(YEARS)))
    hist = {}
    const_ok = True
    BC_same = True
    samples = {}
    for month in range(1, 13):
        for hz in BR:
            diffs = []
            for y in YEARS:
                yz = ZHI[(y - 4) % 12]
                a = doujun_A(yz, month - 1)
                b = doujun_B(yz, month, hz)
                c = doujun_C(yz, month, hz)
                diffs.append((b - a) % 12)
                if b != c:
                    BC_same = False
                samples.setdefault((month, hz), []).append((y, a, b, c))
            if len(set(diffs)) != 1:
                const_ok = False
            hist.setdefault(diffs[0], 0)
            hist[diffs[0]] += 1
    out("  B−A 的取值分布（144 种盘）：")
    rows = [["%d" % k, "%d 种盘" % hist[k], "生时支=" + "、".join(
        z for z in BR if bri(z) == k)] for k in sorted(hist)]
    table(rows, ["B−A(宫)", "盘数", "对应生时支"])
    ck(const_ok, "同一盘在 2020–2035 共 16 个流年上 B−A 恒定（差值不随流年变化）")
    ck(BC_same, "方案 B 与口诀逐字重建 C 在全部 %d 组上完全相等" % (144 * len(YEARS)))
    ck(sorted(hist) == list(range(12)), "B−A 可取遍 0–11 全部 12 个值（不是常数 1）")
    ck(hist.get(1) == 12, "B−A = 1 宫只发生在生时支=丑（12 种盘）")
    ck(hist.get(0) == 12, "B−A = 0 宫发生在生时支=子（12 种盘）→ 子时两版完全一致")
    out("")
    out("  → 闭式：B − A ≡ bri(生时支) (mod 12)。流年支 pi(流年支) 与 农历月 两项在 B、A 中完全相同，")
    out("     故差值只由生时支决定，与流年无关。README §8「斗君两版差 1 宫」仅当生时支=丑时成立。")

    out("")
    out("[2] 反例：生月=8、生时支=午（bri(午)=6）—— 16 个流年的斗君落宫")
    rows = []
    for (y, a, b, c) in samples[(8, "午")]:
        rows.append([str(y), ZHI[(y - 4) % 12], "P%d(%s宫)" % (a, pstr(a)),
                     "P%d(%s宫)" % (b, pstr(b)), "P%d(%s宫)" % (c, pstr(c)),
                     "差 %d 宫" % ((b - a) % 12)])
    table(rows, ["流年", "流年支", "A 方案", "B 方案", "C 口诀", "B−A"])
    n1 = sum(1 for _, a, b, _ in samples[(8, "午")] if (b - a) % 12 == 1)
    d = (samples[(8, "午")][0][2] - samples[(8, "午")][0][1]) % 12
    ck(n1 == 0 and d == 6,
       "该盘 16 个流年的 B−A 恒为 bri(午)=%d 宫（不为 1 宫）" % d)

    out("")
    out("[3] 闰月子案：A 的 month_index 含闰月修正，B 的「另含闰月修正项」未定义 ⚠️依据不足")
    rows = []
    dd = []
    for leapadj in (0, 1):
        a = doujun_A("子", fix(4 - 1 + leapadj))
        b = doujun_B("子", 4, "午")
        dd.append((b - a) % 12)
        rows.append(["闰四月，mid=%d（+%d）" % (4 - 1 + leapadj, leapadj),
                     "P%d(%s)" % (a, pstr(a)), "P%d(%s)" % (b, pstr(b)), "%d" % ((b - a) % 12)])
    table(rows, ["情形", "A", "B", "B−A"])
    ck(dd[1] == (dd[0] + 1) % 12,
       "闰月修正项只在 B−A 上再叠加 1 宫（%d → %d），远小于生时支带来的 0–11 宫差"
       % (dd[0], dd[1]))
    out("")
    out("结论：不存在「总是差 1 宫」；正确表述是「差 bri(生时支) 宫，子时 0、丑时 1、亥时 11」。")
    out("      因此 docs/02 §12.4 的「两者在正月相差 1 宫，本文不裁定」与 README §8 需按上式改写。")


# =====================================================================
# EXP3  奇门拆补 vs 置闰
# =====================================================================
YANG_LAST = TERM_IDX["芒种"]     # 5，阳遁末
YIN_LAST = TERM_IDX["大雪"]      # 17，阴遁末


def futou_yuan(j):
    return qimen_yuan(day_gz_index(j))


def winter_solstice_epoch(year):
    """该年冬至前最近的「上元符头」日（置闰法的时间原点）。"""
    dj = term_day(TERM_IDX["冬至"], jdn(year, 12, 22))
    for back in range(15):
        e = dj - back
        if futou_yuan(e) == 0 and day_gz_index(e) % 5 == 0:
            return e
    return dj


def build_zhirun(epoch_jdn, end_jdn, threshold=9):
    """置闰法定局：以符头连续排三元，超神超过 threshold 日在芒种/大雪后置闰。

    返回 (label: jdn→节气索引, events: [(jdn, 节气索引, drift)])。
    漂移 drift = 标签三元首日 − 实际交节日：>0 接气（标签偏晚）、<0 超神（标签偏早）。
    """
    lab = {}
    events = []
    cur = TERM_IDX["冬至"]
    day = epoch_jdn
    while day <= end_jdn:
        for k in range(15):
            lab[day + k] = cur
        drift = day - term_day(cur, day)
        if cur in (YANG_LAST, YIN_LAST) and drift < -threshold:
            events.append((day, cur, drift))
            for k in range(15):                 # 置闰：重复当前节气三元
                lab[day + 15 + k] = cur
            day += 30
        else:
            day += 15
        cur = (cur + 1) % 24
    return lab, events


def ju_of(term_idx, yuan):
    return YUAN_JU[term_idx][yuan], is_yang_dun(term_idx)


def exp3():
    sec("EXP3  奇门定局：拆补法 vs 置闰法")
    out("拆补法（arts.qimen 现状）：节气取实际视黄经（§4.2 拆补），元取当日符头；两者独立。")
    out("置闰法（本文重建）：以二至为原点、符头连排三元；三元首日比实际交节早 9 日以上（超神过九）")
    out("      则在芒种（阳遁末）/大雪（阴遁末）之后重复一个三元（置闰）。§4.2 只给框架，")
    out("      精确阈值与插入位置各家不一 → ⚠️依据不足，本文以 docs/05 例 5b 为唯一锚点标定。")

    # ---- 锚点 ----
    out("")
    out("[1] 回归锚点 docs/05 例 5：2002-04-07 08:00（JDN 2452372，日柱乙巳，下元）")
    ANCHOR = jdn(2002, 4, 7)
    inst = Instant(2002, 4, 7, 8, 0)
    q_a = qimen(inst)
    lam = inst.solar_longitude
    ti_anchor = int(lam // 15) % 24
    yuan_anchor = qimen_yuan(inst.day_gz)
    lab9, ev9 = build_zhirun(winter_solstice_epoch(1984), ANCHOR + 5, 9)
    ti_z = lab9[ANCHOR]
    ju_z, yang_z = ju_of(ti_z, yuan_anchor)
    out("  拆补：节气=%s 元=%s → %s" % (QIMEN_TERM(ti_anchor), YUAN_NAME(yuan_anchor), q_a["局"]))
    out("  置闰：节气=%s 元=%s → %s遁%d局" % (QIMEN_TERM(ti_z), YUAN_NAME(yuan_anchor),
                                          "阳" if yang_z else "阴", ju_z))
    out("  置闰法在 1984 冬至→2002 的置闰事件：")
    for d, c, dr in ev9:
        out("     %s  %s  漂移 %+d 日" % ("%04d-%02d-%02d" % ymd_from_jdn(d),
                                       QIMEN_TERM(c), dr))
    ck(q_a["局"] == "阳遁7局", "拆补法锚点断言：阳遁 7 局（实测 %s）" % q_a["局"])
    ck(QIMEN_TERM(ti_anchor) == "清明", "拆补法锚点节气 = 清明（实测 %s）" % QIMEN_TERM(ti_anchor))
    ck(QIMEN_TERM(ti_z) == "春分", "置闰法锚点节气 = 春分（滞后未换，实测 %s）" % QIMEN_TERM(ti_z))
    ck((ju_z, yang_z) == (6, True), "置闰法锚点定局 = 阳遁 6 局（实测 %s遁%d）"
       % ("阳" if yang_z else "阴", ju_z))
    ck(q_a["三元"] == "下元" == YUAN_NAME(yuan_anchor), "两法定元一致：符头甲辰 → 下元")
    # 逐宫比对：同一时辰、同阴阳遁，只换局数
    q_b = qimen(inst, force_ju=6)
    diff_cells = [c["宫"] for c, d in zip(q_a["九宫"], q_b["九宫"])
                  if (c["地盘干"], c["天盘干"], c["九星"], c["八门"], c["八神"]) !=
                     (d["地盘干"], d["天盘干"], d["九星"], d["八门"], d["八神"])]
    out("  逐宫比对：%d/9 宫不同 %s" % (len(diff_cells), diff_cells))
    ck(len(diff_cells) == 9, "例 5 两盘九宫无一相同（实测 %d/9）" % len(diff_cells))
    ck((q_a["值符星"], q_a["值使门"]) != (q_b["值符星"], q_b["值使门"]),
       "例 5 两盘值符星/值使门不同：%s·%s vs %s·%s"
       % (q_a["值符星"], q_a["值使门"], q_b["值符星"], q_b["值使门"]))
    # 值符宫 / 值使落宫（宫数→宫名），作为 docs/05 例 5 的逐项回归
    GONG_NAME = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
    out("  拆补盘：值符%s@%s%d、值使%s@%s%d"
        % (q_a["值符星"], GONG_NAME[q_a["值符宫"]], q_a["值符宫"],
           q_a["值使门"], GONG_NAME[q_a["值使落宫"]], q_a["值使落宫"]))
    out("  置闰盘（force_ju=6 复现同盘）：值符%s@%s%d、值使%s@%s%d"
        % (q_b["值符星"], GONG_NAME[q_b["值符宫"]], q_b["值符宫"],
           q_b["值使门"], GONG_NAME[q_b["值使落宫"]], q_b["值使落宫"]))
    ck((q_a["值符宫"], q_a["值使落宫"]) == (9, 2),
       "拆补盘 值符在离9、值使落坤2（实测 %d/%d）" % (q_a["值符宫"], q_a["值使落宫"]))
    ck((q_b["值符宫"], q_b["值使落宫"]) == (8, 4),
       "置闰盘 值符在艮8、值使落巽4（实测 %d/%d）" % (q_b["值符宫"], q_b["值使落宫"]))

    # ---- 阈值/原点敏感性 ----
    out("")
    out("[2] 参数敏感性：能否复现锚点（置闰原点 = 该年冬至前最近的甲/己上元符头）")
    rows = []
    ok_set = {}
    for y0 in (1984, 1986, 1988, 1990, 1995, 2000):
        ep = winter_solstice_epoch(y0)
        row = [str(y0), "%04d-%02d-%02d" % ymd_from_jdn(ep)]
        for th in (6, 9, 12):
            lab, ev = build_zhirun(ep, ANCHOR + 5, th)
            ok = (lab[ANCHOR] == TERM_IDX["春分"])
            ok_set[(y0, th)] = ok
            row.append("%s(闰%d)" % ("春分✓" if ok else "清明✗", len(ev)))
        rows.append(row)
    table(rows, ["原点冬至年", "原点 JDN 日", "阈值6日", "阈值9日", "阈值12日"])
    ck(all(ok_set[(y, t)] for y in (1984, 1986, 1988, 1990, 1995, 2000) for t in (6, 9)),
       "阈值 6/9 日 × 6 个原点全部复现锚点（12 个组合）")
    ck(not any(ok_set[(y, 12)] for y in (1984, 1988, 2000)),
       "阈值 12 日时锚点失败（3 个原点全失败，说明锚点确实对阈值敏感）")
    EPOCH = winter_solstice_epoch(1984)
    TH = 9
    out("  本文取：原点 = 冬至 %d 前最近的甲/己上元符头（JDN %d），阈值 9 日。"
        % (1984, EPOCH))

    # ---- 每日扫描 ----
    out("")
    out("[3] 每日扫描 2015-01-01 – 2030-12-31（每日 12:00 取气）")
    START, END = jdn(2015, 1, 1), jdn(2031, 1, 1)
    lab, events = build_zhirun(EPOCH, END + 5, TH)

    @lru_cache(maxsize=None)
    def ti_at(j):
        y, m, d = ymd_from_jdn(j)
        return int(Instant(y, m, d, 12, 0).solar_longitude // 15) % 24

    def lab_get(j):
        return lab.get(j, lab[max(lab)])
    rows_ev = [["%04d-%02d-%02d" % ymd_from_jdn(d), QIMEN_TERM(c), "%+d" % dr]
               for d, c, dr in events if START <= d < END]
    out("  扫描区间内的置闰事件 %d 次：" % len(rows_ev))
    table(rows_ev, ["置闰日", "本次闰元所附节气", "漂移(日)"])

    n = n_lab = n_ju = n_yang = 0
    run = 0
    maxrun = 0
    runs = []
    per_year = {}
    ygap = []
    t0 = time.time()
    for j in range(START, END):
        y, m, d = ymd_from_jdn(j)
        inst = Instant(y, m, d, 12, 0)
        ti = int(inst.solar_longitude // 15) % 24
        yuan = futou_yuan(j)
        tz = lab[j]
        ju1, y1 = ju_of(ti, yuan)
        ju2, y2 = ju_of(tz, yuan)
        n += 1
        per_year.setdefault(y, [0, 0, 0])
        per_year[y][1] += 1
        differ = False
        if ti != tz:
            n_lab += 1
            differ = True
        if (ju1, y1) != (ju2, y2):
            n_ju += 1
        if y1 != y2:
            n_yang += 1
        if differ:
            per_year[y][0] += 1
            run += 1
            maxrun = max(maxrun, run)
        else:
            if run:
                runs.append((j - run, run))
            run = 0
    if run:
        runs.append((END - run, run))
    dt = time.time() - t0
    out("")
    out("  天数 %d（耗时 %.2fs）" % (n, dt))
    out("  节气标签分歧 %d 天（%.2f%%）；定局（局数或阴阳遁）分歧 %d 天（%.2f%%）"
        % (n_lab, 100.0 * n_lab / n, n_ju, 100.0 * n_ju / n))
    out("  其中阴阳遁整盘反向的 %d 天（%.2f%%）" % (n_yang, 100.0 * n_yang / n))
    out("  分歧段 %d 段，段长分布 %s，最大连续分歧 %d 天"
        % (len(runs), dict(sorted__count([r[1] for r in runs])), maxrun))
    ck(n_lab > 0 and n_ju > 0, "两法确实分歧（标签 %d 天 / 定局 %d 天）" % (n_lab, n_ju))
    ck(maxrun == max(r[1] for r in runs), "最大连续分歧天数 = %d" % maxrun)

    rows = []
    for y in sorted(per_year):
        a, b, _ = per_year[y]
        rows.append([str(y), "%d" % b, "%d" % a, "%.1f%%" % (100.0 * a / b)])
    out("")
    out("  逐年分歧率（看置闰是否造成锯齿）：")
    table(rows, ["年", "天数", "分歧天数", "分歧率"])
    yrs = sorted(per_year)
    rates = [100.0 * per_year[y][0] / per_year[y][1] for y in yrs]
    ck(max(rates) - min(rates) > 5.0,
       "年分歧率不是常数（min %.1f%% / max %.1f%%，极差 %.1f 个百分点）→ 与置闰周期同步"
       % (min(rates), max(rates), max(rates) - min(rates)))

    # 段起点/终点：两法各自的切换日 → 「气变日」（拆补）或「符头元序变日」（置闰）
    cnt = {}
    cnt_end = {}
    n_end_qi = n_end_fu = 0
    for (rj, length) in runs:
        hit = None
        for term_i in range(24):
            if term_day(term_i, rj) == rj:
                hit = TERMS24[term_i]
                break
        if hit is None:
            hit = "符头三元首日（非交节日）"
        cnt[hit] = cnt.get(hit, 0) + 1
        e = rj + length                       # 分歧段结束后第一天 = 后切换的切换日
        if ti_at(e - 1) != ti_at(e):
            n_end_qi += 1
            k = TERMS24[ti_at(e)]
        elif lab_get(e - 1) != lab_get(e):
            n_end_fu += 1
            k = "符头三元首日（非交节日）"
        else:
            k = "其他"
        cnt_end[k] = cnt_end.get(k, 0) + 1
    out("")
    out("  分歧段起点落在哪（共 %d 段）：" % len(runs))
    rows = [[k, "%d" % v] for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])]
    table(rows, ["段起点", "段数"])
    out("  分歧段终点落在哪（共 %d 段）：" % len(runs))
    rows = [[k, "%d" % v] for k, v in sorted(cnt_end.items(), key=lambda kv: -kv[1])]
    table(rows, ["段终点", "段数"])
    nonterm = cnt.get("符头三元首日（非交节日）", 0)
    ck(nonterm > 0 and n_end_qi + n_end_fu == len(runs),
       "分歧段的起点/终点只落在两法各自的切换日（气变日 %d 段 / 符头元序变日 %d 段 / 其余 %d 段）"
       % (n_end_qi, n_end_fu, len(runs) - n_end_qi - n_end_fu))
    ck(len([k for k in cnt_end if k != "其他"]) >= 12,
       "分歧段的终点散布在 %d 个不同节气上 → *不*集中在芒种/大雪附近"
       % len([k for k in cnt_end if k != "其他"]))
    out("")
    out("  说明：每段的长度 = 该节气三元首日与实际交节日的间隔 = |漂移|（最大 %d 日）。" % maxrun)
    out("        分歧不集中于芒种/大雪，而是均匀分布在 24 个交节处；芒种/大雪是**置闰的插入点**，")
    out("        它改变的是漂移的**幅度**（段长），从而让年分歧率呈锯齿。")
    out("        ⚠️逐日扫描每天只取 12:00 的气；交节时刻在 12:00 之后时，按气判断会晚一天，")
    out("        故本表的「气变日」可能比真实交节日晚 1 天（真实排盘须用精确交节时刻）。")
    out("")
    out("结论：拆补 vs 置闰不是「个别日子差一局」，而是约 1/3 的日子定局不同；")
    out("      且其中有 %.2f%% 的日子阴阳遁都相反（两盘方向完全相反）。" % (100.0 * n_yang / n))
    return dict(n=n, n_lab=n_lab, n_ju=n_ju, n_yang=n_yang, maxrun=maxrun,
                runs=len(runs), rate=100.0 * n_ju / n)


def YUAN_NAME(y):
    return ["上元", "中元", "下元"][y]


def QIMEN_TERM(i):
    return TERMS24[i]


def sorted__count(xs):
    d = {}
    for x in xs:
        d[x] = d.get(x, 0) + 1
    return d


# =====================================================================
# EXP4  晚子时归属
# =====================================================================
def exp4():
    sec("EXP4  晚子时归属：day_divide=\"zi23\"（晚子归次日） vs \"zi00\"（00:00 换日）")
    out("core.Instant.__post_init__ 现把 day_divide 收窄为 {zi23, zi00}，其它值抛 ValueError；")
    out("day_jdn 仅当 day_divide == \"zi23\" 且 时≥23 才 +1 日；\"zi00\" 即 00:00 换日（不换日）。")
    e23 = Instant(2020, 6, 15, 23, 30, day_divide="zi23")
    e00 = Instant(2020, 6, 15, 23, 30, day_divide="zi00")
    ck(e23.day_jdn == e00.day_jdn + 1, "zi23 的 day_jdn 比 zi00 大 1 天")
    ck(e23.hour_zhi == e00.hour_zhi == "子",
       "两种口径在 23:30 同属子时（时支不变，时干随日干变）")
    try:
        Instant(2020, 6, 15, 23, 30, day_divide="next")
        bad_rejected = False
    except ValueError:
        bad_rejected = True
    ck(bad_rejected, "非法值 \"next\" 被 ValueError 拒绝（不再静默兜底为 00:00 换日）")
    # 历史写法 "midnight"：__post_init__ 里要做 "midnight" -> "zi00" 的归一，
    # 但 Instant 是 frozen dataclass，直接赋值会抛 FrozenInstanceError（core 缺陷，见本文 §6 BUG-3）。
    mid_state = "ok"
    try:
        mid = Instant(2020, 6, 15, 23, 30, day_divide="midnight")
        if mid.day_divide != "zi00":
            mid_state = "not_normalized"
    except Exception as ex:                     # noqa: BLE001
        mid_state = type(ex).__name__
    out("    历史写法 \"midnight\" 的当前表现：%s" % mid_state)
    ck(mid_state != "not_normalized",
       "\"midnight\" 不会被静默保留为非法值（当前：%s）" % mid_state)

    START, END = jdn(2015, 1, 1), jdn(2031, 1, 1)

    # ---- 附带发现：core.lunar_from_jdn 的「岁锚定」缺陷（已于 2026-11-01 修复）----
    out("")
    out("[0] 附带发现（core.py 缺陷，非本实验口径问题，已修复并转为回归断言）：")
    out("    lunar_from_jdn 原先在「冬至之后、农历年尾」的日期抛 KeyError，")
    out("    使 Instant.lunar 与 arts.ziwei() 对这批日期直接崩溃。修复前 2015–2030 共 30 天必崩。")
    probe = []
    for y in range(2015, 2031):
        for d in range(20, 32):
            j = jdn(y, 12, d)
            if j < END:
                probe.append(j)
    probe += list(range(START, END, 17))          # 全区间每 17 天一抽
    bad = []
    for j in sorted(set(probe)):
        try:
            lunar_from_jdn(j)
        except KeyError as ex:
            bad.append((ymd_from_jdn(j), int(ex.args[0])))
    out("    探测 %d 天（每年 12/20–12/31 全查 + 全区间每 17 天一抽），失败 %d 天"
        % (len(set(probe)), len(bad)))
    out("    样例：%s" % ["%04d-%02d-%02d" % b[0] for b in bad[:8]])
    # 修复后本条转为「回归断言」：必须 0 失败。修复前的期望值是 >0（曾为 30 天）。
    ck(len(bad) == 0, "core.lunar_from_jdn 在 %d 个探测日上抛 KeyError（修复后应为 0）" % len(bad))

    out("")
    out("[1] 逐日全量扫描 2015-01-01 – 2030-12-31 的 23:30（共 5844 天，不依赖农历的项目）")
    n = 0
    diff_day = diff_hour = diff_month = diff_year = diff_kong = 0
    t0 = time.time()
    for j in range(START, END):
        y, m, d = ymd_from_jdn(j)
        a = Instant(y, m, d, 23, 30, day_divide="zi23")
        b = Instant(y, m, d, 23, 30, day_divide="zi00")
        pa, pb = a.pillars(), b.pillars()
        n += 1
        if pa["日柱"] != pb["日柱"]:
            diff_day += 1
        if pa["时柱"] != pb["时柱"]:
            diff_hour += 1
        if pa["月柱"] != pb["月柱"]:
            diff_month += 1
        if pa["年柱"] != pb["年柱"]:
            diff_year += 1
        if a.day_xun_kong() != b.day_xun_kong():
            diff_kong += 1
    dt = time.time() - t0
    out("  耗时 %.2fs；24 小时中晚子时占 1/12 = %.2f%%。" % (dt, 100.0 / 12))
    rows = [
        ["日柱", "%d" % diff_day, "%.2f%%" % (100.0 * diff_day / n), "只换日 → 必不同"],
        ["时柱", "%d" % diff_hour, "%.2f%%" % (100.0 * diff_hour / n), "时干随日干（五鼠遁）"],
        ["月柱", "%d" % diff_month, "%.2f%%" % (100.0 * diff_month / n), "节气月建不随日变"],
        ["年柱", "%d" % diff_year, "%.2f%%" % (100.0 * diff_year / n), "立春换年不随日变"],
        ["日旬空", "%d" % diff_kong, "%.2f%%" % (100.0 * diff_kong / n), "旬首变则两位空亡变"],
    ]
    table(rows, ["项目", "不同天数", "占 5844 天", "机制"])
    ck(diff_day == n, "日柱 100%% 不同（%d/%d）" % (diff_day, n))
    ck(diff_hour == n, "时柱 100%% 不同（%d/%d）" % (diff_hour, n))
    ck(diff_month == 0, "月柱 0 天不同（节气月建口径下与换日无关）")
    ck(diff_year == 0, "年柱 0 天不同（year_divide=lichun 口径下与换日无关）")
    ck(0 < diff_kong < n * 0.25, "日旬空只在 %d 天（%.1f%%）不同——靠近旬界才翻转"
       % (diff_kong, 100.0 * diff_kong / n))

    out("")
    step2 = 23          # 与 10（日干周期）、12（地支周期）、60（六十甲子）互素，避免抽样混叠
    out("[2] 农历相关项（抽样步长 %d 天；%d 与 10/12/60 互素，不会与干支周期对齐）"
        % (step2, step2))
    samp2 = diff_lunar = diff_y2 = 0
    flip_days = []
    for j in range(START, END, step2):
        y, m, d = ymd_from_jdn(j)
        a = Instant(y, m, d, 23, 30, day_divide="zi23")
        b = Instant(y, m, d, 23, 30, day_divide="zi00")
        la, lb = lunar_safe(a), lunar_safe(b)
        if la is None or lb is None:
            continue
        samp2 += 1
        if la != lb:
            diff_lunar += 1
        a2 = Instant(y, m, d, 23, 30, day_divide="zi23", year_divide="lunar")
        b2 = Instant(y, m, d, 23, 30, day_divide="zi00", year_divide="lunar")
        try:
            pa, pb = a2.pillars(), b2.pillars()
        except KeyError:
            continue
        if pa["年柱"] != pb["年柱"]:
            diff_y2 += 1
            flip_days.append(j)
            out("     %04d-%02d-%02d 23:30  year_divide=lunar 时年柱 %s → %s"
                % (y, m, d, pb["年柱"], pa["年柱"]))
    out("     农历日（年/月/日/闰标记）不同：%d/%d" % (diff_lunar, samp2))
    ck(diff_lunar == samp2,
       "农历日在 %d 个抽样日上 100%% 不同（晚子时把农历日整体进位到次日）" % samp2)
    # 结构校验：凡 year_divide=lunar 翻转的日子，其次日必为正月初一
    struct_ok = True
    for j in flip_days:
        nx = lunar_safe(Instant(*ymd_from_jdn(j + 1), 0, 30, day_divide="zi00"))
        struct_ok = struct_ok and nx is not None and nx[1] == 1 and nx[2] == 1
    ck(struct_ok and diff_y2 <= 3,
       "year_divide=lunar 口径下年柱只在春节前夜翻转（实测 %d 天，次日均为正月初一）" % diff_y2)

    out("")
    out("[3] 盘面影响：奇门逐日全量扫描（%d 天 × 2 口径）；紫微/六爻抽样（步长 37）"
        % (END - START))
    n_ju = n_zs = n_ss = n_yuan = n_lab = 0
    fens = 0
    for j in range(START, END):
        y, m, d = ymd_from_jdn(j)
        a = Instant(y, m, d, 23, 30, day_divide="zi23")
        b = Instant(y, m, d, 23, 30, day_divide="zi00")
        qa, qb = qimen(a), qimen(b)
        if qa["局"] != qb["局"]:
            n_ju += 1
        if qa["三元"] != qb["三元"]:
            n_yuan += 1
        if qa["节气"] != qb["节气"]:
            n_lab += 1
        if (qa["值符星"], qa["值使门"]) != (qb["值符星"], qb["值使门"]):
            n_zs += 1
        if (qa["旬空"], qa["驿马宫"]) != (qb["旬空"], qb["驿马宫"]):
            n_ss += 1
        # 结构判据：符头变 ⇔ 次日日干为甲或己（日干序 %5 == 4）
        if (day_gz_index(j) % 10) % 5 == 4:
            fens += 1
    nq = END - START
    out("  奇门（全量 %d 天）：局不同 %d 天（%.2f%%）、三元不同 %d 天、节气标签不同 %d 天、"
        "值符/值使不同 %d 天" % (nq, n_ju, 100.0 * n_ju / nq, n_yuan, n_lab, n_zs))
    out("  结构判据「次日日干为甲/己」共 %d 天（%.2f%%）" % (fens, 100.0 * fens / nq))
    ck(n_ju == fens,
       "奇门局不同的天数 =「次日日干为甲/己」的天数（%d = %d）：符头变则元变则局变" % (n_ju, fens))
    ck(n_yuan == fens, "奇门三元不同的天数同上（%d）——元由日柱符头决定" % n_yuan)
    ck(n_lab == 0, "奇门节气标签不同 0 天（节气只由视黄经决定，与换日无关）")
    ck(n_zs == nq, "奇门值符/值使 %d/%d 全部不同（随旬首→时干支变）" % (n_zs, nq))

    out("")
    step3 = 37
    za_s = zb_s = ming_s = lunar_s = daychen_s = bengua_s = 0
    ming_why_ok = True
    samp = 0
    zskip = 0
    for j in range(START, END, step3):
        y, m, d = ymd_from_jdn(j)
        a = Instant(y, m, d, 23, 30, day_divide="zi23")
        b = Instant(y, m, d, 23, 30, day_divide="zi00")
        try:
            za, zb = ziwei(a), ziwei(b)
        except KeyError:
            zskip += 1
            continue
        samp += 1
        if za["紫微"] != zb["紫微"]:
            za_s += 1
        if (za["命宫"], za["身宫"]) != (zb["命宫"], zb["身宫"]):
            ming_s += 1
            la, lb = lunar_safe(a), lunar_safe(b)
            months_differ = la is not None and lb is not None and (la[1] != lb[1] or la[3] != lb[3])
            ming_why_ok = ming_why_ok and months_differ
        if za["农历"] != zb["农历"]:
            lunar_s += 1
        la, lb = liuyao(a), liuyao(b)
        if la["日辰"] != lb["日辰"]:
            daychen_s += 1
        if la["本卦"] != lb["本卦"]:
            bengua_s += 1
    out("  紫微/六爻抽样 %d 个时点（步长 %d；另 %d 个因 core.py 崩溃跳过）"
        % (samp, step3, zskip))
    rows = [
        ["紫微·紫微星位置", "%d/%d" % (za_s, samp), "%.1f%%" % (100.0 * za_s / samp)],
        ["紫微·命宫或身宫变化", "%d/%d" % (ming_s, samp), "%.1f%%" % (100.0 * ming_s / samp)],
        ["紫微·农历日期串", "%d/%d" % (lunar_s, samp), "%.1f%%" % (100.0 * lunar_s / samp)],
        ["六爻·日辰", "%d/%d" % (daychen_s, samp), "%.1f%%" % (100.0 * daychen_s / samp)],
        ["六爻·本卦", "%d/%d" % (bengua_s, samp), "%.1f%%" % (100.0 * bengua_s / samp)],
    ]
    table(rows, ["盘面要素", "不同(抽样)", "比例"])
    ck(za_s >= samp * 0.85, "紫微星位置 %d/%d 不同（随农历日移动）" % (za_s, samp))
    ck(lunar_s == samp, "紫微回显的农历日期串 %d/%d 全部不同" % (lunar_s, samp))
    ck(daychen_s == samp, "六爻日辰 %d/%d 全部不同（日辰=日柱）" % (daychen_s, samp))
    ck(bengua_s == samp,
       "六爻/梅花时间起卦的本卦 %d/%d 全部不同（起卦用农历日，晚子时已进位）" % (bengua_s, samp))
    ck(ming_why_ok and ming_s < samp * 0.15,
       "紫微命宫/身宫只在 %d/%d 个时点变化，且都因农历月跨月（m_idx 变）而非时支变"
       % (ming_s, samp))
    out("")
    out("结论：晚子时口径不改变 年柱/月柱（立春与节气月建口径下）、不改变 紫微命宫/身宫（%.1f%% 相同）、"
        % (100.0 * (samp - ming_s) / samp))
    out("      不改变 奇门节气标签；它改变的是 日柱→时柱→旬空→日辰→农历日→梅花/六爻本卦→")
    out("      紫微星与日系杂曜→奇门三元与整盘的一小部分（%.0f%% 的日子局数不同）。"
        % (100.0 * n_ju / nq))
    out("      可忽略的场合：只用到年/月柱；只用紫微时系星与命身宫；奇门只看节气不看局。")


# =====================================================================
# main
# =====================================================================
def main():
    t0 = time.time()
    out("docs/10-流派口径差异实验.md —— 可复现实验输出")
    out("生成时间基准：python %s" % os.path.basename(__file__))
    out("Python %s" % sys.version.split()[0])
    exp1()
    exp2()
    r3 = exp3()
    exp4()
    sec("汇总")
    out("断言：PASS %d / FAIL %d" % (PASS_N[0], FAIL_N[0]))
    out("EXP3 关键数字：扫描 %d 天，定局分歧 %d 天（%.2f%%），最大连续分歧 %d 天，分歧段 %d 段"
        % (r3["n"], r3["n_ju"], r3["rate"], r3["maxrun"], r3["runs"]))
    out("总耗时 %.1fs" % (time.time() - t0))
    text = "\n".join(LOG)
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    for line in LOG:
        print(line)
    print("\n[写入] %s（%d 行）" % (OUT, len(LOG)))
    print("PASS %d  FAIL %d" % (PASS_N[0], FAIL_N[0]))
    return 0 if FAIL_N[0] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
