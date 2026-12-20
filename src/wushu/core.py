"""五术统一内核 —— 历法 + 干支 + 卦象 + 九宫（纯标准库，无第三方依赖）。

设计约束
--------
1. **单一时间入口**：一切派生量只从 ``Instant``（公历时刻 + 时区 + 经度）出发，
   不允许各术自己解析日期字符串。
2. **数字索引集中**：天干 0–9、地支 0–11、宫位 0–11（寅=0）、九宫 1–9 全部由本模块定义。
3. **表优先、公式次之**：口诀类数据一律硬编码成表，公式只做索引换算，
   每张表在 ``tests/test_core.py`` 里都有断言。
4. 精度声明：节气/朔望用 Meeus 低精度解析式，误差量级 ±15 分钟（详见 docs/00 §13、
   docs/03 §7）。生产环境应换成 1900–2100 离线节气表，接口不变。

对应规格文档：docs/00-历法与干支基础.md（唯一定义源）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Iterable, Sequence

# =====================================================================
# 0. 基础常量
# =====================================================================

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

WX = "木火土金水"
WX_GAN = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
WX_ZHI = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}

SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}   # 我生
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}       # 我克
BEI_SHENG = {v: k for k, v in SHENG.items()}                          # 生我
BEI_KE = {v: k for k, v in KE.items()}                                # 克我

SHENGXIAO = "鼠牛虎兔龙蛇马羊猴鸡狗猪"
ZHI_YINYANG = ["阳", "阴"] * 6          # 子阳丑阴…
GAN_YINYANG = ["阳", "阴"] * 5          # 甲阳乙阴…

#: 地支藏干（本气/中气/余气），docs/00 §3
CANG_GAN = {"子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"],
            "卯": ["乙"], "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"],
            "午": ["丁", "己"], "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"],
            "酉": ["辛"], "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"]}

#: 纳音三十对（docs/00 §4.2），索引 = 六十甲子序号 // 2
NAYIN30 = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金", "山头火",
    "涧下水", "城头土", "白蜡金", "杨柳木", "泉中水", "屋上土",
    "霹雳火", "松柏木", "长流水", "沙中金", "山下火", "平地木",
    "壁上土", "金箔金", "覆灯火", "天河水", "大驿土", "钗钏金",
    "桑柘木", "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]

#: 十二长生（顺序固定），docs/00 §10
SHENG12 = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰",
           "病", "死", "墓", "绝", "胎", "养"]
#: 十干长生位（丙戊同宫、丁己同宫）
CHANGSHENG = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
              "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}

#: 六神（自初爻向上循环），docs/01 §2.6
LIUSHEN = ["青龙", "朱雀", "勾陈", "螣蛇", "白虎", "玄武"]
LIUSHEN_START = {"甲": 0, "乙": 0, "丙": 1, "丁": 1, "戊": 2,
                 "己": 3, "庚": 4, "辛": 4, "壬": 5, "癸": 5}

#: 洛书九宫 → 卦名 / 方位 / 五行
PALACE_GUA = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
PALACE_DIR = {1: "北", 2: "西南", 3: "东", 4: "东南", 5: "中", 6: "西北",
              7: "西", 8: "东北", 9: "南"}
PALACE_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}

#: 八卦三爻（初, 二, 三），1=阳 0=阴 —— 全文唯一卦象编码
TRI = {"乾": (1, 1, 1), "兑": (1, 1, 0), "离": (1, 0, 1), "震": (1, 0, 0),
       "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0)}
GUA_WX = {"乾": "金", "兑": "金", "离": "火", "震": "木",
          "巽": "木", "坎": "水", "艮": "土", "坤": "土"}
#: 先天八卦数（梅花易数唯一取数口径）
XIANTIAN = {"乾": 1, "兑": 2, "离": 3, "震": 4, "巽": 5, "坎": 6, "艮": 7, "坤": 8}
XIANTIAN_INV = {v: k for k, v in XIANTIAN.items()}
#: 后天八卦数 = 洛书宫数（仅用于方位外应，不用于起卦）
HOUTIAN = {"坎": 1, "坤": 2, "震": 3, "巽": 4, "中": 5, "乾": 6, "兑": 7, "艮": 8, "离": 9}
XIANG = {"天": "乾", "地": "坤", "水": "坎", "火": "离", "雷": "震",
         "风": "巽", "山": "艮", "泽": "兑"}
XIANG_INV = {v: k for k, v in XIANG.items()}

#: 六十四卦名，键 (上卦, 下卦)，值 (卦名, 所属宫, 宫内序号 0–7)
#: 宫内序号 0=本宫 1–5=一世…五世 6=游魂 7=归魂；与 docs/01 §2.4 一致
def _build_gua64() -> dict[tuple[str, str], tuple[str, str, int]]:
    gong_seq = {
        "乾": ["乾为天", "天风姤", "天山遁", "天地否", "风地观", "山地剥", "火地晋", "火天大有"],
        "坎": ["坎为水", "水泽节", "水雷屯", "水火既济", "泽火革", "雷火丰", "地火明夷", "地水师"],
        "艮": ["艮为山", "山火贲", "山天大畜", "山泽损", "火泽睽", "天泽履", "风泽中孚", "风山渐"],
        "震": ["震为雷", "雷地豫", "雷水解", "雷风恒", "地风升", "水风井", "泽风大过", "泽雷随"],
        "巽": ["巽为风", "风天小畜", "风火家人", "风雷益", "天雷无妄", "火雷噬嗑", "山雷颐", "山风蛊"],
        "离": ["离为火", "火山旅", "火风鼎", "火水未济", "山水蒙", "风水涣", "天水讼", "天火同人"],
        "坤": ["坤为地", "地雷复", "地泽临", "地天泰", "雷天大壮", "泽天夬", "水天需", "水地比"],
        "兑": ["兑为泽", "泽水困", "泽地萃", "泽山咸", "水山蹇", "地山谦", "雷山小过", "雷泽归妹"],
    }
    # 由卦名反解 (上, 下)：八纯卦 "X为Y"；其余两字为象名
    out: dict[tuple[str, str], tuple[str, str, int]] = {}
    for gong, names in gong_seq.items():
        for i, nm in enumerate(names):
            up, lo = name_to_tri(nm)
            out[(up, lo)] = (nm, gong, i)
    return out


def name_to_tri(gua_name: str) -> tuple[str, str]:
    """卦名 → (上卦, 下卦)。八纯卦写作「X为X」，其余为「上象+下象」。"""
    if "为" in gua_name:
        g = gua_name.split("为")[0]      # 八纯卦：卦名即卦象（乾为天 = 乾上乾下）
        return g, g
    return XIANG[gua_name[0]], XIANG[gua_name[1]]


GUA64 = _build_gua64()

#: 宫内序号 → 世爻（应爻恒为世爻 +3 循环），docs/01 §2.4
SHI_BY_SEQ = [6, 1, 2, 3, 4, 5, 4, 3]

#: 八卦纳甲（内干, 外干, 内三爻支, 外三爻支），docs/01 §2.5
NAJIA = {
    "乾": ("甲", "壬", ("子", "寅", "辰"), ("午", "申", "戌")),
    "坤": ("乙", "癸", ("未", "巳", "卯"), ("丑", "亥", "酉")),
    "震": ("庚", "庚", ("子", "寅", "辰"), ("午", "申", "戌")),
    "巽": ("辛", "辛", ("丑", "亥", "酉"), ("未", "巳", "卯")),
    "坎": ("戊", "戊", ("寅", "辰", "午"), ("申", "戌", "子")),
    "离": ("己", "己", ("卯", "丑", "亥"), ("酉", "未", "巳")),
    "艮": ("丙", "丙", ("辰", "午", "申"), ("戌", "子", "寅")),
    "兑": ("丁", "丁", ("巳", "卯", "丑"), ("亥", "酉", "未")),
}

#: 地支 ↔ 九宫（奇门用），docs/05 §2.9
ZHI2PAL = {0: 1, 1: 8, 2: 8, 3: 3, 4: 4, 5: 4, 6: 9, 7: 2, 8: 2, 9: 7, 10: 6, 11: 6}

# =====================================================================
# 1. 索引工具
# =====================================================================

def fix(i: int, m: int = 12) -> int:
    """Python 的 % 对负数已返回非负余数，此处显式封装避免各术各写一套。"""
    return i % m


def wrap9(i: int) -> int:
    """1..9 循环。"""
    return (i - 1) % 9 + 1


def gz_index(gan: str, zhi: str) -> int:
    """干支 → 六十甲子序号（甲子=0）。docs/00 §4.1"""
    return (6 * GAN.index(gan) - 5 * ZHI.index(zhi)) % 60


def gz_of(n: int) -> tuple[str, str]:
    """六十甲子序号 → (干, 支)。"""
    n = fix(n, 60)
    return GAN[n % 10], ZHI[n % 12]


def gz_str(n: int) -> str:
    g, z = gz_of(n)
    return g + z


def ganzhi_of(gan: str, zhi: str) -> str:
    return gan + zhi


# =====================================================================
# 2. 儒略日 / 太阳黄经 / 节气 / 朔望 / 农历
# =====================================================================

def jdn(y: int, m: int, d: int) -> int:
    """公历 → 儒略日数（该日正午对应整数 JD）。docs/00 §4.4"""
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def ymd_from_jdn(j: int) -> tuple[int, int, int]:
    """儒略日数 → 公历（Fliegel–Van Flandern）。``jdn(*ymd_from_jdn(j)) == j`` 恒成立。"""
    l = j + 68569
    n = (4 * l) // 146097
    l -= (146097 * n + 3) // 4
    i = (4000 * (l + 1)) // 1461001
    l = l - (1461 * i) // 4 + 31
    k = (80 * l) // 2447
    day = l - (2447 * k) // 80
    l = k // 11
    month = k + 2 - 12 * l
    year = 100 * (n - 49) + i + l
    return year, month, day


def delta_t(year: float) -> float:
    """ΔT（TT − UT，秒）。Espenak–Meeus 2005–2050 多项式，超出范围夹取。"""
    t = year - 2000.0
    if 2005 <= year <= 2050:
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    if 1900 <= year < 2005:      # 近似：1900 ≈ −3s，2005 ≈ 65s
        return -2.79 + 0.0355 * (year - 1900) + 0.00044 * (year - 1900) ** 2
    return 69.0


D2R = math.pi / 180.0


def jd_from_ymd_hms(y: int, m: int, d: int, hh: float = 0.0) -> float:
    """公历日期 + 小时（UT）→ JD。"""
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return (math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1))
            + d + b - 1524.5 + hh / 24.0)


def ymd_hms_from_jd(jd: float) -> tuple[int, int, int, int, int, float]:
    """JD → 公历 (年, 月, 日, 时, 分, 秒)。注意 13/14 月的月份回绕。"""
    jd += 0.5
    z = math.floor(jd)
    f = jd - z
    if z < 2299161:
        a = z
    else:
        alpha = math.floor((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - math.floor(alpha / 4)
    b = a + 1524
    c = math.floor((b - 122.1) / 365.25)
    dd = math.floor(365.25 * c)
    e = math.floor((b - dd) / 30.6001)
    day = b - dd - math.floor(30.6001 * e) + f
    m_ = int(e)
    month = (m_ - 1) if m_ < 14 else (m_ - 13)
    year = (c - 4716) if month > 2 else (c - 4715)
    d_int = int(math.floor(day))
    frac = (day - d_int) * 24.0
    hh = int(math.floor(frac))
    frac = (frac - hh) * 60.0
    mi = int(math.floor(frac))
    ss = (frac - mi) * 60.0
    return int(year), month, d_int, hh, mi, ss


def sun_apparent_longitude(jd_tt: float) -> float:
    """太阳视黄经（度，0–360）。Meeus ch.25 低精度，误差 ±0.01°≈±15 分钟。"""
    t = (jd_tt - 2451545.0) / 36525.0
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = 357.52911 + 35999.05029 * t - 0.0001537 * t * t
    mr = m * D2R
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(mr)
         + (0.019993 - 0.000101 * t) * math.sin(2 * mr)
         + 0.000289 * math.sin(3 * mr))
    lam = l0 + c
    omega = 125.04 - 1934.136 * t
    lam_app = lam - 0.00569 - 0.00478 * math.sin(omega * D2R)
    return lam_app % 360.0


#: 二十四节气（按黄经度 / 15 索引，春分 = 0），docs/05 §2.7
TERMS24 = ["春分", "清明", "谷雨", "立夏", "小满", "芒种",
           "夏至", "小暑", "大暑", "立秋", "处暑", "白露",
           "秋分", "寒露", "霜降", "立冬", "小雪", "大雪",
           "冬至", "小寒", "大寒", "立春", "雨水", "惊蛰"]

#: 节气近似公历月日（用于牛顿/二分初值）
_TERM_GUESS = {0: (3, 21), 15: (4, 5), 30: (4, 20), 45: (5, 6), 60: (5, 21),
               75: (6, 6), 90: (6, 21), 105: (7, 7), 120: (7, 23), 135: (8, 8),
               150: (8, 23), 165: (9, 8), 180: (9, 23), 195: (10, 8),
               210: (10, 23), 225: (11, 7), 240: (11, 22), 255: (12, 7),
               270: (12, 22), 285: (1, 6), 300: (1, 20), 315: (2, 4),
               330: (2, 19), 345: (3, 6)}


def solar_term_jd(year: int, deg: float) -> float:
    """求某公历年内、太阳视黄经 = ``deg`` 的瞬时（JD，世界时）。"""
    gm, gd = _TERM_GUESS[int(deg) % 360]
    guess_year = year
    jd0 = jd_from_ymd_hms(guess_year, gm, gd, 12.0)
    lo, hi = jd0 - 4.0, jd0 + 4.0

    def f(j: float) -> float:
        return ((sun_apparent_longitude(j + delta_t(year) / 86400.0) - deg + 180.0)
                % 360.0) - 180.0

    for _ in range(40):                       # 先确保变号
        if f(lo) * f(hi) <= 0:
            break
        lo -= 1.0
        hi += 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def term_name(deg: float) -> str:
    return TERMS24[int(deg // 15) % 24]


def is_jie(deg: float) -> bool:
    """十二「节」的度数 ≡ 15 (mod 30)；中气 ≡ 0 (mod 30)。"""
    return int(deg) % 30 == 15


# ---- 朔望与农历 -----------------------------------------------------

def new_moon_jde(k: int) -> float:
    """第 k 个朔的 JDE（TT）。Meeus ch.49，误差 ≲ 1 分钟（1800–2200）。"""
    t = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * t * t
           - 0.000000150 * t ** 3 + 0.00000000073 * t ** 4)
    e = 1.0 - 0.002516 * t - 0.0000074 * t * t
    m = (2.5534 + 29.10535670 * k - 0.0000014 * t * t - 0.00000011 * t ** 3) * D2R
    mp = (201.5643 + 385.81693528 * k + 0.0107582 * t * t
          + 0.00001238 * t ** 3 - 0.000000058 * t ** 4) * D2R
    f = (160.7108 + 390.67050284 * k - 0.0016118 * t * t
         - 0.00000227 * t ** 3 + 0.000000011 * t ** 4) * D2R
    om = (124.7746 - 1.56375588 * k + 0.0020672 * t * t + 0.00000215 * t ** 3) * D2R
    corr = (-0.40720 * math.sin(mp)
            + 0.17241 * e * math.sin(m)
            + 0.01608 * math.sin(2 * mp)
            + 0.01039 * math.sin(2 * f)
            + 0.00739 * e * math.sin(mp - m)
            - 0.00514 * e * math.sin(mp + m)
            + 0.00208 * e * e * math.sin(2 * m)
            - 0.00111 * math.sin(mp - 2 * f)
            - 0.00057 * math.sin(mp + 2 * f)
            + 0.00056 * e * math.sin(2 * mp + m)
            - 0.00042 * math.sin(3 * mp)
            + 0.00042 * e * math.sin(m + 2 * f)
            + 0.00038 * e * math.sin(m - 2 * f)
            - 0.00024 * e * math.sin(2 * mp - m)
            - 0.00017 * math.sin(om)
            - 0.00007 * math.sin(mp + 2 * m)
            + 0.00004 * math.sin(2 * mp - 2 * f)
            + 0.00004 * math.sin(3 * m)
            + 0.00003 * math.sin(mp + m - 2 * f)
            + 0.00003 * math.sin(2 * mp + 2 * f)
            - 0.00003 * math.sin(mp + m + 2 * f)
            + 0.00003 * math.sin(mp - m + 2 * f)
            - 0.00002 * math.sin(mp - m - 2 * f)
            - 0.00002 * math.sin(3 * mp + m)
            + 0.00002 * math.sin(4 * mp))
    return jde + corr


TZ_BJ = 8.0          # 北京时间 = UT + 8（历史夏令时见 docs/00 §12）


def jd_local_from_utc(jd_ut: float, tz: float = TZ_BJ) -> float:
    return jd_ut + tz / 24.0


def new_moon_jd_local(k: int, tz: float = TZ_BJ) -> float:
    """第 k 个朔的北京时间 JD（含 ΔT 改正）。"""
    jde = new_moon_jde(k)
    year = 2000.0 + k / 12.3685
    return jde - delta_t(year) / 86400.0 + tz / 24.0


def _k_near(jd_local: float) -> int:
    return int(round((jd_local - 2451550.1 - TZ_BJ / 24.0) / 29.530588861))


@dataclass(frozen=True)
class LunarDate:
    """农历日期。``month`` 为 1–12；``is_leap`` 表示闰月（闰 X 月 month 仍为 X）。"""
    year: int
    month: int
    day: int
    is_leap: bool = False
    month_days: int = 30

    @property
    def text(self) -> str:
        return f"{self.year}年{'闰' if self.is_leap else ''}{self.month}月{self.day}日"


def _month_start_jdn(k: int) -> int:
    """第 k 个朔所在的北京日期（JDN）。"""
    jd = new_moon_jd_local(k)
    return int(math.floor(jd + 0.5))


def _contains_zhongqi(start_jdn: int, end_jdn: int) -> bool:
    """[start, end) 内是否有中气（黄经 30 的整数倍）。"""
    y0 = ymd_from_jdn(start_jdn)[0]
    for yy in (y0 - 1, y0, y0 + 1):
        for deg in range(0, 360, 30):
            jt = solar_term_jd(yy, deg) + TZ_BJ / 24.0
            j = int(math.floor(jt + 0.5))
            if start_jdn <= j < end_jdn:
                return True
    return False


def lunar_from_jdn(target_jdn: int) -> LunarDate:
    """公历日（北京日期 JDN）→ 农历。定朔 + 无中气置闰。"""
    # 1) 找到包含 target 的朔望月区间 [k, k+1)
    k = _k_near(float(target_jdn))
    while _month_start_jdn(k) > target_jdn:
        k -= 1
    while _month_start_jdn(k + 1) <= target_jdn:
        k += 1
    y = ymd_from_jdn(target_jdn)[0]

    # 2) 以「冬至所在月 = 十一月」为锚，向两侧展开所在岁
    #    岁 = 冬至(上一年) → 冬至(本年)。target 在冬至之后时属于下一岁，
    #    否则会落到「k >= k_end」的区间外（12 月下旬的 KeyError 就是这么来的）。
    def _dz_jdn(year: int) -> int:
        return int(math.floor(solar_term_jd(year, 270) + TZ_BJ / 24.0 + 0.5))

    base = y - 1 if target_jdn < _dz_jdn(y) else y
    dz_prev = _dz_jdn(base)
    k_anchor = _k_near(float(dz_prev))
    while _month_start_jdn(k_anchor) > dz_prev:
        k_anchor -= 1
    while _month_start_jdn(k_anchor + 1) <= dz_prev:
        k_anchor += 1
    y = base

    dz_next = _dz_jdn(y + 1)
    k_end = _k_near(float(dz_next))
    while _month_start_jdn(k_end) > dz_next:
        k_end -= 1
    while _month_start_jdn(k_end + 1) <= dz_next:
        k_end += 1

    # 3) 岁内月份数：锚月到下个锚月之间为 12 或 13 个月；13 时唯一无中气者为闰月
    #    注意 idxs 两端都是「十一月」，故实际月数为 len(idxs)-1
    idxs = list(range(k_anchor, k_end + 1))
    months = idxs[:-1]
    leap_i = None
    if len(months) == 13:
        for i in months:
            if not _contains_zhongqi(_month_start_jdn(i), _month_start_jdn(i + 1)):
                leap_i = i
                break
        if leap_i is None:                # 极端兜底：取第一个无中气月
            for i in months:
                if not _contains_zhongqi(_month_start_jdn(i), _month_start_jdn(i + 1)):
                    leap_i = i
                    break

    # 4) 编号：锚月 = 11，逐月 +1（mod 12）；闰月沿用上一个月的编号
    month_no = 11
    numbers: dict[int, int] = {k_anchor: 11}
    is_leap: dict[int, bool] = {k_anchor: False}
    prev_no = 11
    for i in idxs[1:]:
        if leap_i is not None and i == leap_i:
            numbers[i] = prev_no
            is_leap[i] = True
        else:
            prev_no = prev_no % 12 + 1
            numbers[i] = prev_no
            is_leap[i] = False

    # 5) 农历年：本岁内若有「正月」且 target 已过该正月 → 农历年 = base+1，
    #    否则仍是 base（例：12 月下旬属 腊月，其正月在 next 年 2 月，尚未到）。
    lunar_year = None
    zheng_k = None
    for i in idxs:
        if numbers[i] == 1 and not is_leap[i]:
            zheng_k = i
            break
    if zheng_k is not None and k >= zheng_k:
        lunar_year = ymd_from_jdn(_month_start_jdn(zheng_k))[0]
    else:
        lunar_year = base

    start = _month_start_jdn(k)
    nxt = _month_start_jdn(k + 1)
    return LunarDate(year=lunar_year, month=numbers[k], day=target_jdn - start + 1,
                     is_leap=is_leap[k], month_days=nxt - start)


# =====================================================================
# 3. 四柱 / 旬空 / 纳音 / 十神 / 长生
# =====================================================================

def day_gz_index(jdn_: int) -> int:
    """日柱：``(JDN + 49) % 60``，甲子=0。锚点 2000-01-01 戊午、1949-10-01 甲子。"""
    return (jdn_ + 49) % 60


def year_gz_index(year: int) -> int:
    """年柱（立春换年后的年）→ 六十甲子序号。"""
    return (year - 4) % 60


def wuhu_dun(year_gan: str) -> str:
    """五虎遁：年干 → 寅月天干。甲己丙作首。"""
    return GAN[(2 + 2 * (GAN.index(year_gan) % 5)) % 10]


def wushu_dun(day_gan: str) -> str:
    """五鼠遁：日干 → 子时天干。甲己还加甲。"""
    return GAN[(2 * (GAN.index(day_gan) % 5)) % 10]


def hour_gan(day_gan: str, hour_zhi: str) -> str:
    return GAN[(GAN.index(wushu_dun(day_gan)) + ZHI.index(hour_zhi)) % 10]


def month_gan(year_gan: str, month_zhi: str) -> str:
    """节气月天干：五虎遁定寅干 + 月序偏移。"""
    offset = (ZHI.index(month_zhi) - 2) % 12
    return GAN[(GAN.index(wuhu_dun(year_gan)) + offset) % 10]


def xun_head(gz: int) -> int:
    """六十甲子序号 → 旬首（甲 X）的支索引。"""
    return (gz % 12 - gz % 10) % 12


def xun_kong(gz: int) -> tuple[str, str]:
    """旬空（空亡）两支。docs/00 §9"""
    h = xun_head(gz)
    return ZHI[(h + 10) % 12], ZHI[(h + 11) % 12]


def xun_name(gz: int) -> str:
    return "甲" + ZHI[xun_head(gz)]


def shengxiao_of(year: int) -> str:
    """公历年 → 生肖（以立春换年的年为准，调用方传 ``bazi_year``）。"""
    return SHENGXIAO[(year - 4) % 12]


def nayin(gz: int) -> str:
    return NAYIN30[(gz % 60) // 2]


def nayin_wx(gz: int) -> str:
    return nayin(gz)[-1]


def shishen(day_gan: str, other_gan: str) -> str:
    """十神：以日干为我，与另一天干比较（含阴阳同异）。"""
    me, him = WX_GAN[day_gan], WX_GAN[other_gan]
    same_pol = (GAN.index(day_gan) % 2) == (GAN.index(other_gan) % 2)
    if me == him:
        return "比肩" if same_pol else "劫财"
    if SHENG[me] == him:
        return "食神" if same_pol else "伤官"
    if KE[me] == him:
        return "偏财" if same_pol else "正财"
    if KE[him] == me:
        return "七杀" if same_pol else "正官"
    return "偏印" if same_pol else "正印"


def changsheng(gan: str, zhi: str) -> str:
    """十二长生：阳干顺行、阴干逆行，起点为十干长生位。docs/00 §10"""
    start = ZHI.index(CHANGSHENG[gan])
    i = ZHI.index(zhi)
    d = 1 if GAN.index(gan) % 2 == 0 else -1
    return SHENG12[((i - start) * d) % 12]


def kong_of(zhi: str, kong: Sequence[str]) -> bool:
    return zhi in kong


# =====================================================================
# 4. 卦象工具（八卦 / 六十四卦 / 纳甲 / 世应 / 六亲 / 互错综）
# =====================================================================

def tri_of(gua: str) -> tuple[int, int, int]:
    return TRI[gua]


def gua_name(upper: str, lower: str) -> str:
    return GUA64[(upper, lower)][0]


def gua_of(bits6: Sequence[int]) -> tuple[str, str, str]:
    """六爻位（初→上，1=阳 0=阴）→ (上卦, 下卦, 卦名)。"""
    assert len(bits6) == 6
    lower = next(k for k, v in TRI.items() if v == tuple(bits6[:3]))
    upper = next(k for k, v in TRI.items() if v == tuple(bits6[3:]))
    return upper, lower, gua_name(upper, lower)


def bits_of(upper: str, lower: str) -> list[int]:
    return list(TRI[lower]) + list(TRI[upper])


def gong_info(upper: str, lower: str) -> tuple[str, int]:
    """→ (所属宫, 宫内序号 0–7)。"""
    nm, gong, seq = GUA64[(upper, lower)]
    return gong, seq


def shi_ying(seq: int) -> tuple[int, int]:
    """宫内序号 → (世爻, 应爻)，1–6。"""
    s = SHI_BY_SEQ[seq]
    return s, (s - 1 + 3) % 6 + 1


def najia_lines(upper: str, lower: str) -> list[tuple[str, str]]:
    """六爻纳甲 → [(天干, 地支)] ×6（初→上）。docs/01 §2.5"""
    in_gan, out_gan, in_zhi, out_zhi = NAJIA[lower]
    lo = [(in_gan, z) for z in in_zhi]
    _, out_gan2, _, out_zhi2 = NAJIA[upper]
    hi = [(out_gan2, z) for z in out_zhi2]
    return lo + hi


def liuqin(gong_wx: str, yao_wx: str) -> str:
    """六亲：宫五行 vs 爻五行。同→兄弟；生我→父母；我生→子孙；克我→官鬼；我克→妻财。"""
    if gong_wx == yao_wx:
        return "兄弟"
    if BEI_SHENG[gong_wx] == yao_wx:
        return "父母"
    if SHENG[gong_wx] == yao_wx:
        return "子孙"
    if BEI_KE[gong_wx] == yao_wx:
        return "官鬼"
    return "妻财"


def hu_gua(bits6: Sequence[int]) -> tuple[str, str, str]:
    """互卦：取 2–5 爻（下互 2–4，上互 3–5）。"""
    b = list(bits6)
    lower = next(k for k, v in TRI.items() if v == tuple(b[1:4]))
    upper = next(k for k, v in TRI.items() if v == tuple(b[2:5]))
    return upper, lower, gua_name(upper, lower)


def cuo_gua(bits6: Sequence[int]) -> tuple[str, str, str]:
    return gua_of([1 - b for b in bits6])


def zong_gua(bits6: Sequence[int]) -> tuple[str, str, str]:
    return gua_of(list(reversed(bits6)))


def bian_gua(bits6: Sequence[int], moving: Iterable[int]) -> tuple[str, str, str]:
    b = list(bits6)
    for pos in moving:
        b[pos - 1] ^= 1
    return gua_of(b)


def wuxing_relation(a: str, b: str) -> str:
    """a 相对于 b 的五行关系（用于体用、门星生克）。返回 生/克/比和 方向短语。"""
    if a == b:
        return "比和"
    if SHENG[a] == b:
        return "生"
    if SHENG[b] == a:
        return "受生"
    if KE[a] == b:
        return "克"
    return "受克"


# =====================================================================
# 5. 时刻解析（唯一时间入口）
# =====================================================================

HOUR_ZHI_NAMES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]


@dataclass(frozen=True)
class Instant:
    """输入的民用时刻。``tz`` 为时区小时数（中国 = 8），``lon`` 为东经度数。"""
    y: int
    m: int
    d: int
    hh: int = 0
    mi: int = 0
    tz: float = TZ_BJ
    lon: float = 120.0
    true_solar: bool = False       # 是否做真太阳时校正
    apply_eot: bool = True
    day_divide: str = "zi23"       # "zi23": 23:00 换日（晚子归次日）；"zi00": 00:00 换日（分早晚子时）
    year_divide: str = "lichun"    # "lichun": 立春换年；"lunar": 正月初一换年
    # 性别只影响"大运顺逆/小限方向"这类推运规则，不影响四柱本身。
    # 放这里而不是让每个排盘函数各自猜，是因为 dayun() 必须从同一个入口拿到它。
    gender: str = "male"           # "male" | "female"

    def __post_init__(self) -> None:
        # 口径名归一：历史文档里出现过 "midnight" 这种写法，统一折叠到 "zi00"，
        # 避免"看似生效其实走了默认分支"这类静默错误。
        # Instant 是 frozen dataclass，必须用 object.__setattr__ 写入。
        if self.day_divide == "midnight":
            object.__setattr__(self, "day_divide", "zi00")
        if self.day_divide not in ("zi23", "zi00"):
            raise ValueError(f"day_divide 只能是 'zi23' 或 'zi00'，收到：{self.day_divide!r}")
        if self.year_divide == "zheng":
            object.__setattr__(self, "year_divide", "lunar")
        if self.year_divide not in ("lichun", "lunar"):
            raise ValueError(f"year_divide 只能是 'lichun' 或 'lunar'，收到：{self.year_divide!r}")
        # 性别别名归一（界面上写成"男/女"或 "M/F" 都收）
        g = str(self.gender).strip().lower()
        g = {"m": "male", "男": "male", "male": "male",
             "f": "female", "女": "female", "female": "female"}.get(g, g)
        if g not in ("male", "female"):
            raise ValueError(f"gender 只能是 'male' 或 'female'，收到：{self.gender!r}")
        if g != self.gender:
            object.__setattr__(self, "gender", g)

    # ---- 派生：时间 ------------------------------------------------
    @property
    def hour_float(self) -> float:
        return self.hh + self.mi / 60.0

    @property
    def eot_minutes(self) -> float:
        """均时差（分）。docs/00 §8"""
        doy = jdn(self.y, self.m, self.d) - jdn(self.y, 1, 1) + 1
        b = 2 * math.pi * (doy - 81) / 364.0
        return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)

    @property
    def lon_minutes(self) -> float:
        return 4.0 * (self.lon - self.tz * 15.0)

    @property
    def solar_hour_float(self) -> float:
        """真太阳时的小时数（可能越过 0/24 边界）。"""
        corr = self.lon_minutes + (self.eot_minutes if self.apply_eot else 0.0)
        return self.hour_float + corr / 60.0

    @property
    def effective(self) -> tuple[int, int, int, float]:
        """(年, 月, 日, 小数小时) —— 真太阳时校正后的"民用时间"，日界规则在此之上叠加。"""
        if not self.true_solar:
            return self.y, self.m, self.d, self.hour_float
        sh = self.solar_hour_float
        j = jdn(self.y, self.m, self.d)
        while sh < 0:
            j -= 1
            sh += 24.0
        while sh >= 24.0:
            j += 1
            sh -= 24.0
        yy, mm, dd = ymd_from_jdn(j)
        return yy, mm, dd, sh

    @property
    def jd_local(self) -> float:
        """校正后时刻的本地 JD（含小数日）。"""
        yy, mm, dd, sh = self.effective
        return jdn(yy, mm, dd) + (sh - 12.0) / 24.0

    @property
    def jd_utc(self) -> float:
        return self.jd_local - self.tz / 24.0

    @property
    def jd_tt(self) -> float:
        return self.jd_utc + delta_t(self.y + (self.m - 0.5) / 12) / 86400.0

    # ---- 派生：四柱 ------------------------------------------------
    @property
    def day_jdn(self) -> int:
        """日柱所用的 JDN（已按 day_divide 规则处理晚子时）。"""
        yy, mm, dd, sh = self.effective
        j = jdn(yy, mm, dd)
        if self.day_divide == "zi23" and sh >= 23.0:
            j += 1
        return j

    @property
    def day_gz(self) -> int:
        return day_gz_index(self.day_jdn)

    @property
    def hour_zhi(self) -> str:
        yy, mm, dd, sh = self.effective
        return ZHI[int((sh + 1) // 2) % 12]

    @property
    def hour_gz(self) -> int:
        hg = hour_gan(gz_of(self.day_gz)[0], self.hour_zhi)
        return gz_index(hg, self.hour_zhi)

    @property
    def time_index(self) -> int:
        """紫微的 T 索引 0–12（早子 0，晚子 12）。"""
        yy, mm, dd, sh = self.effective
        h = int(sh) if sh < 24 else 0
        if h == 23:
            return 12
        if h == 0:
            return 0
        return (h + 1) // 2

    @property
    def solar_longitude(self) -> float:
        return sun_apparent_longitude(self.jd_tt)

    @property
    def current_term_deg(self) -> int:
        """当前所处节气的起始黄经（15 的整数倍）。"""
        return int(self.solar_longitude // 15) * 15

    @property
    def current_term(self) -> str:
        return term_name(self.current_term_deg)

    @property
    def lichun_jd_local(self) -> float:
        return solar_term_jd(self.y, 315) + self.tz / 24.0

    @property
    def bazi_year(self) -> int:
        """立春换年后的年（用于年柱）。"""
        return self.y if self.jd_local >= self.lichun_jd_local else self.y - 1

    @property
    def year_gz(self) -> int:
        if self.year_divide == "lunar":
            lun = self.lunar
            return year_gz_index(lun.year)
        return year_gz_index(self.bazi_year)

    @property
    def month_zhi(self) -> str:
        """节气月支：立春→寅，每 30° 一换。"""
        offset = int(((self.solar_longitude - 315.0) % 360.0) // 30)
        return ZHI[(2 + offset) % 12]

    @property
    def month_gz(self) -> int:
        return gz_index(month_gan(gz_of(self.year_gz)[0], self.month_zhi), self.month_zhi)

    @property
    def lunar(self) -> LunarDate:
        return lunar_from_jdn(self.day_jdn if self.day_divide == "zi23"
                              else jdn(*self.effective[:3]))

    # ---- 派生：节令细节 -------------------------------------------
    @property
    def term_start_jd_local(self) -> float:
        """当前节气（15°）的精确起始时刻（本地 JD）。"""
        deg = self.current_term_deg
        y = self.y
        jt = solar_term_jd(y, deg) + self.tz / 24.0
        if jt > self.jd_local + 200:      # 跨年节气（小寒/大寒）落在本年 1 月
            jt = solar_term_jd(y - 1, deg) + self.tz / 24.0
        elif jt < self.jd_local - 200:
            jt = solar_term_jd(y + 1, deg) + self.tz / 24.0
        return jt

    @property
    def next_term_deg(self) -> int:
        return (self.current_term_deg + 15) % 360

    def pillars(self) -> dict[str, str]:
        return {
            "年柱": gz_str(self.year_gz),
            "月柱": gz_str(self.month_gz),
            "日柱": gz_str(self.day_gz),
            "时柱": gz_str(self.hour_gz),
        }

    # ---- 派生：旬空（两种口径并列，避免下游混用）-------------------
    def day_xun_kong(self) -> tuple[str, str]:
        """日旬空：六爻/八字用（以日柱定旬）。"""
        return xun_kong(self.day_gz)

    def hour_xun_kong(self) -> tuple[str, str]:
        """时旬空：奇门用（以时柱定旬）。"""
        return xun_kong(self.hour_gz)


def resolve(inst: Instant) -> Instant:
    """兼容性别名：``Instant`` 自身即"解析后的时刻"，此处只做校验。"""
    if not (1 <= inst.m <= 12):
        raise ValueError(f"月份非法：{inst.m}")
    if not (0 <= inst.hh <= 23):
        raise ValueError(f"小时非法：{inst.hh}")
    return inst
