# -*- coding: utf-8 -*-
"""大六壬（六壬神课）排盘 —— L1 术法层。

设计原则
--------
1. **只用 L0 内核**（``wushu.core``）的历法与干支能力，不重写 JDN/节气/旬空。
2. **只排盘、只标结构**：输出三传六亲、旺衰、旬空、天将等**结构信息**，
   **不含任何吉凶断语**。断课是使用者的工作，本模块只保证"盘面可算"。
3. 每一条规则都能在 ``docs/07-大六壬.md`` 里找到对应章节 + 来源依据。
4. 流派分歧一律落成参数开关，并在返回值 ``生效参数`` 里回显。

用法::

    from wushu.core import Instant
    from wushu.liuren import liuren
    pan = liuren(Instant(2025, 3, 18, 10, 30))
    print(pan["三传"])

坐标约定（全篇统一）
--------------------
* 支序 0=子 … 11=亥；干序 0=甲 … 9=癸（与 ``docs/00`` 一致）。
* **地盘**：固定十二支按支序排在十二宫，宫位名即支名。
* **天盘**：把「月将」放在「占时支」所在的地盘宫上，其余十一支顺行布之。
  即 ``天盘[j] = (月将 + j - 时支) % 12``；记作 ``F(j)``。
* 「上神」= 某地盘宫之上的天盘神 = ``F(地盘支序)``。
"""
from __future__ import annotations

from .core import (
    GAN, SHENG, WX_GAN, WX_ZHI, ZHI, KE, changsheng, gz_index, gz_of, liuqin,
    xun_head, xun_kong, xun_name,
)

__all__ = [
    "liuren", "JI_GONG", "JI_GONG_KOUJUE", "YUEJIANG_NAME", "YUEJIANG_KOUJUE",
    "TIANJIANG", "GUI_REN", "XING", "YIMA", "WANG_SHUAI", "KE_TI",
    "month_general_index", "tianpan", "xun_dun_gan",
]

# =====================================================================
# 1. 静态数据表（全部在 docs/07 有对应表格与来源）
# =====================================================================

#: 十干寄宫：日干 → 寄宫地支序。口诀见 ``JI_GONG_KOUJUE``。
#: 依据《六壬大全·入手法·十干寄宫》（四部丛刊/识典古籍影印本）。
JI_GONG = {
    "甲": 2,   # 寅
    "乙": 4,   # 辰
    "丙": 5,   # 巳
    "丁": 7,   # 未
    "戊": 5,   # 巳
    "己": 7,   # 未
    "庚": 8,   # 申
    "辛": 10,  # 戌
    "壬": 11,  # 亥
    "癸": 1,   # 丑
}

JI_GONG_KOUJUE = (
    "甲课寅兮乙课辰，丙戊课巳不须论。"
    "丁己课未庚申土，辛戌壬亥是其真。癸课原来丑宫坐，分明不用四正神。"
)
# 注：通行本第三句有作「丁巳课未」者，属「丁己」之形讹（己、巳形近）；
# 四正神 = 子午卯酉，寄宫确实一个都不用，可作内部校验。

#: 十二月将：支序 → 将名。换将以**中气**为界（主流）。
YUEJIANG_NAME = {
    0: "神后", 1: "大吉", 2: "功曹", 3: "太冲", 4: "天罡", 5: "太乙",
    6: "胜光", 7: "小吉", 8: "传送", 9: "从魁", 10: "河魁", 11: "登明",
}

YUEJIANG_KOUJUE = (
    "大寒神后，雨水登明，春分河魁，谷雨从魁，小满传送，夏至小吉，"
    "大暑胜光，处暑太乙，秋分天罡，霜降太冲，小雪功曹，冬至大吉。"
)

#: 中气 → 换将后的月将支。键为太阳黄经（度）。与 ``core.TERMS24`` 索引一致。
ZHONGQI_YUEJIANG = {
    300: 0,    # 大寒 → 神后（子）
    330: 11,   # 雨水 → 登明（亥）
    0: 10,     # 春分 → 河魁（戌）
    30: 9,     # 谷雨 → 从魁（酉）
    60: 8,     # 小满 → 传送（申）
    90: 7,     # 夏至 → 小吉（未）
    120: 6,    # 大暑 → 胜光（午）
    150: 5,    # 处暑 → 太乙（巳）
    180: 4,    # 秋分 → 天罡（辰）
    210: 3,    # 霜降 → 太冲（卯）
    240: 2,    # 小雪 → 功曹（寅）
    270: 1,    # 冬至 → 大吉（丑）
}

#: 十二天将，顺序固定（贵蛇雀合勾龙空虎常玄阴后）。
TIANJIANG = [
    "贵人", "螣蛇", "朱雀", "六合", "勾陈", "青龙",
    "天空", "白虎", "太常", "玄武", "太阴", "天后",
]

#: 天乙贵人：日干 → (昼贵支序, 夜贵支序)。口诀「甲戊庚牛羊…」。
GUI_REN = {
    "甲": (1, 7),    # 丑 / 未
    "乙": (0, 8),    # 子 / 申
    "丙": (11, 9),   # 亥 / 酉
    "丁": (11, 9),
    "戊": (1, 7),
    "己": (0, 8),
    "庚": (1, 7),
    "辛": (6, 2),    # 午 / 寅
    "壬": (3, 5),    # 卯 / 巳
    "癸": (3, 5),
}
#: 异本：庚辛同取「马虎」（庚也作昼午夜寅）。属流派差异，用 ``guiren`` 开关切。
GUI_REN_GENGXIN = dict(GUI_REN, **{"庚": (6, 2)})

GUI_REN_KOUJUE = "甲戊庚牛羊，乙己鼠猴乡，丙丁猪鸡位，壬癸兔蛇藏，六辛逢马虎。"

#: 相刑：支序 → 被刑之支序。自刑四支原地打转。
XING = {
    0: 3, 3: 0,            # 子卯互刑
    2: 5, 5: 8, 8: 2,      # 寅→巳→申→寅
    1: 10, 10: 7, 7: 1,    # 丑→戌→未→丑
    4: 4, 6: 6, 9: 9, 11: 11,  # 辰午酉亥自刑
}

#: 驿马（日支三合局的马）。申子辰马寅、寅午戌马申、巳酉丑马亥、亥卯未马巳。
YIMA = {
    8: 2, 0: 2, 4: 2,
    2: 8, 6: 8, 10: 8,
    5: 11, 9: 11, 1: 11,
    11: 5, 3: 5, 7: 5,
}

#: 旺相休囚死：五行 → (当令时) 的名称；实际判定见 ``_wangshuai``。
WANG_SHUAI = ("旺", "相", "休", "囚", "死")

#: 九宗门（判定顺序即此表顺序，但伏吟/返吟需前置，见 ``_take_sanchuan``）。
KE_TI = (
    "贼克", "比用", "涉害", "遥克", "昴星", "别责", "八专", "伏吟", "返吟",
)

#: 五合（天干相合），用于别责课「刚日干合上头神」。
GAN_HE = {0: 5, 5: 0, 1: 6, 6: 1, 2: 7, 7: 2, 3: 8, 8: 3, 4: 9, 9: 4}


# =====================================================================
# 2. 小工具（全部基于 core 的常量，不引入新口径）
# =====================================================================

def _ke(a: str, b: str) -> bool:
    """五行 a 克 五行 b。"""
    return KE[a] == b


def _sheng(a: str, b: str) -> bool:
    """五行 a 生 五行 b。"""
    return SHENG[a] == b


def _yang(i: int) -> bool:
    """支序/干序偶数 = 阳。"""
    return i % 2 == 0


def _wangshuai(ling: str, wx: str) -> str:
    """以月建五行 ``ling`` 为「令」，判 ``wx`` 的旺相休囚死。docs/00 §10、docs/07 §2.9。"""
    if wx == ling:
        return "旺"
    if _sheng(ling, wx):
        return "相"
    if _sheng(wx, ling):
        return "休"
    if _ke(wx, ling):
        return "囚"
    if _ke(ling, wx):
        return "死"
    return "?"


def month_general_index(sun_lon: float, mode: str = "zhongqi") -> int:
    """太阳视黄经 → 月将支序。

    ``mode="zhongqi"``：中气换将（主流，默认），雨水(330°)后起登明亥。
    ``mode="jieqi"``  ：节气换将（异说），立春(315°)后起神后子。
    """
    deg = int(sun_lon // 15) * 15
    if mode == "zhongqi":
        base, top = 330, 11   # 雨水后 → 亥
    elif mode == "jieqi":
        base, top = 315, 0    # 立春后 → 子
    else:
        raise ValueError(f"未知换将口径 {mode!r}（可选 zhongqi / jieqi）")
    k = ((deg - base) % 360) // 30
    return (top - k) % 12


def tianpan(jiang: int, hour: int) -> list[int]:
    """天盘：``F(j) = (月将 + j - 时支) % 12``，下标为地盘支序。"""
    return [(jiang + j - hour) % 12 for j in range(12)]


def _pos_of(F: list[int], zhi: int) -> int:
    """某天盘支落在哪一地盘宫（F 的逆）。"""
    return F.index(zhi)


def xun_dun_gan(day_gz: int, zhi: int) -> str | None:
    """旬遁干：以日干支所在旬首为「甲」，顺布**十二**支（不是十支）。

    注意：旬遁是支→干的定长对应，模数是 12 而非 10：
    旬首支为甲，其后九支依次为乙丙丁戊己庚辛壬癸，余二支即空亡，无干。
    与「旬空」同源，是本模块默认的遁干口径（``dungan="xun"``）。
    """
    h = xun_head(day_gz)
    off = (zhi - h) % 12
    if off >= 10:
        return None
    return GAN[off]


def _wushu_dun_gan(day_gan: str, zhi: int) -> str:
    """五鼠遁遁干（异说，``dungan="wushu"``）：以日干起五鼠遁周布十二支。"""
    return GAN[(2 * (GAN.index(day_gan) % 5) + zhi) % 10]


# =====================================================================
# 3. 九宗门：取三传
# =====================================================================
# 内部约定：三传用支序表示，返回 (初, 中, 末, 宗门, 格, 说明)


def _shehai_depth(F: list[int], upper: int, mode: str) -> int:
    """涉害深浅：从「该神所临地盘宫」顺行至「本家」，途中所遇克数。

    ``mode="ke_wo"``：只数「地盘支克该神」（合「受克深处为用」原文）。
    ``mode="both"`  ：克我与我克都数（合原文丁卯日例「土位五重」的数法）。
    """
    home = upper                       # 本家 = 自身支位
    start = _pos_of(F, upper)          # 所临地盘宫
    wx = WX_ZHI[ZHI[upper]]
    n = 0
    q = (start + 1) % 12
    while q != home:
        other = WX_ZHI[ZHI[q]]
        if _ke(other, wx):
            n += 1
        elif mode == "both" and _ke(wx, other):
            n += 1
        q = (q + 1) % 12
    return n


def _meng_rank(pos: int) -> int:
    """所临地盘宫的三等分级：四孟 0 < 四仲 1 < 四季 2。"""
    if pos in (2, 5, 8, 11):      # 寅申巳亥
        return 0
    if pos in (0, 3, 6, 9):       # 子午卯酉
        return 1
    return 2                      # 辰戌丑未


def _pick_by_shaihai(F, cands, day_gan, mode):
    """涉害法：数深浅 → 四孟/仲/季（见机·察微）→ 先见者（缀瑕）。

    返回 ``(初传支序, 格名, 说明)``。格名随**真正起决定作用**的那一步命名。
    """
    scored = [(c, _shehai_depth(F, c, mode)) for c in cands]
    best = max(s for _, s in scored)
    deep = [c for c, s in scored if s == best]
    if len(deep) == 1:
        return deep[0], "涉害", f"涉害深浅 {best} 最深，取之"
    ranked = min(_meng_rank(_pos_of(F, c)) for c in deep)
    meng = [c for c in deep if _meng_rank(_pos_of(F, c)) == ranked]
    if len(meng) == 1:
        name = "见机" if ranked == 0 else "察微"
        word = "孟" if ranked == 0 else ("仲" if ranked == 1 else "季")
        return meng[0], name, f"涉害相等({best})，{name}：取临{word}位之神"
    # 缀瑕：涉害复相等 → 取四课中先见之神（刚日干上先、柔日辰上先的近似实现）
    return meng[0], "缀瑕", f"涉害复等({best})，缀瑕：取四课中先见之神"


def _take_sanchuan(F, day_gan, day_zhi, hour, jiang, *, shehai="ke_wo",
                   force=None):
    """九宗门取三传。返回 ``(初, 中, 末, 宗门, 格, 说明)``，支序。"""

    def mid_last(chu):
        return chu, F[chu], F[F[chu]]

    g = JI_GONG[day_gan]
    z = ZHI.index(day_zhi)
    u1, u2 = F[g], F[F[g]]
    u3, u4 = F[z], F[F[z]]

    # 四课：(课序, 下五行, 上神支序)
    kes = [
        (1, WX_GAN[day_gan], u1),
        (2, WX_ZHI[ZHI[u1]], u2),
        (3, WX_ZHI[day_zhi], u3),
        (4, WX_ZHI[ZHI[u3]], u4),
    ]
    zei, ke = [], []
    for idx, low_wx, up in kes:
        up_wx = WX_ZHI[ZHI[up]]
        if _ke(low_wx, up_wx):
            zei.append((idx, up))
        elif _ke(up_wx, low_wx):
            ke.append((idx, up))

    def dedup(pairs):
        out, seen = [], set()
        for idx, up in pairs:
            if up not in seen:
                seen.add(up)
                out.append((idx, up))
        return out

    # ---------------- 伏吟：月将 == 时支（天盘=地盘） ----------------
    if force in (None, "伏吟") and jiang == hour:
        if zei or ke:                                   # 伏吟有克
            cands = dedup(zei or ke)
            chu = cands[0][1]
            kind = "贼" if zei else "克"
            how = f"伏吟有克（{kind}），仍用贼克，取上神 {ZHI[chu]}"
            ge = "有克"
        else:
            # 无克：刚(阳)日取干，柔(阴)日取辰
            if _yang(GAN.index(day_gan)):
                chu, how, ge = g, "刚日自任：取日干寄宫上神", "自任"
            else:
                chu, how, ge = z, "柔日自信：取日支上神", "自信"
        # 中传取初传之刑；末传取中传之刑
        mid = XING[chu]
        if mid == chu:                                  # 初传自刑 → 次传颠倒日辰
            mid = z if chu == g else g
            how += "；初传自刑，中传改取日辰"
        last = XING[mid]
        if last == mid:                                 # 次传又自刑 → 取冲
            last = (mid + 6) % 12
            how += "；中传自刑，末传取其冲"
        return chu, mid, last, "伏吟", ge, how

    # ---------------- 返吟：月将 == 时支+6（天盘全冲地盘） ----------------
    if force in (None, "返吟") and jiang == (hour + 6) % 12:
        if zei or ke:                                   # 返吟有克 → 贼克
            cands = dedup(zei or ke)
            if len(cands) == 1:
                chu = cands[0][1]
            else:
                ups = [c[1] for c in cands]
                bity = [u for u in ups if _yang(u) == _yang(GAN.index(day_gan))]
                if len(bity) == 1:
                    chu = bity[0]
                else:
                    chu, _, _ = _pick_by_shaihai(
                        F, bity if bity else ups, day_gan, shehai)
            return (*mid_last(chu), "返吟", "有克", "返吟有克，仍用贼克")
        # 无贼克：先看遥克，仍无则井栏射
        ups = [u1, u2, u3, u4]
        yao = _yaoke(F, day_gan, ups)
        if yao:
            chu = yao
            return (*mid_last(chu), "返吟", "遥克", "返吟无贼克，改以遥克取用")
        chu = YIMA[z]                                   # 驿马发用
        return chu, u3, u1, "返吟", "井栏射", (
            "返吟无克，井栏射：驿马发用，中传支上神，末传干上神")

    # ---------------- 一、贼克 ----------------
    if force in (None, "贼克", "比用", "涉害") and (zei or ke):
        cands = dedup(zei or ke)
        kind = "下贼上" if zei else "上克下"
        if len(cands) == 1:
            name = "重审" if zei else "元首"
            return (*mid_last(cands[0][1]), "贼克", name,
                    f"四课只一处{kind}，取上神")
        ups = [c[1] for c in cands]
        # ---------------- 二、比用 ----------------
        if force in (None, "比用", "涉害"):
            bity = [u for u in ups if _yang(u) == _yang(GAN.index(day_gan))]
            if len(bity) == 1:
                return (*mid_last(bity[0]), "比用", "知一",
                        f"{kind}两处以上，取与日干同阴阳之神")
            # 俱比 / 俱不比 → 涉害
            pool = bity if bity else ups
            chu, sub, why = _pick_by_shaihai(F, pool, day_gan, shehai)
            return (*mid_last(chu), "涉害", sub, why)

    # ---------------- 四、遥克 ----------------
    ups = [u1, u2, u3, u4]
    if force in (None, "遥克"):
        yao = _yaoke(F, day_gan, ups)
        if yao is not None:
            kind = "蒿矢" if _ke(WX_ZHI[ZHI[yao]], WX_GAN[day_gan]) else "弹射"
            return (*mid_last(yao), "遥克", kind,
                    "四课无贼克，以遥克取用（神遥克日名蒿矢／日遥克神名弹射）")

    # ---------------- 五、昴星 / 六、别责 / 七、八专 ----------------
    if force in (None, "别责", "八专", "昴星"):
        # 别责：四课不全（只有三课）——第一课上神恰为日支，令二课与三课重复
        if u1 == z:
            if _yang(GAN.index(day_gan)):
                he_gan = GAN[GAN_HE[GAN.index(day_gan)]]   # 日干五合之干
                chu = F[JI_GONG[he_gan]]
                how = "刚日干合上头神：取干合之干寄宫上之天盘神"
            else:
                chu = F[(z + 4) % 12]
                how = "柔日支前三合取：日支三合局顺行下一辰之上神"
            return chu, u1, u1, "别责", "别责", how
        # 八专：干支同位（干寄宫 == 日支），四课只剩两课
        if g == z:
            if _yang(GAN.index(day_gan)):
                chu = (u1 + 2) % 12
                how = "刚日自日上神顺数三位"
            else:
                chu = (u4 - 2) % 12
                how = "柔日自辰阴（第四课上神）逆数三位"
            return chu, u1, u1, "八专", "八专", how
        # 昴星：四课全、无贼克、无遥克
        yang = _yang(GAN.index(day_gan))
        chu = F[9] if yang else _pos_of(F, 9)
        name = "虎视" if yang else "冬蛇掩目"
        if yang:
            return chu, u3, u1, "昴星", name, "阳日仰视：取地盘酉上神发用，中传支上、末传干上"
        return chu, u1, u3, "昴星", name, "阴日俯视：取天盘酉下神发用，中传干上、末传支上"

    raise ValueError(f"无法取传（force={force!r}）")


def _yaoke(F, day_gan, ups) -> int | None:
    """遥克：先「神遥克日」（蒿矢），无则「日遥克神」（弹射）；多则取比者。"""
    d = WX_GAN[day_gan]
    god_ke_day = [u for u in ups if _ke(WX_ZHI[ZHI[u]], d)]
    day_ke_god = [u for u in ups if _ke(d, WX_ZHI[ZHI[u]])]
    for group in (god_ke_day, day_ke_god):
        if not group:
            continue
        bity = [u for u in group if _yang(u) == _yang(GAN.index(day_gan))]
        pool = bity if bity else group
        # 去重保序
        seen, uniq = set(), []
        for u in pool:
            if u not in seen:
                seen.add(u)
                uniq.append(u)
        return uniq[0]
    return None


# =====================================================================
# 4. 主排盘函数
# =====================================================================

def liuren_raw(day_gan: str, day_zhi: str, hour_zhi: str, jiang_zhi: str, *,
               month_zhi=None, year_gz=None, sex="male", daynight="maoyou",
               guiren="jiawugeng", shehai="ke_wo", dungan="xun",
               force=None) -> dict:
    """以「日干支 + 时支 + 月将支」直接排盘（不含历法换算）。

    供古籍课例对拍与单测使用：古籍只记「某日某时某将」，不记公历日期。
    输出结构与 :func:`liuren` 一致，缺历法来源的字段置 ``None``。
    """
    if day_gan not in GAN or day_zhi not in ZHI:
        raise ValueError(f"非法日干支 {day_gan}{day_zhi}")
    if hour_zhi not in ZHI or jiang_zhi not in ZHI:
        raise ValueError(f"非法时支/月将 {hour_zhi}{jiang_zhi}")
    if daynight != "maoyou":
        raise ValueError(f"暂只实现 daynight='maoyou'，收到 {daynight!r}")
    if guiren not in ("jiawugeng", "jiawu_gengxin"):
        raise ValueError(f"未知贵人口径 {guiren!r}")
    if shehai not in ("ke_wo", "both"):
        raise ValueError(f"未知涉害数法 {shehai!r}")
    if dungan not in ("xun", "wushu"):
        raise ValueError(f"未知遁干口径 {dungan!r}")

    day_gz = gz_index(day_gan, day_zhi)
    hour = ZHI.index(hour_zhi)
    jiang_zhi_idx = ZHI.index(jiang_zhi)
    F = tianpan(jiang_zhi_idx, hour)

    # ---- 昼夜与贵人 ----
    is_day = 3 <= hour <= 8           # 卯..申 为昼
    table = GUI_REN if guiren == "jiawugeng" else GUI_REN_GENGXIN
    gui_zhi = table[day_gan][0 if is_day else 1]
    gui_pos = _pos_of(F, gui_zhi)     # 贵人所临地盘宫
    shun = gui_pos in (11, 0, 1, 2, 3, 4)   # 临亥子丑寅卯辰 → 顺行
    step = 1 if shun else -1
    tj_at = [TIANJIANG[((j - gui_pos) * step) % 12] for j in range(12)]
    tj_of_upper = {ZHI[F[j]]: tj_at[j] for j in range(12)}

    # ---- 四课 ----
    g = JI_GONG[day_gan]
    z = ZHI.index(day_zhi)
    u1, u2, u3, u4 = F[g], F[F[g]], F[z], F[F[z]]
    raw_kes = [
        (1, day_gan, WX_GAN[day_gan], g, u1),
        (2, ZHI[u1], WX_ZHI[ZHI[u1]], u1, u2),
        (3, day_zhi, WX_ZHI[day_zhi], z, u3),
        (4, ZHI[u3], WX_ZHI[ZHI[u3]], u3, u4),
    ]
    kes = []
    for idx, low_name, low_wx, low_zhi, up in raw_kes:
        up_wx = WX_ZHI[ZHI[up]]
        rel = ""
        if _ke(low_wx, up_wx):
            rel = "下贼上"
        elif _ke(up_wx, low_wx):
            rel = "上克下"
        kes.append({
            "课": idx,
            "下": low_name,
            "下支": ZHI[low_zhi],
            "下五行": low_wx,
            "上": ZHI[up],
            "上五行": up_wx,
            "取用": rel,
        })

    # ---- 三传 ----
    chu, mid, last, zong, ge, why = _take_sanchuan(
        F, day_gan, day_zhi, hour, jiang_zhi_idx, shehai=shehai, force=force)

    kong = set(xun_kong(day_gz))
    ling = WX_ZHI[month_zhi] if month_zhi else None
    sanchuan = []
    for pos, idx in (("初传", chu), ("中传", mid), ("末传", last)):
        bx = ZHI[idx]
        wx = WX_ZHI[bx]
        gan = xun_dun_gan(day_gz, idx) if dungan == "xun" \
            else _wushu_dun_gan(day_gan, idx)
        sanchuan.append({
            "传": pos,
            "支": bx,
            "支序": idx,
            "五行": wx,
            "遁干": gan,
            "六十甲子": (gan + bx) if gan else None,
            "天将": tj_of_upper[bx],
            "六亲": liuqin(WX_GAN[day_gan], wx),
            "旺衰": _wangshuai(ling, wx) if ling else None,
            "十二长生": changsheng(day_gan, bx),
            "旬空": bx in kong,
            "与日干关系": _rel_text(WX_GAN[day_gan], wx),
        })

    yima = ZHI[YIMA[z]]
    return {
        "术数": "大六壬",
        "四柱": None,
        "年柱": year_gz,
        "月建": month_zhi,
        "月建五行": ling,
        "日干支": day_gan + day_zhi,
        "日干": day_gan,
        "日支": day_zhi,
        "日干阴阳": "阳" if _yang(GAN.index(day_gan)) else "阴",
        "日干五行": WX_GAN[day_gan],
        "日支五行": WX_ZHI[day_zhi],
        "日支阴阳": "阳" if _yang(z) else "阴",
        "时支": hour_zhi,
        "旬": xun_name(day_gz),
        "旬首": "甲" + ZHI[xun_head(day_gz)],
        "旬空": list(xun_kong(day_gz)),
        "月将": {
            "支": ZHI[jiang_zhi_idx],
            "支序": jiang_zhi_idx,
            "名": YUEJIANG_NAME[jiang_zhi_idx],
            "换将口径": "raw",
        },
        "地盘": {ZHI[j]: ZHI[j] for j in range(12)},
        "天盘": [
            {"地盘": ZHI[j], "天盘": ZHI[F[j]], "天将": tj_at[j]}
            for j in range(12)
        ],
        "天盘映射": {ZHI[j]: ZHI[F[j]] for j in range(12)},
        "天将分布": {ZHI[F[j]]: tj_at[j] for j in range(12)},
        "昼夜": "昼" if is_day else "夜",
        "昼夜分界": "卯～申为昼，酉～寅为夜",
        "贵人": {
            "支": ZHI[gui_zhi],
            "口诀口径": guiren,
            "所临地盘": ZHI[gui_pos],
            "顺逆": "顺行" if shun else "逆行",
        },
        "课数": len(kes),
        "四课": kes,
        "传数": len(sanchuan),
        "三传": sanchuan,
        "课体": {
            "宗门": zong,
            "格": ge,
            "说明": why,
            "九宗门全表": list(KE_TI),
        },
        "驿马": yima,
        "日支三合": _sanhe_group(z),
        "生效参数": {
            "sex": sex, "daynight": daynight, "guiren": guiren,
            "shehai": shehai, "dungan": dungan, "force": force,
        },
    }


def liuren(inst, *, sex="male", daynight="maoyou", guiren="jiawugeng",
           jiang="zhongqi", shehai="ke_wo", dungan="xun", force=None) -> dict:
    """大六壬排盘。

    参数
    ----
    inst : ``wushu.core.Instant``
        占时（或出生时刻）。真太阳时/换日口径由 ``Instant`` 自身配置。
    sex : ``"male"`` | ``"female"``
        只进 ``生效参数`` 回显，**不参与排盘**。
    daynight : ``"maoyou"``
        昼夜分界口径。``maoyou`` = 卯至申为昼、酉至寅为夜（主流）。
    guiren : ``"jiawugeng"`` | ``"jiawu_gengxin"``
        贵人口诀异本。前者「甲戊庚牛羊」，后者「庚辛逢马虎」（庚同辛）。
    jiang : ``"zhongqi"`` | ``"jieqi"``
        换将口径。``zhongqi`` = 中气换将（主流）；``jieqi`` = 节气换将（异说）。
    shehai : ``"ke_wo"`` | ``"both"``
        涉害深浅数法。
    dungan : ``"xun"`` | ``"wushu"``
        遁干口径：旬遁（默认）或五鼠遁。
    force : ``None`` | 宗门户名
        仅供调试/校验强制走某一宗门（不作正常输入）。

    返回
    ----
    dict
        见 ``docs/07-大六壬.md`` §1.2 的字段说明（30+ 字段）。
    """
    day_gz = inst.day_gz
    day_gan, day_zhi = gz_of(day_gz)
    jiang_idx = month_general_index(inst.solar_longitude, jiang)

    pan = liuren_raw(
        day_gan, day_zhi, inst.hour_zhi, ZHI[jiang_idx],
        month_zhi=inst.month_zhi, year_gz=inst.year_gz,
        sex=sex, daynight=daynight, guiren=guiren,
        shehai=shehai, dungan=dungan, force=force,
    )
    pan["输入时刻"] = {
        "公历": f"{inst.y:04d}-{inst.m:02d}-{inst.d:02d} "
                f"{inst.hh:02d}:{inst.mi:02d}",
        "时区": inst.tz,
        "经度": inst.lon,
        "真太阳时": inst.true_solar,
        "换日口径": inst.day_divide,
    }
    pan["四柱"] = inst.pillars()
    pan["月将"]["太阳视黄经"] = round(inst.solar_longitude, 3)
    pan["月将"]["换将中气"] = _zhongqi_name(inst.solar_longitude, jiang)
    pan["生效参数"].update({
        "jiang": jiang,
        "day_divide": inst.day_divide,
        "year_divide": inst.year_divide,
        "true_solar": inst.true_solar,
        "lon": inst.lon,
        "tz": inst.tz,
    })
    pan["时干支"] = inst.hour_gz
    return pan


def _rel_text(day_wx: str, wx: str) -> str:
    if day_wx == wx:
        return "比和"
    if _sheng(day_wx, wx):
        return "日干生之"
    if _sheng(wx, day_wx):
        return "生扶日干"
    if _ke(day_wx, wx):
        return "日干克之"
    return "克日干"


def _zhongqi_name(sun_lon: float, mode: str = "zhongqi") -> str:
    """本盘月将是由哪一个「换将气」起算的（回显用，便于复核换将边界）。"""
    zhongqi = {300: "大寒", 330: "雨水", 0: "春分", 30: "谷雨", 60: "小满",
               90: "夏至", 120: "大暑", 150: "处暑", 180: "秋分",
               210: "霜降", 240: "小雪", 270: "冬至"}
    jieqi = {315: "立春", 345: "惊蛰", 15: "清明", 45: "立夏", 75: "芒种",
             105: "小暑", 135: "立秋", 165: "白露", 195: "寒露",
             225: "立冬", 255: "大雪", 285: "小寒"}
    if mode == "zhongqi":
        deg = (int(sun_lon // 30) * 30) % 360      # 中气必为 30 的倍数
        return zhongqi.get(deg, f"{deg}°")
    deg = (int((sun_lon - 15) // 30) * 30 + 15) % 360  # 节必为 15+30k
    return jieqi.get(deg, f"{deg}°")


def _sanhe_group(z: int) -> str:
    groups = {0: "申子辰", 1: "巳酉丑", 2: "寅午戌", 3: "亥卯未"}
    return groups[z % 4]
