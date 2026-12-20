"""大六壬课体吉凶评估（传统断语层）。

本模块只做一件事：把 ``liuren.liuren()`` 排出的**结构**（课体、三传、天将、
神煞、四课）映射为**传统断语里的倾向性**（大吉/吉/平/凶/大凶 + 分值），
并把每一条倾向的依据、权重、原始值全部回显，便于复核与对拍。

纪律
----
1. **不预测**：不给概率，不断具体事件。
2. **不涉禁断**：不做疾病、寿命、法律、投资、婚配必然性判断（见 ``DISCLAIMER``）。
3. **可复算**：``分值 == clamp(Σ 条目.权重)``，clamp 区间 ``[-100, 100]``。
4. **分工边界**：不修改 ``liuren.py`` / ``core.py``；本模块需要的辅助函数自备。
   因为 ``liuren.liuren_raw()`` 只实现 ``daynight="maoyou"``，「昼夜」开关若取
   ``standard``，本模块**自行重算天将分布**（见 ``_tianjiang_map``），并在口径里回显。

设计依据见 ``docs/07-大六壬.md`` §9；口诀原文见《六壬大全·课目》《六壬大全·德煞》
（[识典古籍影印本](https://www.shidianguji.com/book/SK1599/chapter/1k1lqkdru2ubu)）。
"""

from __future__ import annotations

from .core import GAN, ZHI, WX_GAN, WX_ZHI, SHENG, KE, gz_of
from .liuren import (GUI_REN, GUI_REN_GENGXIN, JI_GONG, TIANJIANG, YIMA,
                     liuren)

__all__ = [
    "DISCLAIMER", "BAND_TABLE", "band", "evaluate",
    "KE_TI_JX", "TIANJIANG_W", "REL_W", "LU", "DE", "PATTERN_W",
    "DEFAULT_OPTIONS", "五档",
]

# ---------------------------------------------------------------------------
# 0. 契约常量
# ---------------------------------------------------------------------------

DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

#: 档位阈值表：(下界, 上界, 档位名)，区间为闭区间，单位「分」
BAND_TABLE = (
    (50, 100, "大吉"),
    (20, 49, "吉"),
    (-19, 19, "平"),
    (-49, -20, "凶"),
    (-100, -50, "大凶"),
)

五档 = ("大吉", "吉", "平", "凶", "大凶")
_无评估 = "无评估"

DEFAULT_OPTIONS = {
    "涉害法": "ke_wo",
    "贵人": "jiawugeng",
    "昼夜": "maoyou",
}

_OPT_CHOICES = {
    "涉害法": ("ke_wo", "both"),
    "贵人": ("jiawugeng", "jiawu_gengxin"),
    "昼夜": ("maoyou", "standard"),
}

# ---------------------------------------------------------------------------
# 1. 数据表（与 docs/07 §9 逐行对应；文档 → 代码由 verify 对拍）
# ---------------------------------------------------------------------------

#: 表 9-2  九宗门课体吉凶倾向。(宗门, 格) -> (传统名, 权重, 吉凶, 依据)
#: 依据列全部取《六壬大全·课目》原文（括号内为该课口诀的断语部分）。
KE_TI_JX = {
    ("贼克", "元首"): ("元首", 12, "吉",
                      "「一上克其下，天地得位品物亨」——亨，最吉"),
    ("贼克", "重审"): ("重审", 8, "吉",
                      "「一下贼乎上，以臣诤君详审行」——详审而后行，次吉"),
    ("比用", "知一"): ("知一", 2, "平",
                      "「上下二相克，择比而用允执中」——执中，平"),
    ("涉害", "涉害"): ("涉害", -8, "凶",
                      "「俱比俱不比，度难归家深浅逢」——度难，多艰"),
    ("涉害", "见机"): ("见机", 0, "平",
                      "涉害相等而用四孟，见机而动（同书涉害法「用为见机格」）"),
    ("涉害", "察微"): ("察微", -2, "平",
                      "无孟取仲季，察微而用（同书涉害法「用为察微格」）"),
    ("涉害", "缀瑕"): ("缀瑕", -4, "凶",
                      "涉害复相等，取四课先见者（同书涉害法「缀瑕格」）"),
    ("遥克", "蒿矢"): ("蒿矢", -4, "凶",
                      "「遥克神日互相克，蒿矢弹射势为轻」——势轻"),
    ("遥克", "弹射"): ("弹射", -6, "凶",
                      "同上，「弹射」为日遥克神，力更不及"),
    ("昴星", "虎视"): ("虎视", -8, "凶",
                      "「卯宿四课无克遥，阴伏掩目阳转蓬」——阳日转蓬，身不由己"),
    ("昴星", "冬蛇掩目"): ("冬蛇掩目", -10, "凶",
                           "同上，阴日如冬蛇掩目，闭塞"),
    ("别责", "别责"): ("别责", -6, "凶",
                       "「别责无克三课备，刚三柔六九为宗」——四课不全，单弱"),
    ("八专", "八专"): ("八专", -8, "凶",
                       "「八专二课俱无克，日阳辰阴顺逆从」——二课，最单"),
    ("伏吟", "有克"): ("伏吟有克", -6, "凶",
                       "「伏吟天地俱不动，乙癸有克法不同」——天地不动"),
    ("伏吟", "自任"): ("自任", -12, "凶",
                       "伏吟无克，刚日取干；「天地俱不动」，静守之象"),
    ("伏吟", "自信"): ("自信", -12, "凶",
                       "伏吟无克，柔日取辰；同上"),
    ("返吟", "有克"): ("无依", -10, "凶",
                       "「返吟有克往来取」——往来反覆，无依"),
    ("返吟", "井栏射"): ("井栏射", -12, "凶",
                         "「井栏丑未丁巳辛」——返吟无克，六日之课，最无依"),
}

#: 表 9-5  十二天将吉凶。-> (权重, 吉凶)
TIANJIANG_W = {
    "贵人": (10, "吉"),
    "青龙": (9, "吉"),
    "六合": (6, "吉"),
    "太常": (6, "吉"),
    "太阴": (5, "吉"),
    "天后": (0, "平"),          # 中平：后妃之象，不加不减（⚠️待核实，异本作吉）
    "螣蛇": (-8, "凶"),
    "朱雀": (-6, "凶"),
    "勾陈": (-7, "凶"),
    "天空": (-9, "凶"),
    "白虎": (-12, "凶"),
    "玄武": (-10, "凶"),
}

#: 表 9-3  三传五行与日干的关系权重。键 = 关系名（以「日干」为主语的反向表述）
REL_W = {
    "生我": 7,    # 传生干：生扶
    "我生": -3,   # 干生传：泄气
    "克我": -8,   # 传克干：为鬼
    "我克": 3,    # 干克传：为财（财为我用，然亦劳）
    "比和": 1,
}

#: 表 9-4  三传格局权重
PATTERN_W = {
    "全生我": 10,
    "全克我": -12,
    "全我克": 6,
    "全我生": -6,
    "全比和": 0,
    "递生": 6,
    "递克": -8,
    "三合局": 8,
    "三合局克日": -6,
    "三会局": 4,
    "三会局克日": -4,
}

#: 表 9-6  神煞权重
SHENSHA_W = {
    "禄入传": 6,
    "日德入传": 4,
    "驿马入传": 2,
    "天乙临干或入传": 8,
    "空亡一位": -5,
    "三传全空": -12,
    "岁破入传": -6,
    "月破入传": -6,
    "四课下贼上": -2,
    "四课上克下": -1,
    "贵人顺行": 2,
    "贵人逆行": -2,
    "凶将临干克日": -6,
    "吉将临干生我": 5,
}

#: 十干禄（临官位）。依据 docs/00 §10 十二长生表：阳干顺行、阴干逆行，
#: 长生后第 4 位为临官。甲长生亥→临官寅；乙长生午→逆行 4 位卯；余仿此。
LU = {
    "甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
    "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子",
}

#: 十干日德。取法：**阳干取本干寄宫，阴干取其合干之寄宫**（__待核实__，见 docs/07 §9-3）。
#: 甲寅 乙申 丙巳 丁亥 戊巳 己寅 庚申 辛巳 壬亥 癸巳
_GAN_HE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛", "辛": "丙",
           "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}


def _yang_gan(g: str) -> bool:
    return GAN.index(g) % 2 == 0


DE = {
    g: ZHI[JI_GONG[g if _yang_gan(g) else _GAN_HE[g]]]
    for g in GAN
}

#: 三合局 -> 局五行
_SANHE = {"申子辰": "水", "巳酉丑": "金", "寅午戌": "火", "亥卯未": "木"}
#: 三会局 -> 局五行
_SANHUI = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}

_ZHI_POS = {z: i for i, z in enumerate(ZHI)}


# ---------------------------------------------------------------------------
# 2. 小工具
# ---------------------------------------------------------------------------

def _clamp(x: int) -> int:
    """分值线性截断到 [-100, 100]。"""
    return max(-100, min(100, int(x)))


def band(score: int) -> str:
    """把分值映射为五档之一。"""
    s = _clamp(score)
    for lo, hi, name in BAND_TABLE:
        if lo <= s <= hi:
            return name
    return "平"


def _jx(w: int) -> str:
    """单条倾向的吉凶（只看符号）。"""
    if w > 0:
        return "吉"
    if w < 0:
        return "凶"
    return "平"


def _half(w: int) -> int:
    """半数权重，向零取整（避免 round 的银行家舍入带来的不可复算）。"""
    return w // 2 if w >= 0 else -((-w) // 2)


def _rel(day_wx: str, wx: str) -> str:
    """以日干为主语，判断某传的五行关系。"""
    if day_wx == wx:
        return "比和"
    if SHENG[wx] == day_wx:
        return "生我"
    if SHENG[day_wx] == wx:
        return "我生"
    if KE[wx] == day_wx:
        return "克我"
    return "我克"


def _item(xiang, zhi, jx, w, yiju) -> dict:
    return {"项": xiang, "值": zhi, "吉凶": jx, "权重": int(w), "依据": yiju}


def _pos_of(tianpan_map: dict, zhi: str) -> int:
    """天盘某支落在哪一地盘宫。"""
    for j in range(12):
        if tianpan_map[ZHI[j]] == zhi:
            return j
    return 0


def _tianjiang_map(tianpan_map: dict, day_gan: str, is_day: bool,
                   guiren: str):
    """按给定昼夜/贵人口径重算天将分布。

    返回 ``(天盘支 -> 天将, 贵人支, 贵人所临地盘序, 是否顺行)``。
    与 ``liuren.liuren_raw`` 内部算法一致（同一口诀、同一顺逆规则），
    只是**昼夜判据可以换成别的口径**，这是本模块唯一重复实现的内核逻辑。
    """
    table = GUI_REN if guiren == "jiawugeng" else GUI_REN_GENGXIN
    gui_zhi = table[day_gan][0 if is_day else 1]
    gui_pos = _pos_of(tianpan_map, ZHI[gui_zhi])
    shun = gui_pos in (11, 0, 1, 2, 3, 4)      # 临亥子丑寅卯辰 → 顺行
    step = 1 if shun else -1
    out = {}
    for j in range(12):
        up = tianpan_map[ZHI[j]]
        out[up] = TIANJIANG[((j - gui_pos) * step) % 12]
    return out, ZHI[gui_zhi], gui_pos, shun


def _seq_relation(wxs, table) -> bool:
    """三传是否构成顺/逆的「递生」或「递克」链。"""
    if len(wxs) != 3:
        return False
    fwd = table[wxs[0]] == wxs[1] and table[wxs[1]] == wxs[2]
    bwd = table[wxs[2]] == wxs[1] and table[wxs[1]] == wxs[0]
    return fwd or bwd


def _ju_of(zhis, table) -> str | None:
    """三传是否恰好凑成一局（三合/三会），返回局五行。"""
    if len(set(zhis)) != 3:
        return None
    s = "".join(sorted(zhis, key=lambda z: _ZHI_POS[z]))
    if len(s) != 3:
        return None
    for key, wx in table.items():
        if set(key) == set(s):
            return wx
    return None


def _nian_zhi(pan) -> str | None:
    """从盘的年柱取年支（年柱可能是六十甲子序号 int，也可能是干支字符串）。"""
    y = pan.get("年柱")
    if isinstance(y, int):
        return gz_of(y)[1]
    if isinstance(y, str) and len(y) >= 2:
        return y[-1]
    p = pan.get("四柱") or {}
    pz = p.get("年柱")
    if isinstance(pz, str) and len(pz) >= 2:
        return pz[-1]
    return None


def _norm_options(options) -> dict:
    """归一化开关；非法值静默回退默认（契约要求绝不抛异常）。"""
    out = dict(DEFAULT_OPTIONS)
    if isinstance(options, dict):
        for k, choices in _OPT_CHOICES.items():
            v = options.get(k)
            if isinstance(v, str) and v in choices:
                out[k] = v
    return out


# ---------------------------------------------------------------------------
# 3. 对外入口
# ---------------------------------------------------------------------------

def _empty(opts: dict, why: str) -> dict:
    """无评估结果：仍给足 4 条占位条目，保持返回契约一致。"""
    items = [
        _item("课体", "未取到", "平", 0, "docs/07 §9.2"),
        _item("三传", "未取到", "平", 0, "docs/07 §9.3"),
        _item("天将", "未取到", "平", 0, "docs/07 §9.5"),
        _item("神煞", "未取到", "平", 0, "docs/07 §9.6"),
    ]
    return {
        "术": "大六壬",
        "档位": _无评估,
        "分值": 0,
        "条目": items,
        "依据": "docs/07-大六壬.md §9（无法取盘时不出评估）",
        "口径": {
            "涉害法": opts["涉害法"],
            "贵人": opts["贵人"],
            "昼夜": opts["昼夜"],
            "阈值": "≥50 大吉；20–49 吉；−19–19 平；−49–−20 凶；≤−50 大凶",
            "分值": "Σ条目权重后 clamp 到 [−100, 100]",
            "未评估原因": why,
        },
        "说明": DISCLAIMER,
    }


def evaluate(inst, result=None, options=None) -> dict:
    """评估大六壬课体吉凶倾向。

    参数
    ----
    inst : ``wushu.core.Instant`` | None
        占时。``result`` 已给出时可传 ``None``。
    result : dict | None
        ``liuren.liuren(inst, ...)`` 的返回值。``None`` 则本函数自行排盘。
    options : dict | None
        ``{"涉害法": "ke_wo"|"both", "贵人": "jiawugeng"|"jiawu_gengxin",
        "昼夜": "maoyou"|"standard"}``。

    返回
    ----
    dict
        ``术 / 档位 / 分值 / 条目 / 依据 / 口径 / 说明``。
    """
    opts = _norm_options(options)
    try:
        pan = result
        if not (isinstance(pan, dict) and pan.get("三传")):
            if inst is None:
                return _empty(opts, "既无 result 也无 inst")
            pan = liuren(inst, shehai=opts["涉害法"], guiren=opts["贵人"],
                         daynight="maoyou")
        return _score(inst, pan, opts)
    except Exception as exc:                      # noqa: BLE001 契约：绝不抛异常
        return _empty(opts, f"评估异常：{type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# 4. 评分主体
# ---------------------------------------------------------------------------

def _score(inst, pan: dict, opts: dict) -> dict:
    day_gan = pan["日干"]
    day_wx = pan.get("日干五行") or WX_GAN[day_gan]
    sc = pan["三传"]
    wxs = [t["五行"] for t in sc]
    zhis = [t["支"] for t in sc]
    kes = pan.get("四课") or []

    items: list[dict] = []

    # ---- 天将分布：moyou 口径直接用盘里的，standard 口径重算 ----
    tj_map = pan.get("天将分布") or {}
    g_info = pan.get("贵人") or {}
    recomputed = False
    if opts["昼夜"] == "standard" and inst is not None:
        hf = getattr(inst, "hour_float", None)
        is_day = True if hf is None else (6.0 <= float(hf) < 18.0)
        tj_map, gui_zhi, gui_pos, shun = _tianjiang_map(
            pan["天盘映射"], day_gan, is_day, opts["贵人"])
        recomputed = True
    else:
        is_day = pan.get("昼夜") == "昼"
        gui_zhi = g_info.get("支")
        gp = g_info.get("所临地盘")
        gui_pos = _ZHI_POS.get(gp, 0) if isinstance(gp, str) else 0
        shun = g_info.get("顺逆") == "顺行"

    # ---- 1 课体 ----
    ke = pan.get("课体") or {}
    zong, ge = ke.get("宗门"), ke.get("格")
    name, w1, jx1, src1 = KE_TI_JX.get(
        (zong, ge), (str(ge), 0, "平", "课体未收录（不改判）"))
    items.append(_item(f"课体：{zong}·{name}", f"{zong}/{ge}", jx1, w1,
                       "docs/07 §9.2 表 9-2；《六壬大全·课目》" + src1))

    # ---- 2 三传与日干五行关系 ----
    rels = [_rel(day_wx, w) for w in wxs]
    w2 = sum(REL_W[r] for r in rels)
    detail2 = "；".join(f"{t['传']}{t['支']}（{r}）" for t, r in zip(sc, rels))
    items.append(_item("三传与日干五行关系", detail2, _jx(w2), w2,
                       "docs/07 §9.3 表 9-3（生我吉、克我凶；我克为财）"))

    # ---- 3 三传格局 ----
    pats: list[tuple[str, int]] = []
    if len(set(wxs)) == 1:
        r0 = rels[0]
        key = {"生我": "全生我", "克我": "全克我", "我克": "全我克",
               "我生": "全我生", "比和": "全比和"}[r0]
        pats.append(({"全生我": "三传皆生扶日干", "全克我": "三传皆克日干（鬼）",
                      "全我克": "三传皆日干所克（财）", "全我生": "三传皆泄日干",
                      "全比和": "三传与日干全比和"}[key], PATTERN_W[key]))
    if _seq_relation(wxs, SHENG):
        pats.append(("三传递生", PATTERN_W["递生"]))
    if _seq_relation(wxs, KE):
        pats.append(("三传递克", PATTERN_W["递克"]))
    he = _ju_of(zhis, _SANHE)
    if he:
        pats.append((f"三合局（{he}）",
                     PATTERN_W["三合局克日"] if KE[he] == day_wx
                     else PATTERN_W["三合局"]))
    hui = _ju_of(zhis, _SANHUI)
    if hui:
        pats.append((f"三会局（{hui}）",
                     PATTERN_W["三会局克日"] if KE[hui] == day_wx
                     else PATTERN_W["三会局"]))
    w3 = sum(p[1] for p in pats)
    items.append(_item("三传格局", "、".join(p[0] for p in pats) or "无成局、无递生递克",
                       _jx(w3), w3, "docs/07 §9.4 表 9-4"))

    # ---- 4 三传所乘天将 ----
    tj_of = [tj_map.get(t["支"], t["天将"]) for t in sc]
    tjw = [TIANJIANG_W.get(x, (0, "平"))[0] for x in tj_of]
    w4 = sum(_half(x) for x in tjw)
    detail4 = "；".join(f"{t['传']}{t['支']}乘{x}" for t, x in zip(sc, tj_of))
    items.append(_item("天将（三传所乘，权重减半）", detail4, _jx(w4), w4,
                       "docs/07 §9.5 表 9-5（吉将/凶将）"))

    # ---- 5 天将临日干上神 / 日支上神 ----
    up_gan = kes[0]["上"] if kes else None
    up_zhi = kes[2]["上"] if len(kes) > 2 else None
    tj_gan = tj_map.get(up_gan, "")
    tj_zhi = tj_map.get(up_zhi, "")
    wgp = TIANJIANG_W.get(tj_gan, (0, "平"))[0]
    wzp = _half(TIANJIANG_W.get(tj_zhi, (0, "平"))[0])
    w5 = wgp + wzp
    note5 = ""
    if up_gan:
        uwx = WX_ZHI[up_gan]
        if wgp <= -6 and KE[uwx] == day_wx:
            w5 += SHENSHA_W["凶将临干克日"]
            note5 = "；凶将临干克日"
        elif wgp >= 5 and SHENG[uwx] == day_wx:
            w5 += SHENSHA_W["吉将临干生我"]
            note5 = "；吉将临干生我"
    items.append(_item("天将（干上神/支上神）",
                       f"日干上神{up_gan}乘{tj_gan}；日支上神{up_zhi}乘{tj_zhi}{note5}",
                       _jx(w5), w5, "docs/07 §9.5 表 9-5；组合项见表 9-6"))

    # ---- 6 吉神 ----
    aus: list[tuple[str, int]] = []
    if LU[day_gan] in zhis:
        aus.append((f"禄（{LU[day_gan]}）入传", SHENSHA_W["禄入传"]))
    if DE[day_gan] in zhis:
        aus.append((f"日德（{DE[day_gan]}）入传", SHENSHA_W["日德入传"]))
    yima = pan.get("驿马")
    if yima in zhis:
        aus.append((f"驿马（{yima}）入传", SHENSHA_W["驿马入传"]))
    if gui_zhi and (gui_zhi in zhis or (kes and kes[0]["上"] == gui_zhi)):
        aus.append((f"天乙贵人（{gui_zhi}）临干或入传",
                    SHENSHA_W["天乙临干或入传"]))
    w6 = sum(a[1] for a in aus)
    items.append(_item("吉神", "、".join(a[0] for a in aus) or "吉神未入课传",
                       _jx(w6), w6, "docs/07 §9.6 表 9-6；《六壬大全·德煞》"))

    # ---- 7 凶煞 ----
    bad: list[tuple[str, int]] = []
    kong = set(pan.get("旬空") or [])
    nkong = sum(1 for z in zhis if z in kong)
    if nkong:
        bad.append((f"三传空亡{nkong}位", SHENSHA_W["空亡一位"] * nkong))
    if nkong == 3:
        bad.append(("三传全空", SHENSHA_W["三传全空"]))
    yz = _nian_zhi(pan)
    if yz:
        po = ZHI[(_ZHI_POS[yz] + 6) % 12]
        if po in zhis:
            bad.append((f"岁破（{po}）入传", SHENSHA_W["岁破入传"]))
    mj = pan.get("月建")
    if isinstance(mj, str) and mj in _ZHI_POS:
        yuepo = ZHI[(_ZHI_POS[mj] + 6) % 12]
        if yuepo in zhis:
            bad.append((f"月破（{yuepo}）入传", SHENSHA_W["月破入传"]))
    w7 = sum(b[1] for b in bad)
    items.append(_item("凶煞", "、".join(b[0] for b in bad) or "未见空亡/岁破/月破入传",
                       _jx(w7), w7, "docs/07 §9.6 表 9-6"))

    # ---- 8 四课克贼 ----
    xz = sum(1 for k in kes if k.get("取用") == "下贼上")
    sk = sum(1 for k in kes if k.get("取用") == "上克下")
    w8 = SHENSHA_W["四课下贼上"] * min(xz, 3) + SHENSHA_W["四课上克下"] * min(sk, 3)
    items.append(_item("四课克贼", f"下贼上{xz}课、上克下{sk}课", _jx(w8), w8,
                       "docs/07 §9.7 表 9-8"))

    # ---- 9 贵人顺逆 ----
    w9 = SHENSHA_W["贵人顺行"] if shun else SHENSHA_W["贵人逆行"]
    items.append(_item("贵人顺逆",
                       f"{'昼' if is_day else '夜'}占，贵人在{gui_zhi}、临地盘{ZHI[gui_pos]}，"
                       f"{'顺行' if shun else '逆行'}",
                       _jx(w9), w9,
                       "docs/07 §9.5；⚠️待核实：贵顺贵逆的轻重各派不一"))

    total = _clamp(sum(i["权重"] for i in items))
    return {
        "术": "大六壬",
        "档位": band(total),
        "分值": total,
        "条目": items,
        "依据": (
            "docs/07-大六壬.md §9.2 表 9-2（课体倾向）、§9.3 表 9-3（三传—日干）、"
            "§9.4 表 9-4（三传格局）、§9.5 表 9-5（十二天将）、§9.6 表 9-6（神煞）、"
            "§9.7 表 9-8（四课克贼）、§9.8（五档阈值）；"
            "口诀原文：《六壬大全·课目》《六壬大全·德煞》"
        ),
        "口径": {
            "涉害法": opts["涉害法"],
            "贵人": opts["贵人"],
            "昼夜": opts["昼夜"],
            "阈值": "≥50 大吉；20–49 吉；−19–19 平；−49–−20 凶；≤−50 大凶",
            "分值": "Σ条目权重后 clamp 到 [−100, 100]",
            "天将来源": "本模块按 standard 昼夜重算" if recomputed else "liuren 盘内",
            "盘面回显": {
                "日干支": pan.get("日干支"),
                "月将": (pan.get("月将") or {}).get("名"),
                "时支": pan.get("时支"),
                "课体": f"{zong}/{ge}",
                "三传": "".join(zhis),
            },
        },
        "说明": DISCLAIMER,
    }
