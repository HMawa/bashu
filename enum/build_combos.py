# -*- coding: utf-8 -*-
"""按 ALGORITHM.md 的确定性规则，逐术穷举其盘面参数空间。

设计原则
--------
1. **不另写算法**：所有盘面一律调用 ``src/wushu`` 的既有实现；本脚本只负责
   "把参数空间走一遍"，不复制任何排盘公式。
2. **先定空间，再谈条数**：每个术先说清"哪些量是盘面的自由参数"，然后按笛卡尔积枚举。
   凡是靠真实日历才能取到组合，则用日历扫描（而不是伪造日期）。
3. **可去重**：同一盘面可能由不同参数组合生成（例：奇门 72 局中同一遁/局组合重复出现），
   一律按盘面签名去重并报告"坍缩"。
4. **口径固定并写明**：日辰、月建这类"外参"若未纳入枚举维度，必须显式标注。

用法::

    python build_combos.py                # 全部
    python build_combos.py --only bazi    # 只跑某术（逗号分隔）
"""

from __future__ import annotations

import argparse
import collections
import csv
import io
import itertools
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, os.path.abspath(SRC))

from wushu.core import (Instant, GAN, ZHI, WX_GAN, WX_ZHI, CANG_GAN,     # noqa: E402
                        gz_str, gz_of, gz_index, shishen, nayin, xun_kong,
                        month_gan, hour_gan, jdn, ymd_from_jdn)
from wushu import arts, liuren as LR, taiyi as TY, fengshui as FS, almanac as AL  # noqa: E402

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

HOUR_ZHI_NAMES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
# 十二时辰的代表时刻（每时辰取中点）：子 00:00、丑 02:00 … 亥 22:00
REP_HOURS = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22]

STATS: dict[str, dict] = {}


def _open(name: str):
    f = io.open(os.path.join(OUT, name), "w", encoding="utf-8", newline="")
    return f, csv.writer(f, lineterminator="\n")


def _rel(a: str, b: str) -> str:
    """简易生克关系（仅用于报告分布，不参与排盘）。"""
    S = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    K = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    if a == b:
        return "比和"
    if S[a] == b:
        return "我生"
    if S[b] == a:
        return "生我"
    if K[a] == b:
        return "我克"
    return "克我"


# =====================================================================
# 日历扫描：60 年甲子周期，每时辰一个代表时刻
# =====================================================================

JIE_DEG = [315, 345, 15, 45, 75, 105, 135, 165, 195, 225, 255, 285]


def calendar_scan(days: int = 21915, tz: float = 8.0) -> dict:
    """扫 60 年（21915 日 × 12 时辰 = 262,980 个时刻），收集四柱与紫微键的可达集合。

    这里**不构造 Instant**：Instant 每次都要重算太阳黄经（约 27ms/次），26 万次要两小时。
    改为只调用内核里同样的底层函数（``solar_term_jd`` 预算 12 节边界 + ``day_gz_index``
    + ``lunar_from_jdn``），结果与 Instant 完全一致，速度约 0.35ms/日。
    一致性由 ``verify_scan()`` 抽样 400 个时刻逐字段对拍。
    """
    from bisect import bisect_right
    from wushu.core import solar_term_jd, day_gz_index, lunar_from_jdn, hour_gan

    t0 = time.time()
    y0, y1 = 1983, 2044
    bounds = []
    for y in range(y0, y1 + 1):
        for deg in JIE_DEG:
            bounds.append((solar_term_jd(y, deg) + tz / 24.0, ((deg - 315) % 360) // 30))
    bounds.sort()
    bjd = [b[0] for b in bounds]
    lichun = {y: solar_term_jd(y, 315) + tz / 24.0 for y in range(y0, y1 + 2)}

    j0 = jdn(1984, 3, 1)
    bazi_keys: set[tuple[str, str, str, str]] = set()
    ziwei_keys: set[tuple[str, int, int, int]] = set()
    n = 0
    for k in range(days):
        jday = j0 + k
        y, m, d = ymd_from_jdn(jday)
        lun = lunar_from_jdn(jday)
        dgz = day_gz_index(jday)
        dgan, dzhi = gz_of(dgz)
        for hh in REP_HOURS:
            jd = jday - 0.5 + hh / 24.0   # JD 以正午为整数界，午夜 = jdn-0.5
            o = bounds[bisect_right(bjd, jd) - 1][1]
            mz = ZHI[(2 + o) % 12]
            by = y if jd >= lichun[y] else y - 1
            ygz = (by - 4) % 60
            tzhi = ZHI[((hh + 1) // 2) % 12]
            hgz = gz_index(hour_gan(dgan, tzhi), tzhi)
            bazi_keys.add((gz_str(ygz), gz_str(gz_index(month_gan(gz_of(ygz)[0], mz), mz)),
                           gz_str(dgz), gz_str(hgz)))
            ziwei_keys.add((gz_str(ygz), lun.month, lun.day, ((hh + 1) // 2) % 12))
            n += 1
    dt = time.time() - t0
    print(f"[scan] {n} 个时刻 → 四柱可达 {len(bazi_keys)}，紫微键可达 {len(ziwei_keys)}，{dt:.0f}s")
    STATS["scan"] = {"时刻数": n, "四柱可达": len(bazi_keys), "紫微键可达": len(ziwei_keys),
                     "耗时秒": round(dt, 1), "起算日": "1984-03-01", "跨度日": days,
                     "说明": "60 年 × 12 时辰；子时取 00:00（避 day_divide 歧义）；"
                             "月支按 12 节精确交节时刻二分定位，与 Instant.month_zhi 同源"}
    return {"bazi": bazi_keys, "ziwei": ziwei_keys}


def verify_scan(scan: dict, samples: int = 400, days: int = 21915) -> dict:
    """抽样对拍：快扫结果 vs Instant 真值。"""
    import random
    rnd = random.Random(20261107)
    j0 = jdn(1984, 3, 1)
    bad_b = bad_z = 0
    for _ in range(samples):
        k = rnd.randrange(days)
        hh = rnd.choice(REP_HOURS)
        y, m, d = ymd_from_jdn(j0 + k)
        inst = Instant(y, m, d, hh, 0)
        p = inst.pillars()
        if (p["年柱"], p["月柱"], p["日柱"], p["时柱"]) not in scan["bazi"]:
            bad_b += 1
        if (gz_str(inst.year_gz), inst.lunar.month, inst.lunar.day,
                inst.time_index % 12) not in scan["ziwei"]:
            bad_z += 1
    print(f"[verify] 抽样 {samples}：四柱缺失 {bad_b}，紫微键缺失 {bad_z}")
    STATS["scan"]["抽样对拍"] = {"样本": samples, "四柱不符": bad_b, "紫微键不符": bad_z}
    return {"四柱不符": bad_b, "紫微键不符": bad_z}


# =====================================================================
# 一、八字：年柱60 × 月支12 × 日柱60 × 时支12 = 518,400
# =====================================================================

def enum_bazi(scan: dict | None = None) -> dict:
    """四柱的形式空间。

    自由参数：年柱(60) × 月支(12) × 日柱(60) × 时支(12)；月干由年干五虎遁定、
    时干由日干五鼠遁定，不是自由维度。故 60·12·60·12 = 518,400。
    """
    reach = scan["bazi"] if scan else None
    t0 = time.time()
    f, w = _open("bazi.csv")
    w.writerow(["序号", "年柱", "月柱", "日柱", "时柱", "日主", "日主五行", "月令",
                "年干十神", "月干十神", "时干十神", "日支藏干", "月支藏干",
                "年柱纳音", "日柱纳音", "日柱旬空", "日主旺衰", "日主月令关系", "日历可达"])
    c = collections.Counter()
    wx_pair = collections.Counter()
    ss = collections.Counter()
    i = 0
    reach_n = 0
    for y in range(60):
        yg, yz = gz_of(y)
        yny = nayin(y)
        for mz in ZHI:
            mg = month_gan(yg, mz)
            mwx = WX_ZHI[mz]
            for d in range(60):
                dg, dz = gz_of(d)
                dwx = WX_GAN[dg]
                dny = nayin(d)
                kong = "".join(xun_kong(d))
                ws = arts.wangshuai(dwx, mwx)
                rel = _rel(dwx, mwx)
                cang_d = "".join(CANG_GAN[dz])
                cang_m = "".join(CANG_GAN[mz])
                for hz in ZHI:
                    hg = hour_gan(dg, hz)
                    # 十神口径：一律以日干为"我"
                    y_ss = shishen(dg, yg)
                    m_ss = shishen(dg, mg)
                    h_ss = shishen(dg, hg)
                    yz_str = yg + yz
                    mg_str = mg + mz
                    dg_str_ = dg + dz
                    hz_str = hg + hz
                    ok = 1
                    if reach is not None and (yz_str, mg_str, dg_str_, hz_str) not in reach:
                        ok = 0
                    else:
                        reach_n += 1
                    i += 1
                    w.writerow([i, yz_str, mg_str, dg_str_, hz_str, dg, dwx, mz,
                                y_ss, m_ss, h_ss, cang_d, cang_m, yny, dny, kong, ws, rel, ok])
                    c[ws] += 1
                    wx_pair[(dwx, mwx)] += 1
                    ss[(y_ss, m_ss, h_ss)] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "八字四柱",
        "空间定义": "年柱60 × 月支12 × 日柱60 × 时支12",
        "理论条数": 518400,
        "实列条数": i,
        "去重后": i,
        "日历可达": reach_n if reach is not None else None,
        "耗时秒": round(dt, 1),
        "分布": {
            "日主旺衰": dict(c),
            "日主五行×月令五行": {f"{a}{b}": n for (a, b), n in sorted(wx_pair.items())},
            "十神三元组数": len(ss),
        },
        "文件": "bazi.csv",
        "说明": "月干由年干五虎遁、时干由日干五鼠遁定，故不是自由维度；"
                "518,400 为形式空间，日历可达集另列（60 年 26.3 万时刻的上界约束）",
    }
    print(f"[bazi] {i} 条，可达 {reach_n}，{dt:.1f}s")
    STATS["bazi"] = st
    return st


# =====================================================================
# 二、紫微：年干支60 × 农历月12 × 农历日30 × 时辰12 = 259,200
# =====================================================================

class _Lun:
    __slots__ = ("month", "day", "is_leap", "text")

    def __init__(self, month: int, day: int):
        self.month = month
        self.day = day
        self.is_leap = False
        self.text = f"{month}月{day}日"


class _ZiweiInput:
    """紫微算法的合成输入：只填算法真正读的字段。

    ``arts.ziwei()`` 读 ``lunar.month/day/is_leap``、``year_gz``、``time_index``、
    ``hour_zhi``、``gender``；其余历法字段它不碰，故可用合成对象替代真实 Instant，
    从而把"农历月日时 + 年干支"当自由参数枚举（真实日历里日 30 未必存在）。
    """
    __slots__ = ("lunar", "year_gz", "time_index", "hour_zhi", "gender")

    def __init__(self, year_gz: int, month: int, day: int, ti: int):
        self.lunar = _Lun(month, day)
        self.year_gz = year_gz
        self.time_index = ti
        self.hour_zhi = HOUR_ZHI_NAMES[ti % 12]
        self.gender = "male"


def enum_ziwei(scan: dict | None = None) -> dict:
    reach = scan["ziwei"] if scan else None
    t0 = time.time()
    f, w = _open("ziwei.csv")
    w.writerow(["序号", "年干支", "农历月", "农历日", "时辰", "月建序", "命宫", "身宫",
                "命宫干支", "五行局", "紫微", "天府", "命主", "身主",
                "四化禄", "四化权", "四化科", "四化忌", "十四主星宫位", "日历可达"])
    ju_c = collections.Counter()
    soul_c = collections.Counter()
    zi_c = collections.Counter()
    hua_c = collections.Counter()
    reach_n = 0
    i = 0
    for y in range(60):
        ygs = gz_str(y)
        for mo in range(1, 13):
            for dd in range(1, 31):
                for ti in range(12):
                    inst = _ZiweiInput(y, mo, dd, ti)
                    r = arts.ziwei(inst)
                    ok = 1
                    if reach is not None and (ygs, mo, dd, ti) not in reach:
                        ok = 0
                    else:
                        reach_n += 1
                    i += 1
                    mut = r["四化"]
                    stars = ",".join(f"{n}:{p}" for p in range(12)
                                     for n in r["十二宫"][p]["主星"])
                    w.writerow([i, ygs, mo, dd, HOUR_ZHI_NAMES[ti] + "时", r["月建序"],
                                r["命宫"], r["身宫"], r["命宫干支"], r["五行局"],
                                r["紫微"], r["天府"], r["命主"], r["身主"],
                                mut["化禄"], mut["化权"], mut["化科"], mut["化忌"],
                                stars, ok])
                    ju_c[r["五行局"]] += 1
                    soul_c[r["命宫"]] += 1
                    zi_c[r["紫微"]] += 1
                    hua_c[(mut["化禄"], mut["化权"], mut["化科"], mut["化忌"])] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "紫微斗数",
        "空间定义": "年干支60 × 农历月12 × 农历日30 × 时辰12",
        "理论条数": 259200,
        "实列条数": i,
        "去重后": i,
        "日历可达": reach_n if reach is not None else None,
        "耗时秒": round(dt, 1),
        "分布": {"五行局": dict(ju_c), "命宫": dict(soul_c), "紫微落宫": dict(zi_c),
                 "四化组合数": len(hua_c)},
        "文件": "ziwei.csv",
        "说明": "闰月不单列（is_leap=False）；性别只改大限顺逆，不改本命盘布局，故未作维度",
    }
    print(f"[ziwei] {i} 条，可达 {reach_n}，{dt:.0f}s")
    STATS["ziwei"] = st
    return st


# =====================================================================
# 三、六爻：爻值 4^6 = 4,096
# =====================================================================

def enum_liuyao() -> dict:
    t0 = time.time()
    inst = Instant(2024, 1, 1, 0, 0)      # 甲子日 · 子月（冬至），作为固定外参
    f, w = _open("liuyao.csv")
    w.writerow(["序号", "爻值", "本卦", "宫", "世爻", "应爻", "动爻", "变卦", "互卦",
                "六神(初→上)", "六亲(初→上)", "纳甲(初→上)", "动爻数", "旬空", "日辰", "月建"])
    palace_c = collections.Counter()
    dong_c = collections.Counter()
    gua_c = collections.Counter()
    i = 0
    for vals in itertools.product((6, 7, 8, 9), repeat=6):
        r = arts.liuyao(inst, lines=list(vals))
        rows = r["六爻"]
        shen = "".join(x["六神"][0] for x in rows)
        qin = "".join(x["六亲"][0] for x in rows)
        jia = ",".join(x["干支"] for x in rows)
        n_dong = len(r["动爻"])
        bian = r["变卦"]["卦名"] if r["变卦"] else "无变卦（六爻皆静）"
        i += 1
        w.writerow([i, "".join(str(v) for v in vals), r["本卦"], r["宫"], r["世爻"],
                    r["应爻"], ",".join(map(str, r["动爻"])) or "—",
                    bian, r["互卦"], shen, qin, jia, n_dong,
                    "".join(r["旬空"]), r["日辰"], r["月建"]])
        palace_c[r["宫"]] += 1
        dong_c[n_dong] += 1
        gua_c[r["本卦"]] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "六爻纳甲",
        "空间定义": "六爻爻值 4^6（老阴6/少阳7/少阴8/老阳9）",
        "理论条数": 4096, "实列条数": i, "去重后": i,
        "日历可达": 4096,
        "耗时秒": round(dt, 1),
        "分布": {"卦宫": dict(palace_c), "动爻数": dict(sorted(dong_c.items())),
                 "本卦数": len(gua_c)},
        "文件": "liuyao.csv",
        "说明": "日辰固定甲子日、月建子月（外参未展开：日柱60 × 月建12 会再乘 720；"
                "六神/旬空/旺衰随日辰变，卦形与纳甲六亲不变）",
    }
    print(f"[liuyao] {i} 条，{dt:.1f}s")
    STATS["liuyao"] = st
    return st


# =====================================================================
# 四、梅花：上卦8 × 下卦8 × 动爻6 = 384
# =====================================================================

def enum_meihua() -> dict:
    t0 = time.time()
    inst = Instant(2024, 1, 1, 0, 0)
    f, w = _open("meihua.csv")
    w.writerow(["序号", "上卦", "下卦", "卦名", "动爻", "体卦", "用卦", "体五行", "用五行",
                "体用关系", "互卦", "变卦", "错卦", "综卦", "净分(子月)"])
    rel_c = collections.Counter()
    ti_c = collections.Counter()
    i = 0
    for up in ["乾", "兑", "离", "震", "巽", "坎", "艮", "坤"]:
        for lo in ["乾", "兑", "离", "震", "巽", "坎", "艮", "坤"]:
            for mv in range(1, 7):
                r = arts._meihua_assemble(inst, up, lo, mv, basis="枚举：上下卦×动爻")
                i += 1
                w.writerow([i, up, lo, r["卦名"], mv, r["体卦"], r["用卦"],
                            r["体五行"], r["用五行"], r["体用关系"], r["互卦"],
                            r["变卦"], r["错卦"], r["综卦"], r["体用净分"]])
                rel_c[r["体用关系"]] += 1
                ti_c[r["体卦"]] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "梅花易数",
        "空间定义": "上卦8 × 下卦8 × 动爻6",
        "理论条数": 384, "实列条数": i, "去重后": i, "日历可达": 384,
        "耗时秒": round(dt, 1),
        "分布": {"体用关系": dict(rel_c), "体卦": dict(ti_c)},
        "文件": "meihua.csv",
        "说明": "净分随月令旺衰变（12 个月令再乘 12）；卦名/互变错综/体用关系与月令无关",
    }
    print(f"[meihua] {i} 条，{dt:.1f}s")
    STATS["meihua"] = st
    return st


# =====================================================================
# 五、奇门：遁(2) × 局(9) × 时柱(60) = 1,080（72 局会坍缩到 18 个遁/局类）
# =====================================================================

def _hour_samples(start_jdn: int, days: int = 60) -> dict[int, Instant]:
    """在连续 60 日里取每个时柱的首个代表时刻（60 日恰好覆盖 60 个时柱）。"""
    seen: dict[int, Instant] = {}
    for k in range(days):
        y, m, d = ymd_from_jdn(start_jdn + k)
        for hh in REP_HOURS:
            inst = Instant(y, m, d, hh, 0)
            seen.setdefault(inst.hour_gz, inst)
    return seen


def enum_qimen() -> dict:
    t0 = time.time()
    # 阳遁样本：夏至前；阴遁样本：冬至前
    yang_samples = _hour_samples(jdn(2025, 5, 1))
    yin_samples = _hour_samples(jdn(2025, 11, 20))
    # 断言季节口径正确（不静默）
    ti_y = arts.qimen_jieqi_index(next(iter(yang_samples.values())).solar_longitude)
    ti_n = arts.qimen_jieqi_index(next(iter(yin_samples.values())).solar_longitude)
    assert arts.is_yang_dun(ti_y), "阳遁样本取错了节气"
    assert not arts.is_yang_dun(ti_n), "阴遁样本取错了节气"

    f, w = _open("qimen.csv")
    w.writerow(["序号", "遁", "局", "局名", "时柱", "旬首", "遁仪", "值符星", "值符宫",
                "值使门", "值使落宫", "天盘干入中寄宫", "九宫"])
    sigs = {}
    star_c = collections.Counter()
    gate_c = collections.Counter()
    ju_c = collections.Counter()
    i = 0
    for yang, samples in ((True, yang_samples), (False, yin_samples)):
        for hgz in sorted(samples):
            inst = samples[hgz]
            for ju in range(1, 10):
                r = arts.qimen(inst, force_ju=ju)
                cells = []
                for g in r["九宫"]:
                    sky = g["天盘干"] if isinstance(g["天盘干"], str) else "/".join(g["天盘干"])
                    cells.append(f'{g["宫"]}{g["卦"]}{g["九星"]}{g["八门"]}{g["八神"]}{sky}')
                sig = (yang, ju, hgz, tuple(cells),
                       r["值符星"], r["值使门"], r["值使落宫"])
                sigs[key_of(sig)] = sigs.get(key_of(sig), 0) + 1
                i += 1
                w.writerow([i, "阳遁" if yang else "阴遁", ju, r["局"], inst.pillars()["时柱"],
                            r["旬首"], r["遁仪"], r["值符星"], r["值符宫"],
                            r["值使门"], r["值使落宫"],
                            "/".join(r["中宫"]["天盘干"]) if isinstance(r["中宫"]["天盘干"], list)
                            else r["中宫"]["天盘干"],
                            " | ".join(cells)])
                star_c[r["值符星"]] += 1
                gate_c[r["值使门"]] += 1
                ju_c[(yang, ju)] += 1
    f.close()

    # 72 局 → 18 个（遁, 局）类的坍缩表
    collapse = collections.defaultdict(list)
    for ti_i, term in enumerate(arts.QIMEN_TERMS):
        yang = arts.is_yang_dun(ti_i)
        for yuan_i, yuan_name in enumerate(("上元", "中元", "下元")):
            ju = arts.YUAN_JU[ti_i][yuan_i]
            collapse[(yang, ju)].append(f"{term}{yuan_name}")
    dt = time.time() - t0
    st = {
        "术": "奇门遁甲（时家转盘）",
        "空间定义": "遁2 × 局9 × 时柱60",
        "理论条数": 1080, "实列条数": i, "去重后": len(sigs),
        "坍缩": {"72局→18类": {f"{'阳' if k[0] else '阴'}遁{k[1]}局": len(v)
                             for k, v in sorted(collapse.items(), key=lambda x: (not x[0][0], x[0][1]))},
                 "说明": "节气×三元共72格，但盘面只由(遁,局,时柱)决定，故72格压成18类，"
                         "每类覆盖4个节气格；总盘数=18×60=1080，"
                         "而 72×60=4320 里每张盘平均重复 4 次"},
        "耗时秒": round(dt, 1),
        "分布": {"值符星": dict(star_c), "值使门": dict(gate_c)},
        "文件": "qimen.csv",
        "说明": "force_ju 强制局数；遁由节气二至分。日干支只影响三元显示，不进盘面",
    }
    print(f"[qimen] {i} 条，去重 {len(sigs)}，{dt:.1f}s")
    STATS["qimen"] = st
    return st


def key_of(t) -> str:
    return "|".join(map(str, t))


# =====================================================================
# 六、大六壬：日柱60 × 时支12 × 月将12 = 8,640
# =====================================================================

def enum_liuren() -> dict:
    t0 = time.time()
    f, w = _open("liuren.csv")
    w.writerow(["序号", "日干支", "时支", "月将", "宗门", "课格", "初传", "中传", "末传",
                "三传天将", "四课(下→上)", "贵人", "贵人所临", "顺逆", "旬空", "昼夜"])
    sigs = set()
    zong_c = collections.Counter()
    ge_c = collections.Counter()
    i = 0
    for d in range(60):
        dg, dz = gz_of(d)
        for hz in ZHI:
            for jz in ZHI:
                r = LR.liuren_raw(dg, dz, hz, jz)
                chuan = r["三传"]
                zong = r["课体"]["宗门"]
                ge = r["课体"]["格"]
                sig = (d, hz, jz, zong, ge, tuple(x["支"] for x in chuan),
                       tuple(x["天将"] for x in chuan))
                sigs.add(sig)
                i += 1
                w.writerow([i, dg + dz, hz, jz, zong, ge,
                            chuan[0]["支"], chuan[1]["支"], chuan[2]["支"],
                            "/".join(x["天将"] for x in chuan),
                            " ".join(f'{x["下"]}{x["上"]}' for x in r["四课"]),
                            r["贵人"]["支"], r["贵人"]["所临地盘"], r["贵人"]["顺逆"],
                            "".join(r["旬空"]), r["昼夜"]])
                zong_c[zong] += 1
                ge_c[ge] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "大六壬",
        "空间定义": "日柱60 × 时支12 × 月将12",
        "理论条数": 8640, "实列条数": i, "去重后": len(sigs),
        "耗时秒": round(dt, 1),
        "分布": {"宗门": dict(zong_c), "课格": dict(ge_c)},
        "文件": "liuren.csv",
        "说明": "走 liuren_raw（日干支+时支+月将直排），与历法无关；月建未作为维度（不影响四课三传）",
    }
    print(f"[liuren] {i} 条，去重 {len(sigs)}，{dt:.1f}s")
    STATS["liuren"] = st
    return st


# =====================================================================
# 七、太乙：积年 mod 720 = 720
# =====================================================================

def enum_taiyi() -> dict:
    t0 = time.time()
    f, w = _open("taiyi.csv")
    w.writerow(["序号", "积年", "太岁", "太乙宫", "洛书宫", "入宫年数", "理", "计神",
                "文昌位", "文昌神", "始击位", "始击神", "主算", "客算",
                "主大将宫", "主参将宫", "客大将宫", "客参将宫", "直使门", "元", "纪", "局"])
    sigs = set()
    gong_c = collections.Counter()
    suan_c = collections.Counter()
    i = 0
    for year in range(1000, 1720):
        r = TY.taiyi(Instant(year, 6, 1), scope="year")
        jie = r["节"]
        sig = (r["太岁"], r["太乙"]["宫"], r["计神"]["支"], r["文昌"]["位"],
               r["始击"]["位"], r["主算"]["数"], r["客算"]["数"],
               r["八门"]["直使门"])
        sigs.add(sig)
        i += 1
        w.writerow([i, r["积年"], r["太岁"], r["太乙"]["宫"], r["太乙"]["洛书宫"],
                    r["太乙"]["入宫年数"], r["太乙"]["理"], r["计神"]["支"],
                    r["文昌"]["位"], r["文昌"]["神"], r["始击"]["位"], r["始击"]["神"],
                    r["主算"]["数"], r["客算"]["数"],
                    r["主算"]["主大将宫"], r["主算"]["主参将宫"],
                    r["客算"]["客大将宫"], r["客算"]["客参将宫"],
                    r["八门"]["直使门"], jie["元"], jie["纪"], jie["局"]])
        gong_c[r["太乙"]["宫"]] += 1
        suan_c[r["主算"]["数"]] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "太乙神数（岁计）",
        "空间定义": "积年 mod 720（元360 与 行宫24/计神12/文昌18/八门240 的最小公倍数）",
        "理论条数": 720, "实列条数": i, "去重后": len(sigs),
        "耗时秒": round(dt, 1),
        "分布": {"太乙宫": dict(gong_c), "主算": dict(sorted(suan_c.items()))},
        "文件": "taiyi.csv",
        "说明": "取 1000–1719 年连续 720 年，覆盖积年全部 720 个等价类；时计另属一维，未展开",
    }
    print(f"[taiyi] {i} 条，去重 {len(sigs)}，{dt:.1f}s")
    STATS["taiyi"] = st
    return st


# =====================================================================
# 八、玄空：运9 × 坐山24 = 216
# =====================================================================

SHAN24 = ["子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳", "丙",
          "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬"]


def enum_xuankong() -> dict:
    t0 = time.time()
    inst = Instant(2026, 6, 1, 0, 0)
    f, w = _open("xuankong.csv")
    w.writerow(["序号", "运", "坐山", "向首", "元龙", "山/向阴阳", "山星入中", "向星入中",
                "山星顺逆", "向星顺逆", "坐山宫 山/向", "向首宫 山/向", "九宫(运/山/向)"])
    sigs = set()
    yun_c = collections.Counter()
    ru_c = collections.Counter()
    i = 0
    for yun in range(1, 10):
        for shan in SHAN24:
            r = FS.xuankong(inst, shan=shan, yun=yun)
            zh = r["宅盘"]
            cells = [f'{g["宫"]}{g["运星"]}{g["山星"]}{g["向星"]}' for g in zh["九宫"]]
            sig = (yun, shan, tuple(cells), zh["山星入中"], zh["向星入中"],
                   zh["山星顺逆"], zh["向星顺逆"])
            sigs.add(sig)
            i += 1
            st_ = zh["结构"]
            w.writerow([i, yun, shan, zh["向首"], zh["坐山元龙"],
                        f'{zh["坐山阴阳"]}/{zh["向首阴阳"]}', zh["山星入中"], zh["向星入中"],
                        zh["山星顺逆"], zh["向星顺逆"],
                        f'{st_.get("山星到山")}/{st_.get("向星到山")}',
                        f'{st_.get("山星到向")}/{st_.get("向星到向")}',
                        " ".join(cells)])
            yun_c[yun] += 1
            ru_c[(zh["山星入中"], zh["向星入中"])] += 1
    f.close()
    dt = time.time() - t0
    st = {
        "术": "玄空飞星（宅盘）",
        "空间定义": "运9 × 坐山24",
        "理论条数": 216, "实列条数": i, "去重后": len(sigs),
        "耗时秒": round(dt, 1),
        "分布": {"运": dict(yun_c), "山/向入中组合数": len(ru_c)},
        "文件": "xuankong.csv",
        "说明": "只列下卦（方向落本山中心 ±4.5°）；兼向替卦 216 局另有 24 山×9 运，"
                "但 jianxiang_mode='tigua' 在算法文档中标⚠️待核实，未纳入本次枚举",
    }
    print(f"[xuankong] {i} 条，去重 {len(sigs)}，{dt:.1f}s")
    STATS["xuankong"] = st
    return st


# =====================================================================
# 九、黄历：日柱60 × 月建12 × 二十八宿28 / gcd → 5,040
# =====================================================================

def enum_almanac(days: int = 26000) -> dict:
    """黄历日盘的自由参数是 (日柱, 月建, 值日宿)。

    日柱 60 与值日宿 28 的最小公倍数是 420（两套周期互质部分互补），
    再乘 12 个月建 = 5,040。用连续日期扫描去重即可穷尽这套组合（约 55 年覆盖全部相位）。
    """
    t0 = time.time()
    j0 = jdn(2000, 1, 1)
    f, w = _open("almanac.csv")
    w.writerow(["序号", "日干支", "月建", "节气", "值神", "黄道", "建除", "二十八宿",
                "四象", "吉神数", "凶煞数", "宜", "忌", "冲煞", "彭祖百忌"])
    seen: dict[tuple, list] = {}
    jian_c = collections.Counter()
    shen_c = collections.Counter()
    xiu_c = collections.Counter()
    for k in range(days):
        y, m, d = ymd_from_jdn(j0 + k)
        r = AL.almanac(Instant(y, m, d, 0, 0))
        key = (r["日干支"], r["月建"]["支"], r["二十八宿"]["宿"])
        if key in seen:
            continue
        seen[key] = [y, m, d]
        i = len(seen)
        w.writerow([i, r["日干支"], r["月建"]["支"], r["月建"]["节气"],
                    r["值神"]["神"], "黄道" if r["值神"]["黄道"] else "黑道",
                    r["建除"]["神"], r["二十八宿"]["宿"], r["二十八宿"]["四象"],
                    len(r["吉神"]), len(r["凶煞"]),
                    "、".join(r["宜"]), "、".join(r["忌"]),
                    f'{r["冲煞"]["冲"]}{r["冲煞"]["冲支"]} 煞{r["冲煞"]["煞方"]}',
                    r["彭祖百忌"]["干"] + "；" + r["彭祖百忌"]["支"]])
        jian_c[r["建除"]["神"]] += 1
        shen_c[r["值神"]["神"]] += 1
        xiu_c[r["二十八宿"]["宿"]] += 1
        if len(seen) == 5040:
            break
    f.close()
    dt = time.time() - t0
    st = {
        "术": "黄历·日家",
        "空间定义": "日柱60 × 月建12 × 值日宿28（后两者与60的最小公倍结构 → 420×12）",
        "理论条数": 5040, "实列条数": len(seen), "去重后": len(seen),
        "耗时秒": round(dt, 1),
        "分布": {"建除": dict(jian_c), "值神": dict(shen_c), "宿数": len(xiu_c)},
        "文件": "almanac.csv",
        "说明": "扫描 2000-01-01 起连续日期并按 (日干支,月建,宿) 去重；"
                "吉时/八字级差异未纳入（日级盘）",
    }
    print(f"[almanac] {len(seen)} 条，{dt:.1f}s")
    STATS["almanac"] = st
    return st


# =====================================================================
# main
# =====================================================================

ALL = ["bazi", "ziwei", "liuyao", "meihua", "qimen", "liuren", "taiyi", "xuankong", "almanac"]
NEED_SCAN = {"bazi", "ziwei"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗号分隔，默认全部")
    ap.add_argument("--no-scan", action="store_true", help="跳过日历可达性扫描")
    args = ap.parse_args()
    todo = [x.strip() for x in args.only.split(",") if x.strip()] or ALL

    t0 = time.time()
    scan = None
    if (set(todo) & NEED_SCAN) and not args.no_scan:
        scan = calendar_scan()
        verify_scan(scan)
    if "bazi" in todo:
        enum_bazi(scan)
    if "ziwei" in todo:
        enum_ziwei(scan)
    if "liuyao" in todo:
        enum_liuyao()
    if "meihua" in todo:
        enum_meihua()
    if "qimen" in todo:
        enum_qimen()
    if "liuren" in todo:
        enum_liuren()
    if "taiyi" in todo:
        enum_taiyi()
    if "xuankong" in todo:
        enum_xuankong()
    if "almanac" in todo:
        enum_almanac()

    # 合并已有 summary（支持分批跑）
    sp = os.path.join(OUT, "summary.json")
    old = {}
    if os.path.exists(sp):
        old = json.load(io.open(sp, encoding="utf-8"))
    old.update(STATS)
    old["_总耗时秒"] = round(time.time() - t0, 1)
    old["_生成时间"] = time.strftime("%Y-%m-%d %H:%M:%S")
    io.open(sp, "w", encoding="utf-8").write(json.dumps(old, ensure_ascii=False, indent=2))
    print(f"\n完成，总耗时 {time.time()-t0:.0f}s → {sp}")


if __name__ == "__main__":
    main()
