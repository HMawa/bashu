# -*- coding: utf-8 -*-
"""太阳视黄经 + 节气时刻计算（Meeus 简化式），用于校验 00 文档 §6.4。

用法: python check_solar_terms.py [年份...]
输出: 该年 24 节气的北京时间（UTC+8）时刻。
"""
import math

D2R = math.pi / 180.0


def jd_from_ymd_hms(y, m, d, hh=0, mm=0, ss=0.0):
    """公历 -> 儒略日（浮点），支持小数日。"""
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return (math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1))
            + d + b - 1524.5 + (hh + mm / 60.0 + ss / 3600.0) / 24.0)


def ymd_hms_from_jd(jd):
    """儒略日（浮点）-> 公历 (y,m,d,h,mi,s)。"""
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
    d_ = math.floor(365.25 * c)
    e = b - d_
    m_ = math.floor(e / 30.6001)
    day = b - d_ - math.floor(30.6001 * m_) + f
    month = (m_ - 1) if m_ < 14 else (m_ - 13)
    year = (c - 4716) if month > 2 else (c - 4715)
    d_int = math.floor(day)
    frac = (day - d_int) * 24.0
    hh = math.floor(frac)
    mi_f = (frac - hh) * 60.0
    mi = math.floor(mi_f)
    ss = (mi_f - mi) * 60.0
    return year, month, d_int, hh, mi, ss


def sun_apparent_longitude(jd):
    """太阳视黄经（度, 0..360）。低精度 Meeus 式, 误差 <0.01 度。"""
    T = (jd - 2451545.0) / 36525.0
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T
    Mr = M * D2R
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(Mr)
         + (0.019993 - 0.000101 * T) * math.sin(2 * Mr)
         + 0.000289 * math.sin(3 * Mr))
    lam = L0 + C
    omega = 125.04 - 1934.136 * T
    lam_app = lam - 0.00569 - 0.00478 * math.sin(omega * D2R)
    return lam_app % 360.0


TERMS = [
    ("立春", 315), ("雨水", 330), ("惊蛰", 345), ("春分", 0),
    ("清明", 15), ("谷雨", 30), ("立夏", 45), ("小满", 60),
    ("芒种", 75), ("夏至", 90), ("小暑", 105), ("大暑", 120),
    ("立秋", 135), ("处暑", 150), ("白露", 165), ("秋分", 180),
    ("寒露", 195), ("霜降", 210), ("立冬", 225), ("小雪", 240),
    ("大雪", 255), ("冬至", 270), ("小寒", 285), ("大寒", 300),
]


def resolve_term(year, target_deg, guess_month, guess_day):
    """解 λ_app(jd) = target_deg（度）。返回儒略日。"""
    def f(jd):
        diff = (sun_apparent_longitude(jd) - target_deg + 180.0) % 360.0 - 180.0
        return diff
    lo = jd_from_ymd_hms(year, guess_month, guess_day) - 4.0
    hi = lo + 8.0
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        # 扩展区间
        for _ in range(40):
            lo -= 1.0
            hi += 1.0
            flo, fhi = f(lo), f(hi)
            if flo * fhi <= 0:
                break
    for _ in range(80):
        mid = (lo + hi) / 2.0
        fm = f(mid)
        if flo * fm <= 0:
            hi = mid
            fhi = fm
        else:
            lo = mid
            flo = fm
    return (lo + hi) / 2.0


# 节气在该公历年的近似月/日（用于给二分法一个初值）
GUESS = {
    "立春": (2, 4), "雨水": (2, 19), "惊蛰": (3, 6), "春分": (3, 21),
    "清明": (4, 5), "谷雨": (4, 20), "立夏": (5, 6), "小满": (5, 21),
    "芒种": (6, 6), "夏至": (6, 21), "小暑": (7, 7), "大暑": (7, 23),
    "立秋": (8, 8), "处暑": (8, 23), "白露": (9, 8), "秋分": (9, 23),
    "寒露": (10, 8), "霜降": (10, 23), "立冬": (11, 7), "小雪": (11, 22),
    "大雪": (12, 7), "冬至": (12, 22), "小寒": (1, 6), "大寒": (1, 20),
}

DELTA_T = 69.0  # 秒，2000 年后近似；对小寒等"年初"节气无影响


def terms_of_year(year):
    out = []
    for name, deg in TERMS:
        gm, gd = GUESS[name]
        yy = year if name not in ("小寒", "大寒") else year
        jd = resolve_term(yy, deg, gm, gd)
        # jd 为 ET（近似）；转北京时间: UT = ET - dT, BJ = UT + 8h
        jd_bj = jd - DELTA_T / 86400.0 + 8.0 / 24.0
        y, m, d, hh, mi, ss = ymd_hms_from_jd(jd_bj)
        out.append((name, deg, (y, m, d, hh, mi, ss)))
    return out


def fmt(t):
    y, m, d, hh, mi, ss = t
    return f"{y}-{m:02d}-{d:02d} {hh:02d}:{mi:02d}:{int(round(ss)):02d}"


if __name__ == "__main__":
    import sys
    years = [int(a) for a in sys.argv[1:]] or [2025]
    for y in years:
        print(f"=== {y} 年二十四节气（北京时间 UTC+8，节=八字月柱边界）===")
        for name, deg, t in terms_of_year(y):
            mark = " *节*" if deg in (315, 345, 15, 45, 75, 105, 135, 165, 195, 225, 255, 285) else ""
            print(f"{name}（{deg:>3}°） {fmt(t)}{mark}")
        print()
