#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星（风水九星）三源对拍校验。

三源：
  源 A  文献口诀锚点（硬编码原文/表值，见 docs/09-玄空飞星.md 各节）
  源 B  src/wushu/fengshui.py 的闭式公式
  源 C  本脚本内的**独立实现**（换一种数据结构与算法：逐位 walk、字符串查表、
        按原文分组字典推进），不复用模块的飞布函数

通过判据：全部项 PASS；任一 FAIL 则 exit 1。
明细写 verify/out_fengshui.txt，stdout 只出 ASCII 摘要。
"""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

OUT = os.path.join(HERE, "out_fengshui.txt")

log = []
fails = []


def check(cond, msg):
    log.append(("PASS" if cond else "FAIL") + "  " + msg)
    if not cond:
        fails.append(msg)


def note(msg):
    log.append("      " + msg)


# ----------------------------------------------------------------------
# 源 A：文献数据（红字原文 / 通行表）
# ----------------------------------------------------------------------
# 洛书九宫图（上南下北），行优先：(4,9,2)/(3,5,7)/(8,1,6)
LUOSHU = [[4, 9, 2], [3, 5, 7], [8, 1, 6]]
# 宫号 -> 卦、方位、五行（docs/00 §11.3 / §11.4）
GUA = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
DIR = {1: "北", 2: "西南", 3: "东", 4: "东南", 5: "中", 6: "西北", 7: "西", 8: "东北", 9: "南"}
WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}

# 三元九运起止表（《三元九运》条）
SY_TABLE = [
    (1, "上元", 1864, 1883), (2, "上元", 1884, 1903), (3, "上元", 1904, 1923),
    (4, "中元", 1924, 1943), (5, "中元", 1944, 1963), (6, "中元", 1964, 1983),
    (7, "下元", 1984, 2003), (8, "下元", 2004, 2023), (9, "下元", 2024, 2043),
]

# 二十四山（角度升序，子山中心 0°，每山 15°）
SHAN24 = ("子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳", "丙",
          "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬")
GONG_SHAN = {1: ("壬", "子", "癸"), 2: ("未", "坤", "申"), 3: ("甲", "卯", "乙"),
             4: ("辰", "巽", "巳"), 6: ("戌", "乾", "亥"), 7: ("庚", "酉", "辛"),
             8: ("丑", "艮", "寅"), 9: ("丙", "午", "丁")}
YUAN3 = ("地", "天", "人")
# 三元龙阴阳表四行原文 -> 山名 -> (元龙, 阴阳)
YY_RAW = {
    ("地", "阳"): "甲庚壬丙", ("地", "阴"): "辰戌丑未",
    ("天", "阳"): "乾坤艮巽", ("天", "阴"): "子午卯酉",
    ("人", "阳"): "寅申巳亥", ("人", "阴"): "癸丁乙辛",
}
# 替卦诀五句原文
TI_RAW = {1: "子癸甲申", 2: "坤壬乙卯未", 6: "戌乾亥辰巽巳", 7: "丙艮辛酉丑", 9: "寅午庚丁"}

# 年星 60 年表（docs/09 §8.1，1984-2043）
NIAN60 = {
    1984: 7, 1985: 6, 1986: 5, 1987: 4, 1988: 3, 1989: 2, 1990: 1, 1991: 9, 1992: 8, 1993: 7,
    1994: 6, 1995: 5, 1996: 4, 1997: 3, 1998: 2, 1999: 1, 2000: 9, 2001: 8, 2002: 7, 2003: 6,
    2004: 5, 2005: 4, 2006: 3, 2007: 2, 2008: 1, 2009: 9, 2010: 8, 2011: 7, 2012: 6, 2013: 5,
    2014: 4, 2015: 3, 2016: 2, 2017: 1, 2018: 9, 2019: 8, 2020: 7, 2021: 6, 2022: 5, 2023: 4,
    2024: 3, 2025: 2, 2026: 1, 2027: 9, 2028: 8, 2029: 7, 2030: 6, 2031: 5, 2032: 4, 2033: 3,
    2034: 2, 2035: 1, 2036: 9, 2037: 8, 2038: 7, 2039: 6, 2040: 5, 2041: 4, 2042: 3, 2043: 2,
}
# 月星正月入中（《月家白星起例》原文分组）
YUE_ZHENG_YUE = {"子午卯酉": 8, "辰戌丑未": 5, "寅申巳亥": 2}
# 月星入中全表（docs/09 §8.2）
YUE_TABLE = {
    "子午卯酉": [8, 7, 6, 5, 4, 3, 2, 1, 9, 8, 7, 6],
    "辰戌丑未": [5, 4, 3, 2, 1, 9, 8, 7, 6, 5, 4, 3],
    "寅申巳亥": [2, 1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 9],
}
# 日星六段（《日家白星起例》原文）
RI_BLOCKS = (
    ("冬至-雨水", 270.0, 330.0, 1, True),
    ("雨水-谷雨", 330.0, 30.0, 7, True),
    ("谷雨-夏至", 30.0, 90.0, 4, True),
    ("夏至-处暑", 90.0, 150.0, 9, False),
    ("处暑-霜降", 150.0, 210.0, 3, False),
    ("霜降-冬至", 210.0, 270.0, 6, False),
)
# 时星（《时家白星起例》原文）：True=冬至->夏至阳局顺
SHI_RAW = {
    True: {"子卯酉": 1, "辰戌丑未": 7, "寅申巳亥": 4},
    False: {"子卯酉": 9, "辰戌丑未": 3, "寅申巳亥": 6},
}
# 三煞（三合局冲会方）
SAN_SHA_RAW = {"申子辰": ("南", "巳午未", 9), "巳酉丑": ("东", "寅卯辰", 3),
               "寅午戌": ("北", "亥子丑", 1), "亥卯未": ("西", "申酉戌", 7)}
# 太岁宫（十二支中心角 -> 卦宫）
TAISUI_GONG = {0: 1, 1: 8, 2: 8, 3: 3, 4: 4, 5: 4, 6: 9, 7: 2, 8: 2, 9: 7, 10: 6, 11: 6}
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 九运盘全表（docs/09 §6.2），宫序 1..9
YUN_PAN_TABLE = {
    1: [6, 7, 8, 9, 1, 2, 3, 4, 5], 2: [7, 8, 9, 1, 2, 3, 4, 5, 6],
    3: [8, 9, 1, 2, 3, 4, 5, 6, 7], 4: [9, 1, 2, 3, 4, 5, 6, 7, 8],
    5: [1, 2, 3, 4, 5, 6, 7, 8, 9], 6: [2, 3, 4, 5, 6, 7, 8, 9, 1],
    7: [3, 4, 5, 6, 7, 8, 9, 1, 2], 8: [4, 5, 6, 7, 8, 9, 1, 2, 3],
    9: [5, 6, 7, 8, 9, 1, 2, 3, 4],
}


# ----------------------------------------------------------------------
# 源 C：独立实现
# ----------------------------------------------------------------------
RING = [5, 6, 7, 8, 9, 1, 2, 3, 4]


def w9(v):
    """星号回绕（独立写法：加减法而非取模）。"""
    v = int(v)
    while v > 9:
        v -= 9
    while v < 1:
        v += 9
    return v


def ind_pan(center, forward):
    """独立飞布：宫沿 RING 恒顺行，星号逐位 ±1（逆飞只是星退，不是宫退）。"""
    pan = {}
    pal = 5
    star = w9(center)
    pan[pal] = star
    step = 1 if forward else -1
    for _ in range(8):
        i = RING.index(pal)
        pal = RING[(i + 1) % 9]        # 宫恒前进
        star = w9(star + step)         # 星按顺逆 ±1
        pan[pal] = star
    return pan


def ind_yun_pan(yun):
    return ind_pan(yun, True)


GOS = {s: g for g, ss in GONG_SHAN.items() for s in ss}
YUAN_OF = {}
YY_OF = {}
for (yuan, yy), shans in YY_RAW.items():
    for s in shans:
        YUAN_OF[s] = yuan
        YY_OF[s] = yy
TI_GUA_IND = {s: n for n, ss in TI_RAW.items() for s in ss}


def ind_fwd(center, yuan, jigong=8):
    g = jigong if center == 5 else center
    other = GONG_SHAN[g][YUAN3.index(yuan)]
    return YY_OF[other] == "阳"


def ind_shanxiang(yun, shan, xiang, jigong=8):
    yunpan = ind_yun_pan(yun)
    c_s = yunpan[GOS[shan]]
    c_x = yunpan[GOS[xiang]]
    return (yunpan,
            ind_pan(c_s, ind_fwd(c_s, YUAN_OF[shan], jigong)),
            ind_pan(c_x, ind_fwd(c_x, YUAN_OF[xiang], jigong)))


def ind_shan_of_deg(deg):
    d = float(deg) % 360.0
    best = None
    for i, s in enumerate(SHAN24):
        c = i * 15.0
        diff = abs(((d - c + 180.0) % 360.0) - 180.0)
        if best is None or diff < best[0]:
            best = (diff, s)
    return best[1]


def ind_tai_sui_gong(i):
    c = i * 30.0
    best = None
    for g in (1, 8, 3, 4, 9, 2, 7, 6):
        center = {1: 0.0, 8: 45.0, 3: 90.0, 4: 135.0, 9: 180.0, 2: 225.0, 7: 270.0, 6: 315.0}[g]
        diff = abs(((c - center + 180.0) % 360.0) - 180.0)
        if best is None or diff < best[0]:
            best = (diff, g)
    return best[1]


def ind_san_sha(i):
    zhi = ZHI[i]
    for grp, (direc, shans, gong) in SAN_SHA_RAW.items():
        if zhi in grp:
            return direc, shans, gong
    raise AssertionError("unreachable")


# ----------------------------------------------------------------------
# 导入被测模块
# ----------------------------------------------------------------------
from wushu.core import ZHI as CZHI, Instant, gz_str          # noqa: E402
from wushu import fengshui as F                              # noqa: E402


# ======================================================================
# 1. 洛书九宫与宫序（源 A ↔ 源 C ↔ 源 B）
# ======================================================================
def sec01_luoshu():
    note("== 1. 洛书九宫 / 宫序 / 对宫 ==")
    # 幻方性质：行列斜皆 15
    ok = True
    for r in LUOSHU:
        ok = ok and sum(r) == 15
    for c in range(3):
        ok = ok and sum(LUOSHU[r][c] for r in range(3)) == 15
    ok = ok and sum(LUOSHU[i][i] for i in range(3)) == 15
    ok = ok and sum(LUOSHU[i][2 - i] for i in range(3)) == 15
    check(ok, "luoshu 3x3 is a magic square (all lines = 15)")
    check(sorted(v for r in LUOSHU for v in r) == list(range(1, 10)),
          "luoshu contains 1..9 exactly once")

    # 方位对齐：下中=坎(北)、上中=离(南)、左中=震(东)、右中=兑(西)
    check(LUOSHU[2][1] == 1 and DIR[1] == "北", "luoshu bottom-center = 1 Kan = north")
    check(LUOSHU[0][1] == 9 and DIR[9] == "南", "luoshu top-center = 9 Li = south")
    check(LUOSHU[1][0] == 3 and DIR[3] == "东", "luoshu middle-left = 3 Zhen = east")
    check(LUOSHU[1][2] == 7 and DIR[7] == "西", "luoshu middle-right = 7 Dui = west")
    check(LUOSHU[2][0] == 8 and DIR[8] == "东北", "luoshu bottom-left = 8 Gen = NE")
    check(LUOSHU[0][0] == 4 and DIR[4] == "东南", "luoshu top-left = 4 Xun = SE")
    check(LUOSHU[2][2] == 6 and DIR[6] == "西北", "luoshu bottom-right = 6 Qian = NW")
    check(LUOSHU[0][2] == 2 and DIR[2] == "西南", "luoshu top-right = 2 Kun = SW")

    # 源C RING 与源B F.RING 一致，且 RING[k] = 洛书数序 wrap9(5+k)
    check(tuple(RING) == F.RING, "ind RING == module RING")
    check([w9(5 + k) for k in range(9)] == RING,
          "RING[k] == wrap9(5+k)  (star-number order, not spatial ring)")
    # 空间环（顺时针自坎）与 RING 不同：奇门 ORBIT 那是空间序
    orbit = [1, 8, 3, 4, 9, 2, 7, 6]
    check(orbit != RING[:0] + [p for p in RING if p != 5],
          "spatial orbit differs from RING (pitfall 1)")
    # 对宫 = 合十
    check(all(F.OPPOSITE[p] == 10 - p for p in range(1, 10)), "OPPOSITE is luoshu he-shi (10-p)")
    # wrap9 / fix 边界
    check(F.wrap9(9) == 9 and F.wrap9(0) == 9 and F.wrap9(-9) == 9,
          "wrap9 keeps 9 as 9 (never 0)")
    check(F.fix(9, 9) == 0 and F.ring_pal(9) == 5, "fix(9,9)==0 is correct for ring index")


# ======================================================================
# 2. 三元九运
# ======================================================================
def sec02_sanyuan():
    note("== 2. 三元九运（1864..2163 共 300 年） ==")
    # 源A 表
    for yun, yuan, a, b in SY_TABLE:
        row = F.SAN_YUAN_TABLE[yun - 1]
        check(row[0] == yun and row[1] == yuan and row[2] == a and row[3] == b,
              "SY table row %d = %d-%d" % (yun, a, b))
        check((F.yun_years(a) == (a, b)) and (F.yun_years(b) == (a, b)),
              "yun_years anchors %d/%d" % (a, b))

    # 源B 闭式 vs 源C 干支式（gz//20 + 3*元）
    bad = []
    for y in range(1864, 2164):
        gz = (y - 4) % 60
        yuan_c = ((y - 1864) // 60) % 3
        yun_c = gz // 20 + 1 + 3 * yuan_c
        if F.yun_of_year(y) != yun_c or F.yuan_of_year(y) != yuan_c:
            bad.append(y)
    check(not bad, "yun_of_year vs (gz//20 + 3*yuan) over 300 years; bad=%r" % bad[:5])
    check(all(F.yun_years_of(F.yun_of_year(y), y) == F.yun_years(y)
              for y in range(1864, 2164)),
          "yun_years_of(yun_of_year(y), y) == yun_years(y) over 300 years")
    check(F.yun_years(2026) == (2024, 2043) and F.yun_years(1844) == (1844, 1863),
          "yun_years edge: 2026 -> 9th yun, 1844 -> previous zhengyuan 9th yun")
    check(F.yun_of_year(2044) == 1 and F.yun_of_year(2043) == 9, "2044 wraps to yun 1")


# ======================================================================
# 3. 二十四山 + 元龙阴阳 + 替卦
# ======================================================================
def sec03_shan():
    note("== 3. 二十四山 / 三元龙阴阳 / 替卦 ==")
    check(F.SHAN24 == SHAN24, "SHAN24 order matches doc table")
    check(all(F.SHAN_DEG[s] == i * 15.0 for i, s in enumerate(SHAN24)),
          "SHAN_DEG == i*15 (Zi at 0, every shan 15 deg)")
    check(all(F.GONG_SHAN[g] == GONG_SHAN[g] for g in GONG_SHAN),
          "GONG_SHAN 8 trigrams x 3 shan match doc")
    # 卦内三山恒为 地->天->人
    order_ok = True
    for g, ss in GONG_SHAN.items():
        for i, s in enumerate(ss):
            order_ok = order_ok and F.YUAN_OF_SHAN[s] == YUAN3[i]
    check(order_ok, "each trigram: shan order is di/tian/ren yuan long")
    # 元龙阴阳表 vs 源C（四行原文）
    bad = []
    for s in SHAN24:
        if F.YUAN_OF_SHAN[s] != YUAN_OF[s] or F.YY_OF_SHAN[s] != YY_OF[s]:
            bad.append(s)
    check(not bad, "SHAN_META matches the 4-line yuan-long yin-yang table; bad=%r" % bad)
    check(sum(1 for s in SHAN24 if F.YY_OF_SHAN[s] == "阳") == 12,
          "12 yang shan / 12 yin shan")
    # 与普通干支阴阳不同（硬陷阱）
    check(F.YY_OF_SHAN["子"] == "阴" and F.YY_OF_SHAN["午"] == "阴"
          and F.YY_OF_SHAN["巳"] == "阳" and F.YY_OF_SHAN["亥"] == "阳",
          "xuan-kong yinyang != normal ganzhi yinyang (Zi/Wu yin, Si/Hai yang)")
    # 派生判据交叉校验
    def expect_yy(s):
        siyu = F.GONG_OF_SHAN[s] in F.SI_ZHU_GUA
        return "阳" if (siyu != (F.YUAN_OF_SHAN[s] == "地")) else "阴"
    check(all(expect_yy(s) == F.YY_OF_SHAN[s] for s in SHAN24),
          "derived rule (siyu != di) reproduces all 24 rows")
    # 对宫同元龙
    check(all(F.YUAN_OF_SHAN[F.xiang_of_shan(s)] == F.YUAN_OF_SHAN[s] for s in SHAN24),
          "opposite shan keeps the same yuan long")
    # 度数换算往返
    bad = [s for s in SHAN24 if ind_shan_of_deg(F.SHAN_DEG[s]) != s
           or F.shan_of_deg(F.SHAN_DEG[s]) != s
           or F.shan_of_deg(F.SHAN_DEG[s] + 7.0) != s]
    check(not bad, "shan_of_deg round-trips 24 shan (+-7 deg); bad=%r" % bad)
    check(all(F.gong_of_deg(F.SHAN_DEG[s]) == F.GONG_OF_SHAN[s] for s in SHAN24),
          "gong_of_deg agrees with GONG_OF_SHAN for 24 shan")
    # 替卦
    check(not [s for s in SHAN24 if F.TI_GUA[s] != TI_GUA_IND[s]],
          "TI_GUA matches the 5-line ti-gua kou-jue")
    check(sorted(F.TI_GUA.values()).count(1) == 4 and sorted(F.TI_GUA.values()).count(2) == 5
          and sorted(F.TI_GUA.values()).count(6) == 6 and sorted(F.TI_GUA.values()).count(7) == 5
          and sorted(F.TI_GUA.values()).count(9) == 4,
          "ti-gua star counts 4/5/6/5/4 = 24 (only 1,2,6,7,9)")
    check(3 not in F.TI_GUA.values() and 8 not in F.TI_GUA.values(),
          "no 3-lucun / 8-zuofu in ti-gua")
    # 兼向 / 空亡
    check(F.jian_xiang_of_deg(0.0) == "下卦" and F.jian_xiang_of_deg(4.4) == "下卦",
          "center +-4.5 deg = xia-gua (upright)")
    check(F.jian_xiang_of_deg(6.0) == "兼向", "center +-4.5..7.5 = jian-xiang")
    check(F.kong_wang_of_deg(7.5) == "小空亡", "shan boundary = xiao kong-wang")
    check(F.kong_wang_of_deg(22.5) == "大空亡", "trigram boundary = da kong-wang")
    check(F.kong_wang_of_deg(0.0) is None, "shan center is not kong-wang")


# ======================================================================
# 4. 飞星核心
# ======================================================================
def sec04_fei():
    note("== 4. 飞星核心（fei / fei_pos / 顺逆） ==")
    check(F.fei(5, True) == {p: p for p in range(1, 10)},
          "five-yellow in center -> nine stars at home palaces")
    bad = [c for c in range(1, 10) if F.fei(c, True) != ind_pan(c, True)]
    check(not bad, "fei forward == independent walk for all 9 centers; bad=%r" % bad)
    bad = [c for c in range(1, 10) if F.fei(c, False) != ind_pan(c, False)]
    check(not bad, "fei backward == independent walk for all 9 centers; bad=%r" % bad)
    bad = []
    for c in range(1, 10):
        for fwd in (True, False):
            pan = F.fei(c, fwd)            # pan = {宫: 星}
            for pal, star in pan.items():
                if F.fei_pos(c, fwd, star) != pal:
                    bad.append((c, fwd, star))
    check(not bad, "fei_pos inverts fei (162 cases); bad=%r" % bad[:4])
    bad = []
    for c in range(1, 10):
        a, b = F.fei(c, True), F.fei(c, False)
        for p in range(1, 10):
            if F.wrap9(a[p] + b[p]) != F.wrap9(2 * c):
                bad.append((c, p))
    check(not bad, "shun/ni mirror identity wrap9(a+b)==wrap9(2c); bad=%r" % bad[:4])
    # 九运盘全表
    bad = []
    for y in range(1, 10):
        pan = F.yun_pan(y)
        if [pan[p] for p in range(1, 10)] != YUN_PAN_TABLE[y]:
            bad.append(y)
        if pan != ind_yun_pan(y):
            bad.append(("ind", y))
    check(not bad, "yun-pan 9 rows match doc table and independent walk; bad=%r" % bad)
    check(F.format_pan(F.yun_pan(5)) == "4 9 2\n3 5 7\n8 1 6",
          "5th yun pan == luoshu original grid")
    check(F.format_pan(F.yun_pan(8)) == "7 3 5\n6 8 1\n2 4 9", "8th yun pan grid")


# ======================================================================
# 5. 山向盘（双星）
# ======================================================================
CASES = [(8, "乾", "巽"), (8, "子", "午"), (8, "丑", "未"), (9, "乾", "巽"),
         (7, "卯", "酉"), (1, "午", "子"), (5, "艮", "坤"), (4, "辰", "戌"),
         (6, "酉", "卯"), (2, "甲", "庚"), (9, "丁", "癸"), (5, "寅", "申"),
         (8, "巳", "亥"), (7, "辛", "乙"), (4, "壬", "丙"), (3, "艮", "坤")]


def sec05_shanxiang():
    note("== 5. 山盘 / 向盘（16 组典型山向 x 三盘） ==")
    bad = []
    for yun, shan, xiang in CASES:
        spr = F.shan_xiang_pan(yun, shan, xiang)
        yp, sp, xp = ind_shanxiang(yun, shan, xiang)
        if spr["运盘"] != yp or spr["山盘"] != sp or spr["向盘"] != xp:
            bad.append((yun, shan, xiang))
        # 入场星必须来自运盘对应宫
        if spr["山星入中"] != spr["运盘"][spr["山宫"]] or \
           spr["向星入中"] != spr["运盘"][spr["向宫"]]:
            bad.append(("enter", yun, shan, xiang))
    check(not bad, "shanzxiang pan == independent impl (16 cases); bad=%r" % bad)
    # 寄宫恒等（2 与 8）
    bad = []
    for yun in range(1, 10):
        for shan in SHAN24:
            xiang = F.xiang_of_shan(shan)
            a = F.shan_xiang_pan(yun, shan, xiang, jigong=8)
            b = F.shan_xiang_pan(yun, shan, xiang, jigong=2)
            if a["山盘"] != b["山盘"] or a["向盘"] != b["向盘"]:
                bad.append((yun, shan))
    check(not bad, "jigong 2 vs 8 give identical pans (216 cases); bad=%r" % bad[:4])
    # 坤艮同元龙山阴阳恒等（寄宫恒等的真正原因）
    check(all(F.YY_OF_SHAN[F.GONG_SHAN_BY_YUAN[2][u]] ==
              F.YY_OF_SHAN[F.GONG_SHAN_BY_YUAN[8][u]] for u in YUAN3),
          "Kun/Gan same-yuan-long shan share yin-yang (reason of jigong invariance)")
    # 顺逆判据只看「入中星本宫同元龙山」
    check(F.shan_xiang_pan(8, "子", "午")["山星顺逆"] == "顺"
          and F.shan_xiang_pan(8, "子", "午")["向星顺逆"] == "逆",
          "8th yun Zi-Wu: shan-shun / xiang-ni (judged by Xun-yang / Mao-yin)")
    # 替卦与下卦不同
    a = F.shan_xiang_pan(8, "乾", "巽", mode="xiagua")
    b = F.shan_xiang_pan(8, "乾", "巽", mode="tigua")
    check((b["山星入中"], b["向星入中"]) == (6, 6) and a["山盘"] != b["山盘"],
          "ti-gua mode uses substitute star 6/6 for Qian/Xun and differs")


# ======================================================================
# 6. 年星 / 月星
# ======================================================================
def sec06_nianyue():
    note("== 6. 年星 / 月星 ==")
    # 源A 60 年表
    bad = [y for y in NIAN60 if F.nian_star(y) != NIAN60[y]]
    check(not bad, "nian_star matches 60-year doc table; bad=%r" % bad)
    # 源A 逐年逆退（独立推进）
    v = 7
    bad = []
    for y in range(1984, 2044):
        if F.nian_star(y) != v:
            bad.append(y)
        v = w9(v - 1)
    check(not bad, "nian_star == iterative step -1 from 1984(7); bad=%r" % bad)
    check([F.nian_star(y) for y in (1864, 1924, 1984, 2044)] == [1, 4, 7, 1],
          "jia-zi anchors: 1864->1, 1924->4, 1984->7, 2044->1")
    check(F.nian_pan(2024)[5] == 3 and F.wu_huang_gong(F.nian_pan(2024)) == 7,
          "2024 nian pan: 3 in center, five-yellow at Dui 7")
    # 月星：源A 三组正月 + 独立逆退
    for grp, base in YUE_ZHENG_YUE.items():
        for zhi in grp:
            zi = ZHI.index(zhi)
            if F.yue_star(zi, 1) != base:
                check(False, "yue_star zheng-yue anchor %s -> %d" % (zhi, base))
    check(all(F.yue_star(ZHI.index(z), 1) == YUE_ZHENG_YUE[
        "子午卯酉" if ZHI.index(z) % 3 == 0 else
        "辰戌丑未" if ZHI.index(z) % 3 == 1 else "寅申巳亥"] for z in ZHI),
          "yue_star zheng-yue: 8 / 5 / 2 by year-zhi group (12 zhi)")
    bad = []
    for grp, row in YUE_TABLE.items():
        for zhi in grp:
            zi = ZHI.index(zhi)
            for m in range(1, 13):
                if F.yue_star(zi, m) != row[m - 1]:
                    bad.append((zhi, m))
    check(not bad, "yue_star 3x12 table matches doc; bad=%r" % bad[:4])
    # 原文口诀：四孟 正月一白在巽、二黑在中、三碧在乾；四仲 正月一白在兑
    p1 = F.yue_pan(ZHI.index("寅"), 1)
    check((p1[4], p1[5], p1[6]) == (1, 2, 3),
          "si-meng year: zheng-yue 1 at Xun, 2 at center, 3 at Qian")
    check(F.yue_pan(ZHI.index("寅"), 2)[5] == 1 and F.yue_pan(ZHI.index("寅"), 3)[6] == 1,
          "si-meng year: 2nd month 1 at center, 3rd month 1 at Qian")
    check(F.yue_pan(ZHI.index("子"), 1)[7] == 1, "si-zheng year: zheng-yue 1 at Dui")
    # 四季年 正月 5 入中 -> 一白归本位坎 1（原文「四季之年逐次遊」语义含糊，见 docs 15 待核实）
    check(F.yue_pan(ZHI.index("辰"), 1)[1] == 1 and F.yue_pan(ZHI.index("辰"), 1)[5] == 5,
          "si-ji year: zheng-yue 5 in center, so 1 at home palace Kan")


# ======================================================================
# 7. 日星 / 时星
# ======================================================================
def sec07_rishi():
    note("== 7. 日星 / 时星 ==")
    # 六段起星与顺逆
    bad = []
    for name, lo, hi, start, fwd in RI_BLOCKS:
        lon = (lo + 5.0) % 360.0
        st = F.ri_star(0, lon)
        if st["起星"] != start or st["入中"] != start or st["顺逆"] != ("顺" if fwd else "逆"):
            bad.append(name)
    check(not bad, "ri_star 6 blocks: start star / direction match source; bad=%r" % bad)
    # 段界归属
    check(F.day_block(270.0) == 0 and F.day_block(269.9) == 5, "day_block boundary 270 deg")
    check(F.day_block(90.0) == 3 and F.day_block(89.9) == 2, "day_block boundary 90 deg")
    # 段内逐日 ±1（独立推进 60 天）
    bad = []
    for name, lo, hi, start, fwd in RI_BLOCKS:
        lon = (lo + 5.0) % 360.0
        v = start
        for n in range(60):
            if F.ri_star(n, lon)["入中"] != v:
                bad.append((name, n))
            v = w9(v + (1 if fwd else -1))
    check(not bad, "ri_star advances +-1 per day inside each block; bad=%r" % bad[:4])
    # single 模式
    check(F.ri_star(0, 300.0, "single")["入中"] == 1
          and F.ri_star(0, 120.0, "single")["入中"] == 9,
          "single mode: winter solstice -> 1, summer solstice -> 9")
    # 时星六组 + 逐时 ±1
    bad = []
    for yang, table in SHI_RAW.items():
        lon = 300.0 if yang else 120.0
        for grp, start in table.items():
            for dz in grp:
                di = ZHI.index(dz)
                st = F.shi_star(di, 0, lon)
                if st["起星"] != start or st["入中"] != start:
                    bad.append((yang, dz))
                v = start
                for h in range(12):
                    if F.shi_star(di, h, lon)["入中"] != v:
                        bad.append((yang, dz, h))
                    v = w9(v + (1 if yang else -1))
    check(not bad, "shi_star 2 x 3 groups, start star and hourly step; bad=%r" % bad[:4])
    # 二至边界
    check("冬至" in F.shi_star(0, 0, 270.0)["局"] and "夏至" in F.shi_star(0, 0, 90.0)["局"],
          "shi_star er-zhi boundary at 270/90 deg")


# ======================================================================
# 8. 五黄 / 三煞 / 太岁 / 岁破
# ======================================================================
def sec08_fangwei():
    note("== 8. 五黄 / 三煞 / 太岁 / 岁破 ==")
    bad = [c for c in range(1, 10) if F.fei(c, True)[F.wu_huang_gong(F.fei(c, True))] != 5]
    check(not bad, "wu_huang_gong returns the palace holding star 5")
    check(F.wu_huang_gong(F.fei(5, True)) == 5, "five-yellow in center -> palace 5")
    bad = []
    for i in range(12):
        d, shans, gong = ind_san_sha(i)
        got = F.san_sha(i)
        if not got["方位"].startswith(d) or tuple(got["三山"]) != tuple(shans) \
                or got["卦宫"] != GUA[gong] + "宫":
            bad.append(ZHI[i])
    check(not bad, "san_sha 12 zhi match 3-he-ju table; bad=%r" % bad)
    bad = []
    for i in range(12):
        ts = F.tai_sui(i)
        if ts["太岁"]["宫"] != ind_tai_sui_gong(i) or ts["太岁"]["宫"] != TAISUI_GONG[i]:
            bad.append(ZHI[i])
        if ts["岁破"]["宫"] != 10 - ts["太岁"]["宫"]:
            bad.append(("po", ZHI[i]))
        if ts["岁破"]["支"] != ZHI[(i + 6) % 12]:
            bad.append(("po-zhi", ZHI[i]))
        if ts["太岁"]["中心度"] != i * 30.0:
            bad.append(("deg", ZHI[i]))
    check(not bad, "tai_sui / sui_po for 12 zhi; bad=%r" % bad)


# ======================================================================
# 9. 示例盘（docs/09 §13 全表对拍）
# ======================================================================
def sec09_examples():
    note("== 9. 示例盘（§13.1 - §13.7） ==")
    t = Instant(2026, 11, 1, 17, 48)

    # 13.1 八运乾山巽向
    r = F.xuankong(t, "乾", "巽", yun=8)
    z = r["宅盘"]
    check((z["坐山元龙"], z["坐山阴阳"]) == ("天元龙", "阳"), "13.1 Qian is tian-yuan-yang")
    check((z["山星入中"], z["山星顺逆"], z["向星入中"], z["向星顺逆"]) == (9, "逆", 7, "逆"),
          "13.1 enter stars 9-ni / 7-ni")
    check(F.format_pan(z["运盘"]) == "7 3 5\n6 8 1\n2 4 9", "13.1 yun pan grid")
    check(F.format_pan(z["山盘"]) == "1 5 3\n2 9 7\n6 4 8", "13.1 shan pan grid")
    check(F.format_pan(z["向盘"]) == "8 3 1\n9 7 5\n4 2 6", "13.1 xiang pan grid")
    st = z["结构"]
    check((st["山星到山"], st["向星到向"], st["向星到山"], st["山星到向"]) == (8, 8, 6, 1),
          "13.1 structure: 8 at shan, 8 at xiang, 6/1 cross")
    check(st["双星同宫"] == [], "13.1 no double-star-same-palace")
    check(z["五黄"] == {"运盘": 2, "山盘": 9, "向盘": 7}, "13.1 five-yellow palaces 2/9/7")
    check([(row["宫"], row["运星"], row["山星"], row["向星"]) for row in z["九宫"]][5] == (6, 9, 8, 6),
          "13.1 grid row 6 (Qian): yun9 shan8 xiang6")

    # 13.2 八运子山午向
    r = F.xuankong(t, "子", "午", yun=8)
    z = r["宅盘"]
    check((z["山星入中"], z["山星顺逆"], z["向星入中"], z["向星顺逆"]) == (4, "顺", 3, "逆"),
          "13.2 enter stars 4-shun / 3-ni")
    check(F.format_pan(z["山盘"]) == "3 8 1\n2 4 6\n7 9 5", "13.2 shan pan grid")
    check(F.format_pan(z["向盘"]) == "4 8 6\n5 3 1\n9 7 2", "13.2 xiang pan grid")
    st = z["结构"]
    check((st["山星到山"], st["向星到向"]) == (9, 8) and st["双星同宫"] == [9]
          and st["山星=向星于向宫"], "13.2 structure: double 8 at xiang palace, same-palace list [9]")

    # 13.3 八运丑山未向（五黄入中）
    r = F.xuankong(t, "丑", "未", yun=8)
    z = r["宅盘"]
    check((z["山星入中"], z["山星顺逆"], z["向星入中"], z["向星顺逆"]) == (2, "逆", 5, "逆"),
          "13.3 xiang star enter = 5 (five-yellow) ni")
    check(F.format_pan(z["山盘"]) == "3 7 5\n4 2 9\n8 6 1", "13.3 shan pan grid")
    check(F.format_pan(z["向盘"]) == "6 1 8\n7 5 3\n2 9 4", "13.3 xiang pan grid")
    check(z["结构"]["五黄于向宫"] is True and z["五黄"]["向盘"] == 5,
          "13.3 five-yellow sits in the xiang palace")

    # 13.4 九运乾山巽向
    r = F.xuankong(t, "乾", "巽", yun=9)
    z = r["宅盘"]
    check((z["山星入中"], z["山星顺逆"], z["向星入中"], z["向星顺逆"]) == (1, "逆", 8, "顺"),
          "13.4 enter stars 1-ni / 8-shun")
    check(F.format_pan(z["运盘"]) == "8 4 6\n7 9 2\n3 5 1", "13.4 yun pan grid")
    check(F.format_pan(z["山盘"]) == "2 6 4\n3 1 8\n7 5 9", "13.4 shan pan grid")
    check(F.format_pan(z["向盘"]) == "7 3 5\n6 8 1\n2 4 9", "13.4 xiang pan grid")
    st = z["结构"]
    check((st["山星到山"], st["向星到山"], st["双星同宫"], st["山星=向星于山宫"])
          == (9, 9, [6], True), "13.4 structure: double 9 at shan palace, same-palace [6]")

    # 13.5 时间盘 2026-11-01 17:48
    r = F.xuankong(t)
    check("宅盘" not in r, "13.5 no shan/xiang -> no zhai pan")
    check((r["年干支"], r["月干支"], r["日干支"], r["时干支"]) == ("丙午", "戊戌", "己卯", "癸酉"),
          "13.5 four pillars")
    check(abs(r["太阳黄经"] - 218.9874) < 0.01, "13.5 solar longitude ~218.9874")
    tf = r["时间飞星"]
    check((tf["年"]["入中"], tf["月"]["入中"], tf["日"]["入中"], tf["时"]["入中"]) == (1, 9, 9, 9),
          "13.5 nian/yue/ri/shi enter stars 1/9/9/9")
    check(tf["月"]["月序"] == 9, "13.5 month index 9 (Xu month)")
    check(F.format_pan(tf["年"]["盘"]) == "9 5 7\n8 1 3\n4 6 2", "13.5 nian pan grid")
    check([tf[u]["五黄宫"] for u in ("年", "月", "日", "时")] == [9, 1, 1, 1],
          "13.5 five-yellow palaces 9/1/1/1")
    check(r["方位煞"]["三煞"]["方位"].startswith("北"), "13.5 san sha north (Wu year)")
    check(r["方位煞"]["太岁"]["卦"] == "离" and r["方位煞"]["岁破"]["卦"] == "坎",
          "13.5 tai sui Li / sui po Kan")

    # 13.6 时间盘 2024-02-10 09:30
    r6 = F.xuankong(Instant(2024, 2, 10, 9, 30))
    check((r6["年干支"], r6["月干支"], r6["日干支"], r6["时干支"]) == ("甲辰", "丙寅", "甲辰", "己巳"),
          "13.6 four pillars")
    tf6 = r6["时间飞星"]
    check((tf6["年"]["入中"], tf6["月"]["入中"], tf6["日"]["入中"], tf6["时"]["入中"]) == (3, 5, 5, 3),
          "13.6 enter stars 3/5/5/3")
    check(tf6["月"]["月序"] == 1 and F.format_pan(tf6["月"]["盘"]) == "4 9 2\n3 5 7\n8 1 6",
          "13.6 month 1 -> pan equals luoshu original")
    check(r6["方位煞"]["三煞"]["方位"].startswith("南")
          and r6["方位煞"]["太岁"]["卦"] == "巽" and r6["方位煞"]["岁破"]["卦"] == "乾",
          "13.6 san sha south, tai sui Xun, sui po Qian")

    # 13.7 口径开关
    a = F.xuankong(Instant(2024, 2, 6, 12, 0), year_divide="lichun")
    b = F.xuankong(Instant(2024, 2, 6, 12, 0), year_divide="lunar")
    check((a["年干支"], a["时间飞星"]["年"]["入中"]) == ("甲辰", 3),
          "13.7 lichun divide -> JiaChen / annual star 3")
    check((b["年干支"], b["时间飞星"]["年"]["入中"]) == ("癸卯", 4),
          "13.7 lunar divide -> GuiMao / annual star 4")
    c = F.xuankong(Instant(2024, 2, 6, 12, 0), month_mode="jie")
    d = F.xuankong(Instant(2024, 2, 6, 12, 0), month_mode="lunar")
    check((c["时间飞星"]["月"]["月序"], c["时间飞星"]["月"]["入中"]) == (1, 5),
          "13.7 jie month mode -> month 1 / star 5")
    check((d["时间飞星"]["月"]["月序"], d["时间飞星"]["月"]["入中"]) == (12, 3),
          "13.7 lunar month mode -> month 12 / star 3")

    # 度数入参与山名等价
    e = F.xuankong(t, 315.0, yun=8)
    f = F.xuankong(t, "乾", "巽", yun=8)
    check(e["宅盘"]["坐山"] == "乾" and e["宅盘"]["向首"] == "巽"
          and e["宅盘"]["山盘"] == f["宅盘"]["山盘"]
          and e["宅盘"]["向盘"] == f["宅盘"]["向盘"],
          "degree input 315 == shan name Qian (xiang auto = Xun)")

    # 当前运由日期算（不硬编码）
    check(F.xuankong(Instant(2024, 2, 3, 12, 0))["三元九运"]["运"] == 8
          and F.xuankong(Instant(2024, 2, 5, 12, 0))["三元九运"]["运"] == 9,
          "yun from date: 2024-02-03 -> 8, 2024-02-05 -> 9 (lichun switch)")
    check(F.xuankong(t)["三元九运"]["起止年"] == (2024, 2043),
          "current yun range (2024,2043) computed from date")


# ======================================================================
# 10. 铁律：无吉凶断语
# ======================================================================
BAD_WORDS = ("旺财", "旺丁", "大凶", "吉宅", "凶宅", "发福", "破财", "主财",
             "必主", "大吉", "大败", "损丁", "发财", "福禄", "应凶")

#: 断语层分界：docs/09 **§18 起** 是「星组合吉凶评估（传统断语）」层，
#: 由 `src/wushu/interp_fengshui.py` 规定，按设计允许出现吉凶**术语**
#: （档位「大吉」「大凶」等）。§0–§17 是排盘层，仍严格禁词。
JUDGE_MARK = "## 18. 星组合吉凶评估（传统断语）"

#: 断语层仍禁止的词：概率与必然性表述。
BAD_WORDS_JUDGE = ("概率", "百分之", "一定会", "必定会", "必然发生", "命中注定")


def sec10_tielv():
    note("== 10. 铁律（排盘层禁断语；断语层只在 §18） ==")
    import wushu.fengshui as M
    from wushu.interp_fengshui import DISCLAIMER
    src = io.open(os.path.join(HERE, "..", "src", "wushu", "fengshui.py"),
                  encoding="utf-8").read()
    doc = os.path.join(HERE, "..", "docs", "09-玄空飞星.md")
    full = io.open(doc, encoding="utf-8").read() if os.path.exists(doc) else ""
    idx = full.find(JUDGE_MARK)
    pan, judge = (full, "") if idx < 0 else (full[:idx], full[idx:])
    check(idx >= 0, "docs/09 has the §18 judgement layer (boundary found)")
    hit_src = [w for w in BAD_WORDS if w in src]
    hit_doc = [w for w in BAD_WORDS if w in pan]
    check(not hit_src, "fengshui.py has no judgement words; hits=%r" % hit_src)
    check(not hit_doc,
          "docs/09 pan layer (§0-§17) has no judgement words; hits=%r" % hit_doc)
    r = F.xuankong(Instant(2026, 11, 1, 17, 48), "乾", "巽", yun=8)
    check(not [w for w in BAD_WORDS if w in repr(r)],
          "xuankong() output repr has no judgement words")
    check(M.__doc__ is not None and "不作任何吉凶断语" in M.__doc__,
          "module docstring declares no-judgement rule")
    # 断语层的替代约束：免责原文 + 禁概率词
    hit_judge = [w for w in BAD_WORDS_JUDGE if w in judge]
    check(not hit_judge, "§18 has no probability/inevitability words; hits=%r" % hit_judge)
    check(DISCLAIMER in judge, "§18 carries the disclaimer verbatim")
    check("无评估" in judge, "§18 documents the no-orientation -> no-assessment rule")


def main():
    sec01_luoshu()
    sec02_sanyuan()
    sec03_shan()
    sec04_fei()
    sec05_shanxiang()
    sec06_nianyue()
    sec07_rishi()
    sec08_fangwei()
    sec09_examples()
    sec10_tielv()

    body = "\n".join(log)
    head = "玄空飞星 三源对拍校验（docs/09-玄空飞星.md）\n" + "=" * 62 + "\n"
    tail = "\n" + "=" * 62 + "\n统计：共 %d 项，PASS %d，FAIL %d\n" % (
        len(fails) + sum(1 for l in log if l.startswith("PASS")),
        sum(1 for l in log if l.startswith("PASS")), len(fails))
    io.open(OUT, "w", encoding="utf-8").write(head + body + tail)
    print("\n".join(l for l in log if l.startswith("FAIL")))
    print("checks=%d pass=%d fails=%d" % (
        sum(1 for l in log if l.startswith("PASS")) + len(fails),
        sum(1 for l in log if l.startswith("PASS")), len(fails)))
    print("detail -> %s" % OUT)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
