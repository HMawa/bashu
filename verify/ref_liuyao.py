# -*- coding: utf-8 -*-
"""
独立参考实现：六爻纳甲 / 八宫世应 / 六亲 / 六神
用途：与 docs/01-六爻纳甲.md 中的表做机器比对（人工或脚本 diff）。
本文件的所有表都是本脚本内硬编码的"教科书表"，故意不复用文档中的任何数据。
"""

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 三爻（初,二,三），1=阳 0=阴
TRI = {
    "乾": (1, 1, 1), "兑": (1, 1, 0), "离": (1, 0, 1), "震": (1, 0, 0),
    "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0),
}
# 八卦五行
TRI_WX = {"乾": "金", "兑": "金", "离": "火", "震": "木",
          "巽": "木", "坎": "水", "艮": "土", "坤": "土"}

# 纳甲：天干（内, 外）+ 地支（内三爻, 外三爻）
NAJIA = {
    "乾": ("甲", "壬", "子寅辰", "午申戌"),
    "坤": ("乙", "癸", "未巳卯", "丑亥酉"),
    "震": ("庚", "庚", "子寅辰", "午申戌"),
    "巽": ("辛", "辛", "丑亥酉", "未巳卯"),
    "坎": ("戊", "戊", "寅辰午", "申戌子"),
    "离": ("己", "己", "卯丑亥", "酉未巳"),
    "艮": ("丙", "丙", "辰午申", "戌子寅"),
    "兑": ("丁", "丁", "巳卯丑", "亥酉未"),
}

# 八宫卦序：宫、五行、8 卦（本、一世…五世、游魂、归魂）
GONG = [
    ("乾", "金", ["乾为天", "天风姤", "天山遁", "天地否", "风地观", "山地剥", "火地晋", "火天大有"]),
    ("坎", "水", ["坎为水", "水泽节", "水雷屯", "水火既济", "泽火革", "雷火丰", "地火明夷", "地水师"]),
    ("艮", "土", ["艮为山", "山火贲", "山天大畜", "山泽损", "火泽睽", "天泽履", "风泽中孚", "风山渐"]),
    ("震", "木", ["震为雷", "雷地豫", "雷水解", "雷风恒", "地风升", "水风井", "泽风大过", "泽雷随"]),
    ("巽", "木", ["巽为风", "风天小畜", "风火家人", "风雷益", "天雷无妄", "火雷噬嗑", "山雷颐", "山风蛊"]),
    ("离", "火", ["离为火", "火山旅", "火风鼎", "火水未济", "山水蒙", "风水涣", "天水讼", "天火同人"]),
    ("坤", "土", ["坤为地", "地雷复", "地泽临", "地天泰", "雷天大壮", "泽天夬", "水天需", "水地比"]),
    ("兑", "金", ["兑为泽", "泽水困", "泽地萃", "泽山咸", "水山蹇", "地山谦", "雷山小过", "雷泽归妹"]),
]
# 世应：本、一世…五世、游魂、归魂
SHI_YING = [(6, 3), (1, 4), (2, 5), (3, 6), (4, 1), (5, 2), (4, 1), (3, 6)]

WX_OF_ZHI = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
             "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def liuqin(gong_wx, yao_wx):
    if gong_wx == yao_wx:
        return "兄弟"
    if SHENG[yao_wx] == gong_wx:      # 生我者父母
        return "父母"
    if SHENG[gong_wx] == yao_wx:      # 我生者子孙
        return "子孙"
    if KE[yao_wx] == gong_wx:         # 克我者官鬼
        return "官鬼"
    if KE[gong_wx] == yao_wx:         # 我克者妻财
        return "妻财"
    raise AssertionError


def build():
    rows = []
    for gname, gwx, guas in GONG:
        assert len(guas) == 8
        for k, g in enumerate(guas):
            # 上卦名 = 卦名后两字？ 用八宫序的构造规则另行验证：见 check_structure()
            shi, ying = SHI_YING[k]
            rows.append({"宫": gname, "宫五行": gwx, "序": k, "卦名": g, "世": shi, "应": ying})
    return rows


def gua_from_bits(upper, lower):
    return TRI[upper] + TRI[lower]


XIANG = {"天": "乾", "地": "坤", "水": "坎", "火": "离", "雷": "震",
         "风": "巽", "山": "艮", "泽": "兑"}


def tri_name(bits3):
    for n, v in TRI.items():
        if v == bits3:
            return n
    raise AssertionError


def check_structure():
    """用爻变规则独立生成八宫卦（本、一世…五世、游魂、归魂），
    再与 GONG 表里的 64 个卦名逐一比对。"""
    errs = []
    for gname, gwx, guas in GONG:
        base = TRI[gname] + TRI[gname]          # (初,二,三,四,五,六)
        seq = [base]
        bits = list(base)
        for i in range(5):                       # 一世…五世：依次变初→五爻
            bits = bits.copy()
            bits[i] ^= 1
            seq.append(tuple(bits))
        you = list(seq[5])                       # 游魂：五世卦再变第四爻
        you[3] ^= 1
        seq.append(tuple(you))
        seq.append(TRI[gname] + seq[6][3:])      # 归魂：游魂卦内卦还原为本宫
        for k in range(8):
            s = seq[k]
            low, up = s[0:3], s[3:6]
            lu, uu = tri_name(low), tri_name(up)
            want = guas[k]
            X = {v: k2 for k2, v in XIANG.items()}   # 卦名 -> 象
            if k == 0:
                exp = f"{uu}为{X[uu]}"
            else:
                exp = XIANG[want[0]] and (X[uu] + X[lu] + want[2:])
            if exp != want:
                errs.append(f"{gname}宫 第{k+1}卦 表中为 {want}，爻变推得 {exp}")
    return errs


def najia_lines(upper, lower):
    """返回 6 爻的 (天干, 地支)，索引 0=初爻。"""
    out = []
    for part, tri in ((0, lower), (1, upper)):
        gan = NAJIA[tri][part]
        zhis = NAJIA[tri][2 + part]
        for i in range(3):
            out.append((gan, zhis[i]))
    return out


def main():
    print("=== 八宫结构自检 ===")
    errs = check_structure()
    print("结构错误数:", len(errs))
    for e in errs:
        print("  ", e)

    print("\n=== 64 卦参考表（宫/世应/纳甲/六亲）===")
    print("序 | 卦名 | 宫(五行) | 世/应 | 初爻..上爻 (干支部) | 六亲")
    n = 0
    for gname, gwx, guas in GONG:
        for k, g in enumerate(guas):
            n += 1
            # 由卦名推断上下卦
            if "为" in g:
                uu = lu = g[0]
            else:
                uu, lu = XIANG[g[0]], XIANG[g[1]]
            lines = najia_lines(uu, lu)
            shi, ying = SHI_YING[k]
            cell = " ".join(f"{G}{Z}" for G, Z in lines)
            lq = " ".join(liuqin(gwx, WX_OF_ZHI[Z]) for G, Z in lines)
            print(f"{n:02d} {g} {gname}宫({gwx}) 世{shi}应{ying} {cell} | {lq}")
    print("\n总卦数:", n)


if __name__ == "__main__":
    main()
