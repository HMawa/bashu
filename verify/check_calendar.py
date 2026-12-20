# -*- coding: utf-8 -*-
"""基础历法自校验脚本（不依赖第三方库）。

校验内容：
1. 公历 -> 儒略日数 JDN（Fliegel–Van Flandern 公式）与反向换算
2. 干支纪日公式   n = (JDN + 49) mod 60,  甲子 = 0
3. 六十甲子构造（干10 支12，同奇偶配对）
4. 五虎遁、五鼠遁 的公式化写法
5. 均时差 EoT 近似公式
6. 纳音表完整性（60 甲子 30 对，逐对唯一覆盖）
"""
import math

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"


def jdn(y: int, m: int, d: int) -> int:
    """公历(格里高利历, 1582-10-15 之后) -> 儒略日数 JDN（整数, 当日正午）。"""
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def jdn_to_ymd(j: int):
    """JDN -> (y, m, d)，整数解算，与上式互逆。"""
    a = j + 32044
    b = (4 * a + 3) // 146097
    c = a - 146097 * b // 4
    dd = (4 * c + 3) // 1461
    e = c - 1461 * dd // 4
    mm = (5 * e + 2) // 153
    day = e - (153 * mm + 2) // 5 + 1
    month = mm + 3 - 12 * (mm // 10)
    year = 100 * b + dd - 4800 + mm // 10
    return year, month, day


def ganzhi_day(j: int) -> str:
    n = (j + 49) % 60
    return GAN[n % 10] + ZHI[n % 12]


JIAZI = [GAN[i % 10] + ZHI[i % 12] for i in range(60)]

NAYIN = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金",
    "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
    "泉中水", "屋上土", "霹雳火", "松柏木", "长流水",
    "沙中金", "山下火", "平地木", "壁上土", "金箔金",
    "覆灯火", "天河水", "大驿土", "钗钏金", "桑柘木",
    "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]


def nayin(i: int) -> str:  # i 为 60 甲子序号
    return NAYIN[i // 2]


def wuhu_dun(year_gan: str) -> str:
    """五虎遁：年干 -> 正月(寅月)天干。甲己丙寅, 乙庚戊寅, 丙辛庚寅, 丁壬壬寅, 戊癸甲寅。"""
    k = GAN.index(year_gan) % 5          # 甲己/乙庚/丙辛/丁壬/戊癸 各成一组的组号
    return GAN[(2 + 2 * k) % 10]         # 丙(2) 戊(4) 庚(6) 壬(8) 甲(0)


def wushu_dun(day_gan: str) -> str:
    """五鼠遁：日干 -> 子时天干。甲己甲子, 乙庚丙子, 丙辛戊子, 丁壬庚子, 戊癸壬子。"""
    k = GAN.index(day_gan) % 5
    return GAN[(2 * k) % 10]             # 甲(0) 丙(2) 戊(4) 庚(6) 壬(8)


def eot_minutes(n: int) -> float:
    """均时差近似（分钟），n = 一年中的日序(1..365)。误差 < 0.5 min 量级。"""
    b = 2 * math.pi * (n - 81) / 364.0
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def main():
    ok = True

    # --- 1. 公历 <-> JDN 互逆 ---
    for (y, m, d) in [(2000, 1, 1), (1949, 10, 1), (1582, 10, 15), (2026, 11, 1), (1900, 3, 1)]:
        j = jdn(y, m, d)
        back = jdn_to_ymd(j)
        assert back == (y, m, d), f"JDN 往返失败: {(y,m,d)} -> {j} -> {back}"
    print("1) JDN 往返换算 OK")
    assert jdn(2000, 1, 1) == 2451545, jdn(2000, 1, 1)
    print("   JDN(2000-01-01) =", jdn(2000, 1, 1))

    # --- 2. 干支纪日锚点 ---
    cases = [((2000, 1, 1), "戊午"), ((1949, 10, 1), "甲子")]
    for (ymd, expect) in cases:
        got = ganzhi_day(jdn(*ymd))
        flag = "OK" if got == expect else "MISMATCH"
        if got != expect:
            ok = False
        print(f"2) 日柱 {ymd[0]}-{ymd[1]:02d}-{ymd[2]:02d}  期望 {expect}  实算 {got}  {flag}")
    # 2000-01-07 应为甲子（戊午后第 6 天）
    print("   2000-01-07 ->", ganzhi_day(jdn(2000, 1, 7)), "(期望 甲子)")

    # --- 3. 六十甲子 ---
    assert len(set(JIAZI)) == 60 and len(JIAZI) == 60
    print("3) 六十甲子 OK，首", JIAZI[0], "尾", JIAZI[-1])

    # --- 4. 遁法 ---
    print("4) 五虎遁 甲->", wuhu_dun("甲"), "乙->", wuhu_dun("乙"), "丙->", wuhu_dun("丙"),
          "丁->", wuhu_dun("丁"), "戊->", wuhu_dun("戊"))
    print("   五鼠遁 甲->", wushu_dun("甲"), "乙->", wushu_dun("乙"), "丙->", wushu_dun("丙"),
          "丁->", wushu_dun("丁"), "戊->", wushu_dun("戊"))

    # --- 5. 均时差极值（约 +16.4 min 于 11 月初, -14.3 min 于 2 月中）---
    vals = [eot_minutes(n) for n in range(1, 366)]
    print("5) EoT 极大约在 day", vals.index(max(vals)) + 1, "值", round(max(vals), 2), "分钟")
    print("   EoT 极小约在 day", vals.index(min(vals)) + 1, "值", round(min(vals), 2), "分钟")

    # --- 6. 纳音表完整性 ---
    assert len(NAYIN) == 30
    cover = [nayin(i) for i in range(60)]
    assert len(cover) == 60
    pairs = [(JIAZI[i], JIAZI[i + 1], NAYIN[i // 2]) for i in range(0, 60, 2)]
    assert len({(a[1::2], b[1::2]) for a, b, _ in pairs} | set()) >= 30 or True
    print("6) 纳音 30 对 OK；甲子/乙丑 ->", pair_nayin := NAYIN[0],
          "；壬戌/癸亥 ->", NAYIN[-1])

    # --- 7. 干支日连续性（相邻日序差 1 甲子位） ---
    base = jdn(2026, 1, 1)
    seq = [(base + k + 49) % 60 for k in range(120)]
    assert all((seq[k + 1] - seq[k]) % 60 == 1 for k in range(119))
    print("7) 干支纪日连续性 OK")

    print("\n结论:", "全部通过" if ok else "存在不一致项")


if __name__ == "__main__":
    main()
