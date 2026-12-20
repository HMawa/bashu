#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星风水（风水九星）—— L1 术数层。

承 L0 内核 :mod:`wushu.core`（洛书九宫 / 后天八卦 / 二十四山 / 干支 / 节气 / 历法），
只输出「星落何宫」与「组合结构」，**不作任何吉凶断语**。

本模块对外入口：

    xuankong(inst, shan=None, xiang=None, ...) -> dict

其中 ``inst`` 为 :class:`wushu.core.Instant`；``shan`` / ``xiang`` 可用二十四山
山名（如 ``"乾"``）或罗盘度数（如 ``315.0``）。不给山向时只出「时间飞星」
（年/月/日/时四盘 + 五黄/三煞/太岁/岁破），给山向时另出「宅盘」（运盘/山盘/向盘）。

数据与口诀出处见 ``docs/09-玄空飞星.md``；凡流派并存者一律以参数开关表达，
函数 docstring 内注明「流派」字样。
"""

from __future__ import annotations

import dataclasses
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .core import (
    PALACE_DIR,
    PALACE_GUA,
    PALACE_WX,
    ZHI,
    ZHI2PAL,
    Instant,
    day_gz_index,
    fix,
    gz_str,
    wrap9,
)

# ==========================================================================
# 〇、索引约定
# ==========================================================================
# 本模块只用两套索引，其余一律换算到这两套之后再取模：
#
#   宫 (palace)   1..9，洛书九宫宫号：坎1 坤2 震3 巽4 中5 乾6 兑7 艮8 离9。
#                 宫号 == 该宫的「本命星」数（坎宫属一白、坤宫属二黑……），
#                 这是玄空「星数即宫号」的根。
#   星 (star)     1..9，一白..九紫。
#
# 取模分两个工具，**不可混用**：
#
#   wrap9(i) = (i-1) % 9 + 1   → 星号用（值域 1..9，9 不会变成 0）
#   fix(i,9) = i % 9           → RING 下标用（值域 0..8）
#
# 「9 mod 9 = 0」是玄空最常见的编程陷阱：星号若用 ``i % 9`` 写，
# 九紫会被算成零（中宫无色），故星号一律走 wrap9。

RING: Tuple[int, ...] = (5, 6, 7, 8, 9, 1, 2, 3, 4)
"""洛书飞星宫序（顺飞次序），从洛书九宫图直接读出：

    4 9 2
    3 5 7        →  中(5) → 乾(6) → 兑(7) → 艮(8) → 离(9) → 坎(1) → 坤(2) → 震(3) → 巽(4)
    8 1 6

推导：五黄入中时，九星各归本位（六白到乾、七赤到兑、八白到艮、九紫到离、
一白到坎、二黑到坤、三碧到震、四绿到巽），把这条「入中星 → 外八宫」的落宫
次序固定下来，即得 RING。顺飞 = 星号沿 RING 递增，逆飞 = 沿 RING 递减。

注意 RING 是**洛书数序**而不是空间环行（六白在右下、七赤在右中、八白在左下……），
所以不要把「九宫顺时针一圈」当成飞星轨迹——这是常见误解，见文档陷阱条第 1 条。
"""

RING_POS: Dict[int, int] = {pal: i for i, pal in enumerate(RING)}
"""宫号 → 其在 RING 上的下标（0..8）。"""

OPPOSITE: Dict[int, int] = {1: 9, 2: 8, 3: 7, 4: 6, 5: 5, 6: 4, 7: 3, 8: 2, 9: 1}
"""洛书对宫（「合十」对宫）：1↔9、2↔8、3↔7、4↔6，中宫自对。"""


def ring_pal(i: int) -> int:
    """RING 下标（可为任意整数）→ 宫号。注意下标取 ``fix(i, 9)``，不是 wrap9。"""
    return RING[fix(i, 9)]


def ring_pos(pal: int) -> int:
    """宫号 → RING 下标。"""
    return RING_POS[pal]


# 九星名号（紫白九星）
STAR_NAME: Dict[int, str] = {
    1: "一白", 2: "二黑", 3: "三碧", 4: "四绿", 5: "五黄",
    6: "六白", 7: "七赤", 8: "八白", 9: "九紫",
}
STAR_NUM: Dict[str, int] = {v: k for k, v in STAR_NAME.items()}
STAR_ALIAS: Dict[int, str] = {
    1: "贪狼", 2: "巨门", 3: "禄存", 4: "文曲", 5: "廉贞",
    6: "武曲", 7: "破军", 8: "左辅", 9: "右弼",
}
STAR_COLOR: Dict[int, str] = {
    1: "白", 2: "黑", 3: "碧", 4: "绿", 5: "黄",
    6: "白", 7: "赤", 8: "白", 9: "紫",
}
STAR_WX: Dict[int, str] = dict(PALACE_WX)  # 星与所主之宫同五行


def star_label(star: int) -> str:
    """星号 → 「八白左辅」式的完整名号。"""
    return "%s%s" % (STAR_NAME[star], STAR_ALIAS[star])


# ==========================================================================
# 一、三元九运
# ==========================================================================
# 一个「正元」180 年 = 上元60 + 中元60 + 下元60，每元三运、每运 20 年。
# 上元 = 一、二、三运；中元 = 四、五、六运；下元 = 七、八、九运。
#
# 近年正元以「上元一运甲子年」= 公元 1864 年（清同治三年）起算：
#
#   一运 1864–1883 (甲子–癸未)   二运 1884–1903 (甲申–癸卯)  三运 1904–1923 (甲辰–癸亥)
#   四运 1924–1943 (甲子–癸未)   五运 1944–1963 (甲申–癸卯)  六运 1964–1983 (甲辰–癸亥)
#   七运 1984–2003 (甲子–癸未)   八运 2004–2023 (甲申–癸卯)  九运 2024–2043 (甲辰–癸亥)
#
# 派生公式（对 1864 之前/之后任一年均成立，Python 的向下取整除法自然处理负数）：
#   运 = ((Y-1864) // 20) % 9 + 1
#   元 = ((Y-1864) // 60) % 3          （0=上元 1=中元 2=下元）
# 其中 Y 为「干支年」年数（立春换年），不是公历年。

SAN_YUAN_BASE = 1864
"""上元一运甲子年（公元）。切换正元只需改此常量，公式不变。"""

YUAN_NAMES: Tuple[str, str, str] = ("上元", "中元", "下元")


def yun_of_year(y: int) -> int:
    """干支年数 → 运号 1..9。"""
    return ((y - SAN_YUAN_BASE) // 20) % 9 + 1


def yuan_of_year(y: int) -> int:
    """干支年数 → 元号 0..2（0=上元 1=中元 2=下元）。"""
    return ((y - SAN_YUAN_BASE) // 60) % 3


def yuan_name(y: int) -> str:
    return YUAN_NAMES[yuan_of_year(y)]


def yun_years(y: int) -> Tuple[int, int]:
    """干支年数所属运的起止年（含两端），按 ``SAN_YUAN_BASE`` 所在正元直接推。"""
    k = (y - SAN_YUAN_BASE) // 20
    start = SAN_YUAN_BASE + 20 * k
    return (start, start + 19)


def yun_years_of(yun: int, ref_year: int) -> Tuple[int, int]:
    """给定运号 1..9 与其所在「元」的参考年，返回该运起止年（含两端）。

    与 :func:`yun_years` 的区别：``yun_years`` 由年推运，本函数由运推年，供
    「强制指定运号」（排旧宅、查历史宅）时仍能得到正确的起止年。
    元内次序为 ``(yun-1) % 3``（上元 1/2/3、中元 4/5/6、下元 7/8/9 各占 20/40/60 位）。
    """
    if not 1 <= yun <= 9:
        raise ValueError("运号须在 1..9：%r" % (yun,))
    blk = SAN_YUAN_BASE + 60 * ((ref_year - SAN_YUAN_BASE) // 60)
    start = blk + 20 * ((yun - 1) % 3)
    return (start, start + 19)


#: 近年正元的三元九运表（与 ``yun_of_year`` 完全一致，供文档/校验对拍用）
SAN_YUAN_TABLE: Tuple[Tuple[int, str, int, int, str], ...] = (
    (1, "上元", 1864, 1883, "一白"),
    (2, "上元", 1884, 1903, "二黑"),
    (3, "上元", 1904, 1923, "三碧"),
    (4, "中元", 1924, 1943, "四绿"),
    (5, "中元", 1944, 1963, "五黄"),
    (6, "中元", 1964, 1983, "六白"),
    (7, "下元", 1984, 2003, "七赤"),
    (8, "下元", 2004, 2023, "八白"),
    (9, "下元", 2024, 2043, "九紫"),
)


# ==========================================================================
# 二、二十四山全表（含所属卦、三元龙、阴阳）
# ==========================================================================
# 二十四山每山 15°，子山正中 0°，顺时针递增（与 docs/00 §11.1 一致）：
#
#   子0 癸15 丑30 艮45 寅60 甲75 卯90 乙105 辰120 巽135 巳150 丙165
#   午180 丁195 未210 坤225 申240 庚255 酉270 辛285 戌300 乾315 亥330 壬345
#
# 每卦 45°，正对三山，山序恒为「地元龙 → 天元龙 → 人元龙」（角度递增）：
#
#   坎 壬子癸 / 艮 丑艮寅 / 震 甲卯乙 / 巽 辰巽巳
#   离 丙午丁 / 坤 未坤申 / 兑 庚酉辛 / 乾 戌乾亥

SHAN24: Tuple[str, ...] = (
    "子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳", "丙",
    "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬",
)
"""二十四山，按角度升序（下标 i ↔ 中心角 i*15°）。"""

GONG_SHAN: Dict[int, Tuple[str, str, str]] = {
    1: ("壬", "子", "癸"),   # 坎
    2: ("未", "坤", "申"),   # 坤
    3: ("甲", "卯", "乙"),   # 震
    4: ("辰", "巽", "巳"),   # 巽
    6: ("戌", "乾", "亥"),   # 乾
    7: ("庚", "酉", "辛"),   # 兑
    8: ("丑", "艮", "寅"),   # 艮
    9: ("丙", "午", "丁"),   # 离
}
"""宫号 → (地元龙山, 天元龙山, 人元龙山)。中宫无山，故无 5。"""

YUAN3: Tuple[str, str, str] = ("地", "天", "人")
YUAN3_FULL: Dict[str, str] = {"地": "地元龙", "天": "天元龙", "人": "人元龙"}
YUAN_IDX: Dict[str, int] = {y: i for i, y in enumerate(YUAN3)}

#: 三元龙阴阳表（《三元九运》「二十四山地天人元龙阴阳属性」原文）：
#:
#:   　　　　阳　　　　　阴
#:   地元龙　甲庚壬丙　　辰戌丑未
#:   天元龙　乾坤艮巽　　子午卯酉
#:   人元龙　寅申巳亥　　癸丁乙辛
#:
#: 一句判据（本库用它交叉校验全表）：
#:   天元龙 / 人元龙：所在卦为四隅卦(坤巽乾艮)则阳，四正卦(坎震离兑)则阴；
#:   地元龙：恰好相反，四隅卦则阴（辰戌丑未），四正卦则阳（甲庚壬丙）。
SHAN_META: Tuple[Tuple[str, str, str], ...] = (
    ("子", "天", "阴"), ("癸", "人", "阴"), ("丑", "地", "阴"), ("艮", "天", "阳"),
    ("寅", "人", "阳"), ("甲", "地", "阳"), ("卯", "天", "阴"), ("乙", "人", "阴"),
    ("辰", "地", "阴"), ("巽", "天", "阳"), ("巳", "人", "阳"), ("丙", "地", "阳"),
    ("午", "天", "阴"), ("丁", "人", "阴"), ("未", "地", "阴"), ("坤", "天", "阳"),
    ("申", "人", "阳"), ("庚", "地", "阳"), ("酉", "天", "阴"), ("辛", "人", "阴"),
    ("戌", "地", "阴"), ("乾", "天", "阳"), ("亥", "人", "阳"), ("壬", "地", "阳"),
)
"""二十四山 → (元龙, 阴阳)；顺序与 ``SHAN24`` 一致。"""

SHAN_DEG: Dict[str, float] = {s: float(i * 15) for i, s in enumerate(SHAN24)}
YUAN_OF_SHAN: Dict[str, str] = {s: y for s, y, _ in SHAN_META}
YY_OF_SHAN: Dict[str, str] = {s: yy for s, _, yy in SHAN_META}
GONG_OF_SHAN: Dict[str, int] = {s: g for g, ss in GONG_SHAN.items() for s in ss}

GONG_SHAN_BY_YUAN: Dict[int, Dict[str, str]] = {
    g: dict(zip(YUAN3, ss)) for g, ss in GONG_SHAN.items()
}
"""宫号 → {元龙: 山}，用于「以星数找宫、以元龙找山」。"""

SI_ZHU_GUA: Tuple[int, ...] = (2, 4, 6, 8)
"""四隅卦（坤巽乾艮）；``SI_ZHENG_GUA`` 为四正卦（坎震离兑）。"""
SI_ZHENG_GUA: Tuple[int, ...] = (1, 3, 7, 9)


def shan_of_deg(deg: float) -> str:
    """罗盘度数 → 所压二十四山山名。0° 为子山正中，每山 15°。"""
    return SHAN24[int(((deg % 360.0) + 7.5) // 15) % 24]


GONG_BY_45: Tuple[int, ...] = (1, 8, 3, 4, 9, 2, 7, 6)
"""以坎宫为第 0 段（跨 337.5°–22.5°），顺时针每 45° 一段的宫号序列。"""


def gong_of_deg(deg: float) -> int:
    """罗盘度数 → 所属卦宫宫号（每卦 45°，坎宫跨 337.5°–22.5°）。"""
    idx = int(((deg % 360.0) + 22.5) // 45) % 8
    return GONG_BY_45[idx]


def xiang_of_shan(shan: str) -> str:
    """坐山 → 向首（对面 180°，同一元龙）。"""
    return shan_of_deg(SHAN_DEG[shan] + 180.0)


# --------------------------------------------------------------------------
# 兼向 / 空亡判据
# --------------------------------------------------------------------------
# 通行分法：每山 15°，中心 9° 为「下卦」（正向），两侧各 3° 为「兼向」（替卦）。
# 故一山自中心 ±4.5° 内为下卦，±4.5°–±7.5° 为兼向；正压山界为「小空亡」，
# 正压卦界（= 每三山一界）为「大空亡」（大空亡是小空亡的子集）。
JIAN_XIANG_HALF = 4.5
"""下卦（正向）的半宽，度。"""


def jian_xiang_of_deg(deg: float) -> str:
    """罗盘度数 → ``"下卦"`` / ``"兼向"`` / ``"空亡"``。"""
    d = deg % 360.0
    off = abs(((d + 7.5) % 15.0) - 7.5)  # 0 = 山正中, 7.5 = 山界
    if off > 7.4:
        return "空亡"
    return "下卦" if off <= JIAN_XIANG_HALF else "兼向"


def kong_wang_of_deg(deg: float, tol: float = 0.1) -> Optional[str]:
    """是否压线：返回 ``"大空亡"`` / ``"小空亡"`` / ``None``。

    山界在 7.5°+15k（小空亡），卦界在 22.5°+45k（大空亡，必同时是山界）。
    """
    d = deg % 360.0
    off = abs(((d + 7.5) % 15.0) - 7.5)         # 0=山正中，7.5=山界
    if off < 7.5 - tol:
        return None
    r = (d - 22.5) % 45.0                        # 0=卦界
    if min(r, 45.0 - r) < tol:
        return "大空亡"
    return "小空亡"


# 兼向挨星（替卦）诀：
#   子癸甲申贪狼一；坤壬乙卯未二黑；戌乾亥辰巽巳六；丙艮辛酉丑七赤；寅午庚丁九紫行。
# 替星只用 1/2/6/7/9（三碧禄存、八白左辅不入替）。
TI_GUA: Dict[str, int] = {
    "子": 1, "癸": 1, "甲": 1, "申": 1,
    "坤": 2, "壬": 2, "乙": 2, "卯": 2, "未": 2,
    "戌": 6, "乾": 6, "亥": 6, "辰": 6, "巽": 6, "巳": 6,
    "丙": 7, "艮": 7, "辛": 7, "酉": 7, "丑": 7,
    "寅": 9, "午": 9, "庚": 9, "丁": 9,
}


# ==========================================================================
# 三、飞星核心：入中 + 顺逆飞
# ==========================================================================


def fei(center: int, forward: bool = True) -> Dict[int, int]:
    """某星入中宫后飞布九宫。

    :param center: 入中之星 1..9
    :param forward: True=顺飞（星号沿 RING 递增），False=逆飞
    :return: ``{宫号: 星号}``，9 个键。

    顺飞第 k 位（k=0 为中宫）得 ``wrap9(center + k)``；逆飞得 ``wrap9(center - k)``。
    """
    out: Dict[int, int] = {}
    for k, pal in enumerate(RING):
        out[pal] = wrap9(center + (k if forward else -k))
    return out


def fei_pos(center: int, forward: bool, star: int) -> int:
    """``fei`` 的位置版：给定入中星与目标星，反查该星落于何宫。

    与 ``fei`` 互为逆运算——直接用环距公式求，不依赖盘子本身，便于独立校验：
    星 ``star`` 距中星的环距 k 满足 ``wrap9(center + k) == star``（顺飞），
    逆飞则为 ``wrap9(center - k) == star``。
    """
    k = fix((star - center) if forward else (center - star), 9)
    return RING[k]


def ji_gong(mode: int = 8) -> int:
    """五黄寄宫：五黄无卦，为山/向星入中时须寄坤(2)或寄艮(8)方能判阴阳。

    流派：一说「前十年寄坤、后十年寄艮」（《三元九运》「落中五宫时需遁宫」条），
    一说「上元寄坤、下元寄艮」。**但**：坤宫与艮宫同元龙之山阴阳相同
    （地元 未/丑同阴、天元 坤/艮同阳、人元 申/寅同阳），故寄坤寄艮所得顺逆
    恒等，本库默认寄艮(8)，参数仅供对照。
    """
    if mode not in (2, 8):
        raise ValueError("寄宫只能是 2（坤）或 8（艮）：%r" % (mode,))
    return mode


def _forward_from_star(center: int, yuan: str, mode: int = 8) -> bool:
    """以入中之星找其「本宫」，取该宫同元龙之山，阳则顺飞、阴则逆飞。"""
    g = center if center != 5 else ji_gong(mode)
    other = GONG_SHAN_BY_YUAN[g][yuan]
    return YY_OF_SHAN[other] == "阳"


def yun_pan(yun: int) -> Dict[int, int]:
    """运盘（父母三般卦之「三般」）：当运星入中宫，**顺飞**九宫。"""
    return fei(yun, True)


def shan_xiang_pan(
    yun: int,
    shan: str,
    xiang: str,
    mode: str = "xiagua",
    jigong: int = 8,
) -> Dict[str, object]:
    """山盘 / 向盘（玄空双星）。

    步骤：
      1. 起当运星入中的运盘 ``yun_pan(yun)``；
      2. **山星入中** = 运盘于坐山所在宫的星；**向星入中** = 运盘于向首所在宫的星；
      3. 顺逆：取该入中之星的本宫（星数=宫号；若为 5 则寄坤/艮），
         在该宫中找与坐山/向首**同元龙**的另一山，阳顺阴逆；
      4. 依顺逆飞布，得山盘与向盘。

    ``mode="tigua"`` 走兼向替卦：入中星改用 :data:`TI_GUA` 替星，
    顺逆判据同法。**替卦的入中与顺逆细节流派不一，本库按上述通行做法实现，
    属 ⚠️待核实项，默认不启用。**
    """
    if shan not in GONG_OF_SHAN:
        raise ValueError("未知坐山：%r" % (shan,))
    if xiang not in GONG_OF_SHAN:
        raise ValueError("未知向首：%r" % (xiang,))
    pan_yun = yun_pan(yun)
    g_shan = GONG_OF_SHAN[shan]
    g_xiang = GONG_OF_SHAN[xiang]

    c_shan = pan_yun[g_shan]
    c_xiang = pan_yun[g_xiang]
    if mode == "tigua":
        c_shan = TI_GUA[shan]
        c_xiang = TI_GUA[xiang]

    fwd_shan = _forward_from_star(c_shan, YUAN_OF_SHAN[shan], jigong)
    fwd_xiang = _forward_from_star(c_xiang, YUAN_OF_SHAN[xiang], jigong)

    pan_shan = fei(c_shan, fwd_shan)
    pan_xiang = fei(c_xiang, fwd_xiang)

    return {
        "运盘": pan_yun,
        "山盘": pan_shan,
        "向盘": pan_xiang,
        "坐山": shan,
        "向首": xiang,
        "山宫": g_shan,
        "向宫": g_xiang,
        "山星入中": c_shan,
        "向星入中": c_xiang,
        "山星顺逆": "顺" if fwd_shan else "逆",
        "向星顺逆": "顺" if fwd_xiang else "逆",
        "山星定阴阳": GONG_SHAN_BY_YUAN[c_shan if c_shan != 5 else jigong][YUAN_OF_SHAN[shan]],
        "向星定阴阳": GONG_SHAN_BY_YUAN[c_xiang if c_xiang != 5 else jigong][YUAN_OF_SHAN[xiang]],
        "兼向法": "替卦" if mode == "tigua" else "下卦",
    }


# ==========================================================================
# 四、年 / 月 / 日 / 时 紫白飞星
# ==========================================================================


def nian_star(gz_year: int) -> int:
    """年星入中之数。

    《五要奇書·年家白星起例》：「上元甲子起一白，中元四綠却爲頭。下元七赤兌方是，
    逆尋年分順宮遊。」——即上元甲子年一白入中、中元甲子年四绿、下元甲子年七赤，
    逐年**逆退一位**，该年再顺飞九宫。

    对公元 1864 年（上元甲子）锚定后闭式化：``入中 = wrap9(1991 - Y)``。
    自验：1864→1、1924→4、1984→7、2000→9、2024→3、2025→2、2044→1。
    """
    return wrap9(1991 - gz_year)


def nian_pan(gz_year: int) -> Dict[int, int]:
    """年星盘（年星入中后顺飞）。"""
    return fei(nian_star(gz_year), True)


YUE_BASE: Dict[int, int] = {0: 8, 1: 5, 2: 2}
"""月星正月入中：按年支三合组取。

《五要奇書·月家白星起例》原文：「子午卯酉年，正月起八白，辰戍丑未年，正月起
五黃，寅申巳亥年，正月起二黑。」组序为 ``年支序 % 3``：0=子午卯酉(四正)、
1=辰戌丑未(四季)、2=寅申巳亥(四孟)。
"""


def yue_star(year_zhi_idx: int, month_no: int) -> int:
    """月星入中之数。

    :param year_zhi_idx: 年支序（子=0 … 亥=11）
    :param month_no: 月序，**正月(寅)=1**，逐月 +1（闰月不计）
    :return: 入中星 1..9

    公式 ``wrap9(8 - 3*(year_zhi_idx%3) - (month_no-1))``，即正月定基后逐月**逆退**。
    自验（《月家白星起例》口诀「四孟巽宫四仲兑」「每月過一宮」）：
      寅年(四孟) 正月入中 2 → 顺飞 一白在巽 ✓；二月入中 1 → 一白在中 ✓；
      三月入中 9 → 一白在乾 ✓；子年(四正) 正月入中 8 → 一白在兑 ✓。
    """
    return wrap9(8 - 3 * (year_zhi_idx % 3) - (month_no - 1))


def yue_pan(year_zhi_idx: int, month_no: int) -> Dict[int, int]:
    return fei(yue_star(year_zhi_idx, month_no), True)


# 日家白星起例（《五要奇書·日家白星起例》原文）：
#   口诀「日家白法不難求，二十四炁六宮周。冬至雨水及谷雨，陽順一四七中遊。
#         夏至處暑霜降後，九六三星逆行求。」
#   冬至後甲子為上元起一白、雨水甲子為中元起七赤、谷雨甲子為下元起四綠，並順布；
#   夏至後甲子為上元起九紫、處暑甲子為中元起三碧、霜降甲子為下元起六白，並逆布。
#
# 六大节气把回归年切成六段，每段约 60 日（≈ 一个甲子），段内恰有一个甲子日：
#   段 0 [冬至 270°, 雨水 330°)  起 1 顺
#   段 1 [雨水 330°, 谷雨  30°)  起 7 顺
#   段 2 [谷雨  30°, 夏至  90°)  起 4 顺
#   段 3 [夏至  90°, 处暑 150°)  起 9 逆
#   段 4 [处暑 150°, 霜降 210°)  起 3 逆
#   段 5 [霜降 210°, 冬至 270°)  起 6 逆
DAY_STAR_BLOCKS: Tuple[Tuple[str, str, int, bool], ...] = (
    ("冬至–雨水", "上元", 1, True),
    ("雨水–谷雨", "中元", 7, True),
    ("谷雨–夏至", "下元", 4, True),
    ("夏至–处暑", "上元", 9, False),
    ("处暑–霜降", "中元", 3, False),
    ("霜降–冬至", "下元", 6, False),
)

DAY_STAR_SINGLE: Tuple[Tuple[int, bool], Tuple[int, bool]] = ((1, True), (9, False))
"""单一起点流派：仅以二分二至为界，冬至后甲子起一白顺、夏至后甲子起九紫逆。"""


def day_block(solar_lon: float) -> int:
    """太阳视黄经 → 日家白星段号 0..5（270°=冬至为段 0 起点）。"""
    return int(((solar_lon - 270.0) % 360.0) // 60.0)


def ri_star(day_gz: int, solar_lon: float, mode: str = "sanyuan") -> Dict[str, object]:
    """日星入中之数与「起法」信息。

    :param day_gz: 日干支序 0..59（甲子=0）
    :param solar_lon: 当日太阳视黄经（度）
    :param mode: ``"sanyuan"``（六节气分三元，默认）或 ``"single"``（单一起点流派）
    :return: ``{"入中", "段", "元", "起星", "顺逆", "日干支序"}``

    段内入中 = ``wrap9(起星 ± (日干支序))``（段内以甲子日为第 0 日）。
    """
    n = fix(day_gz, 60)
    if mode == "single":
        half = 0 if ((solar_lon - 270.0) % 360.0) < 180.0 else 1
        start, fwd = DAY_STAR_SINGLE[half]
        seg = "冬至–夏至" if half == 0 else "夏至–冬至"
        yname = "阳" if half == 0 else "阴"
    else:
        b = day_block(solar_lon)
        seg, yname, start, fwd = DAY_STAR_BLOCKS[b]
        seg = "%s(段%d)" % (seg, b)
    center = wrap9(start + n) if fwd else wrap9(start - n)
    return {
        "入中": center,
        "段": seg,
        "元": yname,
        "起星": start,
        "顺逆": "顺" if fwd else "逆",
        "日干支序": n,
    }


def ri_pan(day_gz: int, solar_lon: float, mode: str = "sanyuan") -> Dict[int, int]:
    return fei(ri_star(day_gz, solar_lon, mode)["入中"], True)


# 时家白星起例（《五要奇書·時家白星起例》原文）：
#   口诀「時家白法更精微，須知二至與三時。冬至三元一四七，子酉宫中順布之。
#         夏至九六三星逆，九星挨巽震排之。順逆兩邊如日例，戌丑亥寅一般施。」
#   冬至後：子卯酉日 子時起一白、丑時二黑，順行；
#           辰戌丑未日 子時起七赤、丑時八白，順行；
#           寅申巳亥日 子時起四綠、丑時五黃，順行。
#   夏至後：子卯酉日 子時起九紫、丑時八白，逆行；
#           辰戌丑未日 子時起三碧、丑時二黑，逆行；
#           寅申巳亥日 子時起六白、丑時五黃，逆行。
SHI_BASE: Dict[bool, Dict[int, int]] = {
    True: {0: 1, 1: 7, 2: 4},    # 冬至→夏至（阳局，顺）: 四正/四季/四孟
    False: {0: 9, 1: 3, 2: 6},   # 夏至→冬至（阴局，逆）
}


def shi_star(day_zhi_idx: int, hour_zhi_idx: int, solar_lon: float) -> Dict[str, object]:
    """时星入中之数与起法信息。

    :param day_zhi_idx: 日支序（子=0…亥=11）
    :param hour_zhi_idx: 时支序（子=0…亥=11）
    :param solar_lon: 太阳视黄经（度），用于判二至分野
    :return: ``{"入中","局","起星","顺逆","时支序"}``

    二至分野：黄经 ∈[270°,360°)∪[0°,90°) 为冬至→夏至（阳局，顺飞）；
    其余为夏至→冬至（阴局，逆飞）。
    """
    yang = ((solar_lon - 270.0) % 360.0) < 180.0
    grp = day_zhi_idx % 3
    start = SHI_BASE[yang][grp]
    fwd = yang
    k = fix(hour_zhi_idx, 12)
    center = wrap9(start + k) if fwd else wrap9(start - k)
    return {
        "入中": center,
        "局": "冬至后（阳局，顺）" if yang else "夏至后（阴局，逆）",
        "起星": start,
        "顺逆": "顺" if fwd else "逆",
        "时支序": k,
    }


def shi_pan(day_zhi_idx: int, hour_zhi_idx: int, solar_lon: float) -> Dict[int, int]:
    return fei(shi_star(day_zhi_idx, hour_zhi_idx, solar_lon)["入中"], True)


# ==========================================================================
# 五、方位煞（只给位置，不给吉凶）
# ==========================================================================


def wu_huang_gong(pan: Dict[int, int]) -> int:
    """五黄落宫：盘上星号为 5 的宫。"""
    for pal, star in pan.items():
        if star == 5:
            return pal
    raise ValueError("盘中没有五黄")  # 九星俱全时不会发生


TZ_NAMES = {
    1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离",
}

# 三煞（三杀）：按年支三合局取「会方」，年支序 % 4 分组
#   申子辰(水局) → 煞南 巳午未 (离宫) ；巳酉丑(金局) → 煞东 寅卯辰 (震宫)
#   寅午戌(火局) → 煞北 亥子丑 (坎宫) ；亥卯未(木局) → 煞西 申酉戌 (兑宫)
SAN_SHA: Dict[int, Tuple[str, str, str, Tuple[str, str, str]]] = {
    0: ("申子辰", "南（巳午未）", "离宫", ("巳", "午", "未")),
    1: ("巳酉丑", "东（寅卯辰）", "震宫", ("寅", "卯", "辰")),
    2: ("寅午戌", "北（亥子丑）", "坎宫", ("亥", "子", "丑")),
    3: ("亥卯未", "西（申酉戌）", "兑宫", ("申", "酉", "戌")),
}


def san_sha(year_zhi_idx: int) -> Dict[str, object]:
    """三煞方位：年支三合局之冲会方。只给方位与三山，不作吉凶断语。"""
    grp, direc, gong_name, shans = SAN_SHA[year_zhi_idx % 4]
    return {
        "三合局": grp,
        "方位": direc,
        "卦宫": gong_name,
        "三山": shans,
        "度数区间": (SHAN_DEG[shans[0]] - 7.5, SHAN_DEG[shans[2]] + 7.5),
    }


def tai_sui(year_zhi_idx: int) -> Dict[str, object]:
    """太岁与岁破方位。

    太岁 = 年支所在之方（十二支各占 30°，子支中心 0°）；八卦层面取包含该支中心的卦宫。
    岁破 = 太岁对宫（洛书合十对宫，1↔9、2↔8、3↔7、4↔6）。
    """
    zhi = ZHI[year_zhi_idx]
    gong = ZHI2PAL[year_zhi_idx]
    po_gong = OPPOSITE[gong]
    po_zhi = ZHI[(year_zhi_idx + 6) % 12]
    c = SHAN_DEG[zhi]
    return {
        "年支": zhi,
        "太岁": {
            "支": zhi,
            "宫": gong,
            "卦": TZ_NAMES[gong],
            "方位": PALACE_DIR[gong],
            "中心度": c,
            "扇区": ((c - 15.0) % 360.0, (c + 15.0) % 360.0),
        },
        "岁破": {
            "支": po_zhi,
            "宫": po_gong,
            "卦": TZ_NAMES[po_gong],
            "方位": PALACE_DIR[po_gong],
            "中心度": (c + 180.0) % 360.0,
        },
    }


# ==========================================================================
# 六、宅盘组合结构（只述结构，不断吉凶）
# ==========================================================================


def pan_structure(pan_shan: Dict[int, int], pan_xiang: Dict[int, int],
                  pan_yun: Dict[int, int], shan: str, xiang: str) -> Dict[str, object]:
    """三盘叠加后的**结构事实**（不含任何吉凶判断）。"""
    g_shan = GONG_OF_SHAN[shan]
    g_xiang = GONG_OF_SHAN[xiang]
    same = [p for p in range(1, 10) if pan_shan[p] == pan_xiang[p]]
    return {
        "坐山宫": g_shan,
        "向首宫": g_xiang,
        "坐山宫运星": pan_yun[g_shan],
        "向首宫运星": pan_yun[g_xiang],
        "山星到山": pan_shan[g_shan],
        "向星到向": pan_xiang[g_xiang],
        "向星到山": pan_xiang[g_shan],
        "山星到向": pan_shan[g_xiang],
        "双星同宫": same,
        "山星=向星于山宫": pan_shan[g_shan] == pan_xiang[g_shan],
        "山星=向星于向宫": pan_shan[g_xiang] == pan_xiang[g_xiang],
        "五黄于山宫": pan_shan[g_shan] == 5 or pan_xiang[g_shan] == 5,
        "五黄于向宫": pan_shan[g_xiang] == 5 or pan_xiang[g_xiang] == 5,
    }


# ==========================================================================
# 七、对外入口
# ==========================================================================


def _as_shan(x: Union[str, float, int]) -> str:
    if isinstance(x, str):
        if x not in GONG_OF_SHAN:
            raise ValueError("未知山名：%r（应为二十四山之一）" % (x,))
        return x
    return shan_of_deg(float(x))


def _grid(pan: Dict[int, int]) -> Tuple[Tuple[int, int, int], ...]:
    """宫号→星 的盘 → 3×3 洛书图（巽4 离9 坤2 / 震3 中5 兑7 / 艮8 坎1 乾6）。"""
    order = ((4, 9, 2), (3, 5, 7), (8, 1, 6))
    return tuple(tuple(pan[p] for p in row) for row in order)


def format_pan(pan: Dict[int, int]) -> str:
    """把盘格式化成三行文本（左上=巽 上=离 右上=坤 …）。"""
    return "\n".join(" ".join("%d" % v for v in row) for row in _grid(pan))


def xuankong(
    inst: Instant,
    shan: Union[str, float, None] = None,
    xiang: Union[str, float, None] = None,
    yun: Optional[int] = None,
    year_divide: Optional[str] = None,
    month_mode: str = "jie",
    day_mode: str = "sanyuan",
    jianxiang_mode: str = "xiagua",
    jigong: int = 8,
) -> dict:
    """玄空飞星排盘总入口。

    :param inst: :class:`wushu.core.Instant`
    :param shan: 坐山（山名或罗盘度数）；与 ``xiang`` 同时给出才出宅盘
    :param xiang: 向首（山名或度数）；缺省时由 ``shan`` + 180° 自动导出
    :param yun: 强制指定运号 1..9；缺省由日期经 ``yun_of_year`` 算
    :param year_divide: 年干支换年口径 ``"lichun"``（默认，立春）或 ``"lunar"``（正月初一）

    流派开关：
      * ``year_divide``   年星换年：立春 / 正月初一
      * ``month_mode``    月星月序：``"jie"`` 节气月（寅=1，默认）/ ``"lunar"`` 农历月
      * ``day_mode``      日星起法：``"sanyuan"`` 六节气分三元（默认）/ ``"single"`` 单一起点
      * ``jianxiang_mode`` ``"xiagua"`` 下卦（默认）/ ``"tigua"`` 兼向替卦（⚠️待核实）
      * ``jigong``        五黄寄宫 2 或 8（两者顺逆恒等，默认 8）

    :return: dict；顶层键为中文，见模块 docstring 与文档 §7。
    """
    if year_divide is not None and year_divide != inst.year_divide:
        inst = dataclasses.replace(inst, year_divide=year_divide)

    gz_year = inst.bazi_year if inst.year_divide == "lichun" else inst.lunar.year
    year_gz_i = inst.year_gz
    year_zhi_i = fix(year_gz_i, 12)
    day_gz = inst.day_gz
    day_gz_i = day_gz_index(inst.day_jdn)
    day_zhi_i = fix(day_gz_i, 12)
    hour_zhi_i = ZHI.index(inst.hour_zhi)

    if yun is None:
        yun = yun_of_year(gz_year)
    if not 1 <= yun <= 9:
        raise ValueError("运号须在 1..9：%r" % (yun,))

    lon = inst.solar_longitude

    # ---- 时间飞星 ----
    ny = nian_star(gz_year)
    mn = month_no = (
        fix(ZHI.index(inst.month_zhi) - 2, 12) + 1 if month_mode == "jie"
        else inst.lunar.month
    )
    mi = yue_star(year_zhi_i, mn)
    ri = ri_star(day_gz_i, lon, day_mode)
    si = shi_star(day_zhi_i, hour_zhi_i, lon)

    pan_nian = fei(ny, True)
    pan_yue = fei(mi, True)
    pan_ri = fei(ri["入中"], True)
    pan_shi = fei(si["入中"], True)

    out: dict = {
        "术": "玄空飞星风水",
        "说明": "只排「星落何宫」与组合结构；不含吉凶断语。",
        "日期": "%04d-%02d-%02d %02d:%02d" % (inst.y, inst.m, inst.d, inst.hh, inst.mi),
        "年干支": gz_str(year_gz_i),
        "年支": ZHI[year_zhi_i],
        "月干支": gz_str(inst.month_gz),
        "日干支": gz_str(day_gz_i),
        "时干支": gz_str(inst.hour_gz),
        "太阳黄经": round(lon, 4),
        "三元九运": {
            "元": YUAN_NAMES[(yun - 1) // 3],
            "运": yun,
            "运星": STAR_NAME[yun],
            "起止年": yun_years_of(yun, gz_year),
        },
        "口径": {
            "年干支换年": inst.year_divide,
            "月序": "节气月（寅=1）" if month_mode == "jie" else "农历月",
            "日星起法": day_mode,
            "兼向法": jianxiang_mode,
            "五黄寄宫": jigong,
        },
        "时间飞星": {
            "年": {"入中": ny, "盘": pan_nian, "五黄宫": wu_huang_gong(pan_nian)},
            "月": {"入中": mi, "月序": mn, "盘": pan_yue, "五黄宫": wu_huang_gong(pan_yue),
                   "起法": {"正月入中": YUE_BASE[year_zhi_i % 3]}},
            "日": {"入中": ri["入中"], "盘": pan_ri, "五黄宫": wu_huang_gong(pan_ri),
                   "段": ri["段"], "顺逆": ri["顺逆"], "起星": ri["起星"]},
            "时": {"入中": si["入中"], "盘": pan_shi, "五黄宫": wu_huang_gong(pan_shi),
                   "局": si["局"], "顺逆": si["顺逆"], "起星": si["起星"]},
        },
        "方位煞": {
            "三煞": san_sha(year_zhi_i),
            "太岁": tai_sui(year_zhi_i)["太岁"],
            "岁破": tai_sui(year_zhi_i)["岁破"],
        },
        "运盘": yun_pan(yun),
        "运盘图": format_pan(yun_pan(yun)),
    }

    if shan is not None:
        shan = _as_shan(shan)
        xiang = _as_shan(xiang) if xiang is not None else xiang_of_shan(shan)
        spr = shan_xiang_pan(yun, shan, xiang, jianxiang_mode, jigong)
        pan_shan = spr["山盘"]
        pan_xiang = spr["向盘"]
        pan_yun = spr["运盘"]
        grid = []
        for pal in range(1, 10):
            grid.append({
                "宫": pal,
                "卦": PALACE_GUA[pal],
                "方位": PALACE_DIR[pal],
                "五行": PALACE_WX[pal],
                "运星": pan_yun[pal],
                "山星": pan_shan[pal],
                "向星": pan_xiang[pal],
            })
        out["宅盘"] = {
            "坐山": shan,
            "向首": xiang,
            "坐山度数": SHAN_DEG[shan],
            "向首度数": SHAN_DEG[xiang],
            "坐山元龙": YUAN3_FULL[YUAN_OF_SHAN[shan]],
            "坐山阴阳": YY_OF_SHAN[shan],
            "向首元龙": YUAN3_FULL[YUAN_OF_SHAN[xiang]],
            "向首阴阳": YY_OF_SHAN[xiang],
            "山星入中": spr["山星入中"],
            "向星入中": spr["向星入中"],
            "山星顺逆": spr["山星顺逆"],
            "向星顺逆": spr["向星顺逆"],
            "山盘": pan_shan,
            "向盘": pan_xiang,
            "运盘": pan_yun,
            "九宫": grid,
            "结构": pan_structure(pan_shan, pan_xiang, pan_yun, shan, xiang),
            "五黄": {
                "运盘": wu_huang_gong(pan_yun),
                "山盘": wu_huang_gong(pan_shan),
                "向盘": wu_huang_gong(pan_xiang),
            },
        }
    return out


__all__ = [
    "RING", "RING_POS", "OPPOSITE", "ring_pal", "ring_pos",
    "STAR_NAME", "STAR_NUM", "STAR_ALIAS", "STAR_COLOR", "STAR_WX", "star_label",
    "SAN_YUAN_BASE", "YUAN_NAMES", "yun_of_year", "yuan_of_year", "yuan_name",
    "yun_years", "yun_years_of", "SAN_YUAN_TABLE",
    "SHAN24", "SHAN_DEG", "GONG_SHAN", "YUAN3", "YUAN3_FULL", "SHAN_META",
    "YUAN_OF_SHAN", "YY_OF_SHAN", "GONG_OF_SHAN", "GONG_SHAN_BY_YUAN",
    "SI_ZHU_GUA", "SI_ZHENG_GUA", "shan_of_deg", "gong_of_deg", "xiang_of_shan",
    "JIAN_XIANG_HALF", "jian_xiang_of_deg", "kong_wang_of_deg", "TI_GUA",
    "fei", "fei_pos", "ji_gong", "yun_pan", "shan_xiang_pan",
    "nian_star", "nian_pan", "YUE_BASE", "yue_star", "yue_pan",
    "DAY_STAR_BLOCKS", "DAY_STAR_SINGLE", "day_block", "ri_star", "ri_pan",
    "SHI_BASE", "shi_star", "shi_pan",
    "wu_huang_gong", "san_sha", "tai_sui", "pan_structure",
    "format_pan", "xuankong",
]
