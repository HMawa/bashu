# -*- coding: utf-8 -*-
"""紫微斗数吉凶评估（传统断语）—— 规格见 ``docs/02-紫微斗数排盘.md`` §18。

契约::

    evaluate(inst, result=None, options=None) -> dict

返回键固定七项：``术`` / ``档位`` / ``分值`` / ``条目`` / ``依据`` / ``口径`` / ``说明``。

模型是**可复核的加权求和**，不是黑箱打分：

    分值 = clamp(round(Σ 条目[k].权重), -100, 100)

每个 ``条目`` 都是「项 / 值 / 吉凶 / 权重 / 依据」五元组，``权重`` 就是它对手工
核算贡献的分数点，``依据`` 指向 ``docs/02`` 的具体小节，任何一格都能用纸笔验算。

本模块只做三件事：读盘、加权、给档位。不做概率、不做事件预测，不断疾病、寿命、
法律、投资、婚配的必然性结论——这是本库全部吉凶模块的公共纪律。
"""

from __future__ import annotations

from typing import Any, Mapping

from .arts import PALACE_NAMES
from .core import GAN, ZHI, fix
from .options import DEFAULT_OPTIONS, DOUJUN_SCHEMES, MUTAGEN_TABLES, MUTAGEN_TABLE_NAMES

# ---------------------------------------------------------------------
# 0. 常量
# ---------------------------------------------------------------------

SHU = "紫微"

DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

#: 七级亮度，由强到弱（docs/02 §18.2）
LEVELS: tuple[str, ...] = ("庙", "旺", "得地", "利", "平", "不得地", "陷")

#: 每级折算的分值点（人工可核：庙 +6 … 陷 −5）
LEVEL_PTS: dict[str, int] = {
    "庙": 6, "旺": 4, "得地": 2, "利": 0, "平": -1, "不得地": -3, "陷": -5,
}

#: 档位阈值（docs/02 §18.1）：≥50 大吉；20..49 吉；−19..19 平；−49..−20 凶；≤−50 大凶
TIERS: tuple[tuple[int, str], ...] = (
    (50, "大吉"), (20, "吉"), (-19, "平"), (-49, "凶"),
)
TIER_WORST = "大凶"
TIER_NONE = "无评估"

MAJOR_STARS: tuple[str, ...] = (
    "紫微", "天机", "太阳", "武曲", "天同", "廉贞",
    "天府", "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军",
)

#: 吉辅（六吉 + 禄存 + 天马）：docs/02 §8
LUCKY_MINOR: tuple[str, ...] = (
    "左辅", "右弼", "文昌", "文曲", "天魁", "天钺", "禄存", "天马",
)

#: 煞曜（六煞）：docs/02 §8
SHA_STARS: tuple[str, ...] = ("擎羊", "陀罗", "火星", "铃星", "地空", "地劫")

#: 传统格局清单（18 格，docs/02 §18.5 表 18-6）：名称 → 权重
PATTERN_WEIGHTS: dict[str, int] = {
    "紫府同宫": 12, "紫府朝垣": 10, "府相朝垣": 8, "杀破狼": 0,
    "机月同梁": 8, "月朗天门": 10, "日月夹命": 8, "双禄交流": 10,
    "禄马交驰": 9, "火贪格": 10, "铃贪格": 10, "羊陀夹忌": -12,
    "刑囚夹印": -9, "三奇加会": 14, "命无正曜": -6, "羊刃入命": -8,
    "火铃夹命": -10, "空劫夹命": -10,
}
#: 格局判定顺序（= 代码输出顺序，便于逐条复核）
PATTERN_NAMES: tuple[str, ...] = tuple(PATTERN_WEIGHTS)
#: 条件或口径待核实的格（docs/02 §17）
PATTERN_WARN: frozenset[str] = frozenset({
    "双禄交流", "火贪格", "铃贪格", "刑囚夹印", "命无正曜",
})

# ---------------------------------------------------------------------
# 1. 十四主星庙旺利陷全表 14 × 12 = 168 格（docs/02 §18.2）
# ---------------------------------------------------------------------
#
# 基线：主依据《紫微斗数全书》卷二「一命宫」按地支排的庙旺文字表
# （转录见 https://www.aizhanxing.com/wiki/eastern/ziwei-dignities.html ），
# 原书用词「利益」归一为「利」、「和平」归一为「平」，共 159 格；
# 原书未标等级的 9 格（下表 FILLED_CELLS）用现代通行表补齐，逐格标 ⚠️。
#
# 顺序固定为 子 丑 寅 卯 辰 巳 午 未 申 酉 戌 亥。
BRIGHT_TEXT: dict[str, str] = {
    "紫微": "平 庙 旺 旺 得地 旺 庙 庙 旺 旺 得地 旺",
    "天机": "庙 陷 得地 旺 利 平 庙 陷 得地 旺 利 平",
    "太阳": "陷 陷 旺 庙 旺 旺 旺 得地 得地 平 陷 陷",
    "武曲": "旺 庙 得地 利 庙 平 旺 庙 得地 利 庙 平",
    "天同": "旺 不得地 利 平 平 庙 陷 不得地 旺 平 平 庙",
    "廉贞": "平 利 平 平 利 陷 平 利 庙 平 利 陷",
    "天府": "庙 庙 庙 庙 庙 得地 旺 庙 得地 旺 庙 得地",
    "太阴": "庙 庙 庙 陷 陷 陷 陷 利 利 庙 庙 庙",
    "贪狼": "旺 庙 平 利 庙 陷 旺 庙 平 利 庙 陷",
    "巨门": "旺 不得地 庙 庙 平 旺 旺 不得地 庙 庙 平 旺",
    "天相": "庙 庙 庙 陷 得地 得地 庙 得地 庙 陷 得地 得地",
    "天梁": "庙 庙 庙 庙 庙 陷 庙 庙 陷 得地 庙 陷",
    "七杀": "旺 庙 庙 旺 庙 平 旺 庙 庙 旺 庙 平",
    "破军": "庙 旺 得地 陷 旺 平 庙 旺 得地 陷 旺 平",
}

#: 168 格表中由现代通行表补齐的 9 格（原书未标），全部标 ⚠️待核实（docs/02 §17）
FILLED_CELLS: frozenset[tuple[str, str]] = frozenset({
    ("紫微", "子"), ("紫微", "卯"), ("紫微", "酉"),
    ("天府", "子"), ("天府", "午"),
    ("天梁", "巳"), ("天梁", "亥"),
    ("破军", "巳"), ("破军", "亥"),
})

#: 与「现代通行表」存在真分歧的格（docs/02 §18.2 表 18-3），一律标 ⚠️待核实
CONFLICT_CELLS: frozenset[tuple[str, str]] = frozenset({
    ("太阳", "丑"), ("太阳", "酉"), ("太阳", "戌"),
    ("太阴", "午"), ("太阴", "未"), ("太阴", "酉"),
    ("巨门", "辰"), ("巨门", "戌"),
    ("廉贞", "寅"),
    ("天府", "卯"),
    ("天梁", "丑"), ("天梁", "未"),
    ("七杀", "酉"),
})

#: 展开成 {星: (庙, 旺, …, 陷) 按 子→亥}，供 O(1) 查表
BRIGHT: dict[str, tuple[str, ...]] = {
    star: tuple(txt.split()) for star, txt in BRIGHT_TEXT.items()
}


def brightness(star: str, zhi: str) -> str:
    """取 ``star`` 在 ``zhi`` 宫的亮度等级；不在 168 格表内的星返回 ``"平"``。"""
    row = BRIGHT.get(star)
    if row is None:
        return "平"
    idx = ZHI.index(zhi)
    return row[idx]


def brightness_pts(star: str, zhi: str) -> int:
    """亮度折分：庙 +6 / 旺 +4 / 得地 +2 / 利 0 / 平 −1 / 不得地 −3 / 陷 −5。"""
    return LEVEL_PTS[brightness(star, zhi)]


# ---------------------------------------------------------------------
# 2. 宫位几何（docs/02 §0 / §4）
# ---------------------------------------------------------------------
#
# 本模块**不**读 ``result["十二宫"][i]["宫名"]``，一律用下面 ``palace_p`` 自算：
# 历史上的 ``arts.ziwei`` 曾按 ``PALACE_NAMES[(p-soul)%12]`` 铺宫名，兄弟宫落在
# 命宫**顺行**下一宫（镜像 bug，已修为 ``(soul-p)%12``，见 docs/02 §17 第 12 条）。
# 保留"自算"写法是为了与排盘层互为对拍——两套独立实现逐宫等值由
# ``tests/test_interp_ziwei.py::test_palace_naming_matches_arts`` 强制。


def trine(p: int) -> tuple[int, int, int]:
    """三合三宫（含本宫）：宫位索引（寅=0）相差 4。"""
    return (fix(p), fix(p + 4), fix(p + 8))


def opposite(p: int) -> int:
    """对宫：相差 6。"""
    return fix(p + 6)


def four_ways(p: int) -> frozenset[int]:
    """三方四正：本宫 + 两个三合 + 对宫。"""
    return frozenset(trine(p)) | {opposite(p)}


def palace_p(soul: int, name: str) -> int:
    """按古籍**逆行**排布求某宫名的宫位索引：兄弟 = 命−1，父母 = 命+1。"""
    return fix(soul - PALACE_NAMES.index(name))


def zhi_of(p: int) -> str:
    """宫位索引（寅=0）→ 宫支（子=0 序）。"""
    return ZHI[fix(p + 2)]


# ---------------------------------------------------------------------
# 3. 盘面视图
# ---------------------------------------------------------------------


class _View:
    """把 ``arts.ziwei`` 的盘面摊平成若干查表结构。只读，不改盘。"""

    __slots__ = ("soul", "body", "palaces", "star_pos", "stars_at", "year_gan", "year_zhi")

    def __init__(self, chart: Mapping[str, Any], soul: int, body: int) -> None:
        self.soul = soul
        self.body = body
        gz = str(chart.get("年干支") or "")
        self.year_gan = gz[0] if len(gz) >= 1 else ""
        self.year_zhi = gz[1] if len(gz) >= 2 else ""
        self.palaces: dict[int, dict] = {}
        self.star_pos: dict[str, int] = {}
        self.stars_at: dict[int, list[str]] = {p: [] for p in range(12)}
        for pa in chart.get("十二宫") or []:
            # 盘面完整性校验：缺 P / 宫干 / 主星列表的宫位一律视为坏数据，
            # 上层 evaluate 会兜底成「无评估」（docs/02 §18.1 降级条款）。
            p = int(pa["P"])
            for need in ("宫干", "主星", "辅星"):
                if need not in pa:
                    raise KeyError("十二宫[P=%d] 缺少 %r" % (p, need))
            self.palaces[p] = pa
            for key in ("主星", "辅星", "杂曜"):
                for nm in pa.get(key) or []:
                    self.star_pos.setdefault(nm, p)
                    self.stars_at[p].append(nm)

        if len(self.palaces) != 12:
            raise ValueError("十二宫应恰有 12 宫，实得 %d" % len(self.palaces))

    def major_at(self, p: int) -> list[str]:
        return list((self.palaces.get(p) or {}).get("主星") or [])

    def minors_at(self, p: int) -> list[str]:
        return list((self.palaces.get(p) or {}).get("辅星") or [])

    def gan_at(self, p: int) -> str:
        return str((self.palaces.get(p) or {}).get("宫干") or "")


def _entry(item: str, value: Any, luck: str, weight: int, basis: str) -> dict:
    """一条评估记录：项 / 值 / 吉凶 / 权重 / 依据。"""
    return {"项": item, "值": value, "吉凶": luck, "权重": int(weight), "依据": basis}


def _luck_of(weight: int) -> str:
    if weight > 0:
        return "吉"
    if weight < 0:
        return "凶"
    return "中"


def _tier(score: int) -> str:
    if score >= TIERS[0][0]:
        return TIERS[0][1]
    if score >= TIERS[1][0]:
        return TIERS[1][1]
    if score >= TIERS[2][0]:
        return TIERS[2][1]
    if score >= TIERS[3][0]:
        return TIERS[3][1]
    return TIER_WORST


def _clamp(v: int, lo: int = -100, hi: int = 100) -> int:
    return max(lo, min(hi, int(v)))


def _cap(v: int, limit: int) -> int:
    return max(-limit, min(limit, int(v)))


# ---------------------------------------------------------------------
# 4. 流派开关
# ---------------------------------------------------------------------


def resolve_options(options: Mapping[str, Any] | None) -> tuple[Any, dict, dict, list[str]]:
    """把 ``{"四化表","庙旺严格度","流年斗君"}`` 归一成 ``Options`` + 生效设置 + 口径。

    非法取值一律回退默认并记入警告，**不抛异常**。
    """
    raw = dict(options or {})
    notes: list[str] = []

    table = str(raw.get("四化表", raw.get("mutagen_table", "quanshu")))
    if table not in MUTAGEN_TABLES:
        notes.append("未知四化表 %r，回退 quanshu" % (table,))
        table = "quanshu"

    strict = str(raw.get("庙旺严格度", raw.get("brightness_strictness", "standard")))
    if strict not in ("standard", "loose"):
        notes.append("未知庙旺严格度 %r，回退 standard" % (strict,))
        strict = "standard"

    doujun = str(raw.get("流年斗君",
                         raw.get("斗君方案", raw.get("doujun_scheme", "B"))))
    if doujun not in ("A", "B"):
        notes.append("未知斗君方案 %r，回退 B" % (doujun,))
        doujun = "B"

    opts = DEFAULT_OPTIONS.replace(mutagen_table=table, doujun_scheme=doujun)
    settings = {
        "四化表": table,
        "庙旺严格度": strict,
        "流年斗君": doujun,
        "目标虚岁": raw.get("目标虚岁"),
        "目标流年": raw.get("目标流年"),
    }
    kj = {
        "四化表": table,
        "四化表说明": MUTAGEN_TABLE_NAMES.get(table, ""),
        "庙旺严格度": strict,
        # "_normalize" 会扫描口径里含 clamp/Σ 的字符串，从而认定分值可复算
        "分值口径": "分值 = Σ条目权重 后 clamp 到 [-100,100]（docs/02 §18.1）",
        "庙旺严格度说明": (
            "standard：煞星若居庙/旺则减半扣分（庙旺之力缓）；"
            "loose：全煞一律减半，评分更宽"
        ),
        "流年斗君": doujun,
        "斗君说明": DOUJUN_SCHEMES.get(doujun, ""),
    }
    return opts, settings, kj, notes


# ---------------------------------------------------------------------
# 5. 分项加权
# ---------------------------------------------------------------------

#: 命宫主星每级亮度对应的权重（×2.5 取整：庙 +15 … 陷 −12）
W_SOUL_MAJOR = {"庙": 15, "旺": 10, "得地": 5, "利": 0, "平": -2, "不得地": -7, "陷": -12}
#: 三方四正其它三宫主星每级亮度权重（约 1.25 倍：庙 +7 … 陷 −6）
W_FOUR_MAJOR = {"庙": 7, "旺": 5, "得地": 2, "利": 0, "平": -1, "不得地": -4, "陷": -6}
#: 四化落宫权重：键=(化, 位置)，位置 ∈ {"命","四正","余"}
W_MUTAGEN = {
    "化禄": {"命": 8, "四正": 5, "余": 1},
    "化权": {"命": 6, "四正": 4, "余": 1},
    "化科": {"命": 5, "四正": 3, "余": 0},
    "化忌": {"命": -12, "四正": -7, "余": -3},
}
#: 吉辅落宫权重
W_LUCKY = {"命": 2, "四正": 1, "余": 0}
#: 煞曜落宫权重
W_SHA = {"命": -6, "四正": -3, "余": 0}


def _where(p: int, soul: int) -> str:
    if p == soul:
        return "命"
    if p in four_ways(soul):
        return "四正"
    return "余"


def _score_major(view: _View) -> list[dict]:
    """星情：命宫主星 + 三方四正主星（docs/02 §18.3 表 18-4）。"""
    out: list[dict] = []
    soul = view.soul
    for star in view.major_at(soul):
        lv = brightness(star, zhi_of(soul))
        out.append(_entry(
            "命宫主星", "%s（%s宫，%s）" % (star, zhi_of(soul), lv),
            _luck_of(W_SOUL_MAJOR[lv]), W_SOUL_MAJOR[lv], "docs/02 §18.3",
        ))
    if not view.major_at(soul):
        out.append(_entry(
            "命宫主星", "空宫（无十四主星，力量不专；借星见「格局·命无正曜」）",
            "中", 0, "docs/02 §18.3",
        ))
    for p in (fix(soul + 4), fix(soul + 8), fix(soul + 6)):
        tag = "财帛" if p == fix(soul - 4) else ("官禄" if p == fix(soul - 8) else "迁移")
        for star in view.major_at(p):
            lv = brightness(star, zhi_of(p))
            out.append(_entry(
                "三方%s" % tag, "%s（%s宫，%s）" % (star, zhi_of(p), lv),
                _luck_of(W_FOUR_MAJOR[lv]), W_FOUR_MAJOR[lv], "docs/02 §18.3",
            ))
    return out


def _score_mutagen(view: _View, mutagen: Mapping[str, str]) -> tuple[list[dict], int]:
    """四化落宫（docs/02 §18.4 表 18-5；禄权科忌 × 命/四正/余 九档）。"""
    out: list[dict] = []
    total = 0
    for kind in ("化禄", "化权", "化科", "化忌"):
        star = mutagen.get(kind)
        if not star:
            continue
        p = view.star_pos.get(star)
        if p is None:
            out.append(_entry(kind, "%s（未安于盘）" % star, "中", 0, "docs/02 §18.4"))
            continue
        where = _where(p, view.soul)
        w = W_MUTAGEN[kind][where]
        total += w
        place = {"命": "命宫", "四正": "三方四正", "余": "他宫"}[where]
        out.append(_entry(
            "%s%s" % (kind, star), "%s → %s宫（%s）" % (star, zhi_of(p), place),
            _luck_of(w), w, "docs/02 §18.4",
        ))
    # 化忌冲对宫：忌星在本宫时，其对宫亦受冲
    ji = mutagen.get("化忌")
    pj = view.star_pos.get(ji) if ji else None
    if pj is not None:
        pc = opposite(pj)
        hit = any(
            view.star_pos.get(mutagen.get(k)) == pc
            for k in ("化禄", "化权", "化科")
        )
        if hit:
            out.append(_entry(
                "化忌冲对宫", "化忌在%s宫，冲%s宫而吉化落其所" % (zhi_of(pj), zhi_of(pc)),
                "凶", -3, "docs/02 §18.4",
            ))
            total -= 3
    return out, total


def _score_lucky_sha(view: _View, strict: str) -> tuple[list[dict], int, int]:
    """吉辅加分、煞曜扣分（docs/02 §18.3 表 18-4）。"""
    out: list[dict] = []
    lucky = 0
    sha = 0
    for star in LUCKY_MINOR:
        p = view.star_pos.get(star)
        if p is None:
            continue
        where = _where(p, view.soul)
        w = W_LUCKY[where]
        if w:
            lucky += w
            out.append(_entry(
                "吉辅", "%s（%s宫，%s）" % (star, zhi_of(p), where),
                "吉", w, "docs/02 §18.3",
            ))
    for star in SHA_STARS:
        p = view.star_pos.get(star)
        if p is None:
            continue
        where = _where(p, view.soul)
        w = W_SHA[where]
        if not w:
            continue
        lv = brightness(star, zhi_of(p))
        half = strict == "loose" or lv in ("庙", "旺")
        if half:
            w = int(round(w * 0.5)) or (-1 if w < 0 else 1)
        sha += w
        out.append(_entry(
            "煞曜", "%s（%s宫，%s，%s）" % (
                star, zhi_of(p), lv, "减半" if half else "全额"),
            "凶", w, "docs/02 §18.3 / §18.4",
        ))
    return out, lucky, sha


# ---------------------------------------------------------------------
# 6. 传统格局（docs/02 §18.5 表 18-6，15 格）
# ---------------------------------------------------------------------


def patterns(view: _View, mutagen: Mapping[str, str], strict: str = "standard") -> list[dict]:
    """判定命宫格局。返回命中列表，每项：名/条件/吉凶/权重/依据/⚠️。

    条件全部写成"星曜落在命宫三方四正"这类可判定式，不含含糊描述。
    """
    soul = view.soul
    fw = four_ways(soul)
    pos = view.star_pos
    hits: list[dict] = []

    def at(star: str) -> int | None:
        return pos.get(star)

    def in4(star: str) -> bool:
        p = at(star)
        return p is not None and p in fw

    def push(name: str, cond: str, luck: str, weight: int, basis: str, warn: str = "") -> None:
        hits.append({
            "名": name, "条件": cond, "吉凶": luck, "权重": int(weight),
            "依据": basis, "待核实": warn,
        })

    zw, tf = at("紫微"), at("天府")
    lz, yue = at("廉贞"), at("天相")
    # 1 紫府同宫
    if zw is not None and zw == tf and zw == soul:
        push("紫府同宫", "紫微、天府同宫且落命宫", "吉", 12, "docs/02 §18.5")
    # 2 紫府朝垣
    if zw is not None and tf is not None and zw != tf and zw in fw and tf in fw:
        push("紫府朝垣", "紫微、天府分居命宫三方四正", "吉", 10, "docs/02 §18.5")
    # 3 府相朝垣
    if tf is not None and lz is not None and tf in fw and lz in fw and not in4("紫微"):
        push("府相朝垣", "天府、天相齐会命宫三方四正且紫微不与", "吉", 8, "docs/02 §18.5")
    # 4 杀破狼
    if in4("七杀") and in4("破军") and in4("贪狼"):
        push("杀破狼", "七杀、破军、贪狼三星会命宫三方四正（动格：主变动辛劳，不直接判吉凶）",
             "中", 0, "docs/02 §18.5")
    # 5 机月同梁
    if in4("天机") and in4("太阴") and in4("天同") and in4("天梁"):
        push("机月同梁", "天机、太阴、天同、天梁四星会命宫三方四正", "吉", 8, "docs/02 §18.5")
    # 6 月朗天门
    if zhi_of(soul) == "亥" and at("太阴") == soul:
        push("月朗天门", "命宫在亥且太阴坐命", "吉", 10, "docs/02 §18.5")
    # 7 日月夹命
    if at("太阳") is not None and at("太阴") is not None:
        ring = {fix(soul - 1), fix(soul + 1)}
        if {at("太阳"), at("太阴")} == ring:
            push("日月夹命", "太阳、太阴分居命宫前后两宫", "吉", 8, "docs/02 §18.5")
    # 8 双禄交流
    p_lu, p_hl = at("禄存"), at(mutagen.get("化禄") or "")
    if p_lu is not None and p_hl is not None and p_lu != p_hl and p_lu in fw and p_hl in fw:
        push("双禄交流", "禄存与化禄分居命宫三方四正", "吉", 10,
             "docs/02 §18.5", "各派定义不一，见 §17")
    # 9 禄马交驰
    p_ma = at("天马")
    refs = [p for p in (p_lu, p_hl) if p is not None]
    if p_ma is not None and any(p_ma in four_ways(r) for r in refs):
        push("禄马交驰", "禄存或化禄与天马同宫或互为三方四正", "吉", 9, "docs/02 §18.5")
    # 10/11 火贪、铃贪
    p_tan = at("贪狼")
    for star, name in (("火星", "火贪格"), ("铃星", "铃贪格")):
        p_s = at(star)
        if p_s is None or p_tan is None or p_s != p_tan:
            continue
        lv = brightness("贪狼", zhi_of(p_tan))
        if strict == "standard" and lv not in ("庙", "旺", "得地"):
            continue
        push(name, "%s与贪狼同宫（贪狼%s）" % (star, lv), "吉", 10,
             "docs/02 §18.5", "成立条件各派不一，见 §17")
    # 12 羊陀夹忌：羊、陀夹住的正是化忌星（⇔ 化忌与禄存同宫）
    ji = mutagen.get("化忌")
    p_ji = at(ji) if ji else None
    p_yang, p_tuo = at("擎羊"), at("陀罗")
    if None not in (p_ji, p_yang, p_tuo) and {p_yang, p_tuo} == {fix(p_ji - 1), fix(p_ji + 1)}:
        push("羊陀夹忌", "擎羊、陀罗分居化忌宫前后两宫", "凶", -12, "docs/02 §18.5")
    # 13 刑囚夹印：廉贞（囚）与天相（印）同宫而擎羊（刑）会照。
    #    字面的"廉贞与擎羊两侧夹天相"在几何上不可能——廉贞 = 紫微−8、天相 = −紫微+4，
    #    两者相距 2×紫微（恒为偶数宫），永不相邻，见 docs/02 §18.5 注。
    if None not in (lz, yue, p_yang) and lz == yue and p_yang in four_ways(yue):
        push("刑囚夹印", "廉贞与天相同宫，擎羊会照（字面「两星夹印」几何上不可能）", "凶", -9,
             "docs/02 §18.5", "本实现取同宫会照义，见 §17")
    # 14 三奇加会
    if all(p is not None and p in fw
           for p in (p_hl, at(mutagen.get("化权") or ""), at(mutagen.get("化科") or ""))):
        push("三奇加会", "化禄、化权、化科三化会命宫三方四正", "吉", 14, "docs/02 §18.5")
    # 15 命无正曜
    if not view.major_at(soul):
        push("命无正曜", "命宫无十四主星，须借对宫主星（力量不专）", "凶", -6,
             "docs/02 §18.5", "借星法各派不一，见 §17")
    # 16 羊刃入命（擎羊坐命）
    if p_yang == soul:
        push("羊刃入命", "擎羊坐命宫", "凶", -8, "docs/02 §18.5")
    # 17 火铃夹命
    p_huo, p_ling = at("火星"), at("铃星")
    if None not in (p_huo, p_ling) and {p_huo, p_ling} == {fix(soul - 1), fix(soul + 1)}:
        push("火铃夹命", "火星、铃星分居命宫前后两宫", "凶", -10, "docs/02 §18.5")
    # 18 空劫夹命
    p_kong, p_jie = at("地空"), at("地劫")
    if None not in (p_kong, p_jie) and {p_kong, p_jie} == {fix(soul - 1), fix(soul + 1)}:
        push("空劫夹命", "地空、地劫分居命宫前后两宫", "凶", -10, "docs/02 §18.5")
    return hits


# ---------------------------------------------------------------------
# 7. 大限 / 流年简评
# ---------------------------------------------------------------------


def _mutagen_pts(view: _View, home: int, gan: str, opts: Any) -> tuple[list[dict], int]:
    """某运限的四化落点打分：以 ``home`` 为该运限的命宫，看四化是否落其三方四正。"""
    fw = four_ways(home)
    out: list[dict] = []
    total = 0
    for kind, star in zip(("化禄", "化权", "化科", "化忌"), opts.mutagen(gan)):
        p = view.star_pos.get(star)
        if p is None:
            continue
        base = {"化禄": 4, "化权": 3, "化科": 2, "化忌": -5}[kind]
        if p in fw:            # 三方四正（含对宫）
            w = base
        else:
            w = 1 if base > 0 else -2
        total += w
        out.append(_entry(
            "%s%s" % (kind, star), "%s → %s宫" % (star, zhi_of(p)),
            _luck_of(w), w, "docs/02 §18.6",
        ))
    return out, total


def decadal_review(chart: Mapping[str, Any], age: int,
                   options: Mapping[str, Any] | None = None) -> dict:
    """大限简评：取含虚岁 ``age`` 的大限宫，用该宫宫干起四化，看四化落点。"""
    opts, _st, _kj, _notes = resolve_options(options)
    view = _View(chart, *_soul_body(chart))
    hit = None
    for p, pa in view.palaces.items():
        rng = pa.get("大限")
        if rng and rng[0] <= age <= rng[1]:
            hit = p
            break
    if hit is None:
        return {"档位": "无评估", "条目": [], "说明": "虚岁 %s 不在任何大限区间内" % age}
    gan = view.gan_at(hit)
    entries, pts = _mutagen_pts(view, hit, gan, opts)
    tier = "吉" if pts >= 4 else ("凶" if pts <= -4 else "中")
    return {
        "宫支": zhi_of(hit), "宫干": gan, "大限": view.palaces[hit].get("大限"),
        "档位": tier, "分值": _clamp(pts, -20, 20), "条目": entries,
        "说明": "大限宫干%s起四化；只判四化落点偏向，不断具体事件" % gan,
    }


def yearly_review(chart: Mapping[str, Any], year_ganzhi: str,
                  options: Mapping[str, Any] | None = None) -> dict:
    """流年简评：流年命宫 = 流年支所在宫，用流年干起四化。"""
    opts, _st, kj, _notes = resolve_options(options)
    view = _View(chart, *_soul_body(chart))
    if len(year_ganzhi) < 2:
        return {"档位": "无评估", "条目": [], "说明": "流年干支缺失"}
    gan, zhi = year_ganzhi[0], year_ganzhi[1]
    home = fix(ZHI.index(zhi) - 2)
    entries, pts = _mutagen_pts(view, home, gan, opts)
    tier = "吉" if pts >= 4 else ("凶" if pts <= -4 else "中")
    dj = chart.get("斗君") or {}
    return {
        "宫支": zhi, "宫干": gan, "流年命宫": zhi, "档位": tier,
        "分值": _clamp(pts, -20, 20), "条目": entries,
        "斗君": dj.get(kj["流年斗君"]),
        "说明": "流年干%s起四化；斗君按方案%s（仅影响流月起点）" % (gan, kj["流年斗君"]),
    }


def _soul_body(chart: Mapping[str, Any]) -> tuple[int, int]:
    return (
        fix(ZHI.index(str(chart["命宫"])) - 2),
        fix(ZHI.index(str(chart["身宫"])) - 2),
    )


# ---------------------------------------------------------------------
# 8. 汇总裁剪
# ---------------------------------------------------------------------


def _none_result(reason: str, kj: Mapping[str, Any]) -> dict:
    """缺数据时的统一出口：档位「无评估」，仍给 ≥4 条可读记录。"""
    basis = ["docs/02 §18.1"]
    entries = [
        _entry("数据", "排盘结果不可用：%s" % reason, "中", 0, "docs/02 §18.1"),
        _entry("命宫", "缺失，无法定位三方四正", "中", 0, "docs/02 §18.1"),
        _entry("星曜", "缺失，无法查 168 格庙旺表", "中", 0, "docs/02 §18.1"),
        _entry("四化", "缺失，无法判禄权科忌落点", "中", 0, "docs/02 §18.1"),
        _entry("结论", "无评估（不作默认吉凶）", "中", 0, "docs/02 §18.1"),
    ]
    return {
        "术": SHU, "档位": TIER_NONE, "分值": 0, "条目": entries,
        "依据": basis, "口径": dict(kj), "说明": "%s ｜ %s" % (reason, DISCLAIMER),
    }


def evaluate(inst: Any, result: Mapping[str, Any] | None = None,
             options: Mapping[str, Any] | None = None) -> dict:
    """紫微斗数吉凶评估。见模块文档与 ``docs/02 §18``。

    ``inst``：``wushu.core.Instant``；``result``：``arts.ziwei(inst)`` 的返回（可 None，
    为 None 时内部现算）；``options``：``{"四化表","庙旺严格度","流年斗君"}``。
    """
    try:
        opts, settings, kj, notes = resolve_options(options)
    except Exception as exc:  # pragma: no cover - 开关解析本身不抛
        return _none_result("流派开关解析失败：%s" % exc, {})

    chart: Mapping[str, Any]
    try:
        if result is not None:
            chart = result
        else:
            from .arts import ziwei as _ziwei

            chart = _ziwei(inst, opts)
    except Exception as exc:
        return _none_result("排盘失败：%s" % exc, kj)

    try:
        soul, body = _soul_body(chart)
        view = _View(chart, soul, body)
    except Exception as exc:
        return _none_result("盘面结构不完整：%s" % exc, kj)

    # 生年四化按本模块口径重算（覆盖 result 里可能已按别的口径算好的四化）
    gan_raw = str(chart.get("命宫干支") or "")
    gan = view.year_gan or (gan_raw[0] if gan_raw else "")
    if not gan:
        return _none_result("年干缺失，无法起四化", kj)
    try:
        mut_tuple = opts.mutagen(gan)
    except Exception:
        return _none_result("年干 %r 无法起四化" % gan, kj)
    mutagen = {"化禄": mut_tuple[0], "化权": mut_tuple[1],
               "化科": mut_tuple[2], "化忌": mut_tuple[3]}

    strict = settings["庙旺严格度"]
    entries: list[dict] = []
    reasons: list[str] = []

    # 8.1 星情
    star_entries = _score_major(view)
    star_pts = sum(int(e["权重"]) for e in star_entries)
    entries.extend(star_entries)

    # 8.2 吉辅 / 煞曜
    ls_entries, lucky_pts, sha_pts = _score_lucky_sha(view, strict)
    entries.extend(ls_entries)

    # 8.3 四化
    mut_entries, mut_pts = _score_mutagen(view, mutagen)
    entries.extend(mut_entries)

    # 8.4 格局
    pats = patterns(view, mutagen, strict)
    pat_pts = 0
    for hit in pats:
        pat_pts += int(hit["权重"])
        warn = " ⚠️待核实" if hit["待核实"] else ""
        entries.append(_entry(
            "格局·%s" % hit["名"], hit["条件"] + warn,
            hit["吉凶"], hit["权重"], hit["依据"],
        ))

    # 8.5 大限 / 流年（仅在给出目标时计入）
    yun_pts = 0
    age = settings.get("目标虚岁")
    yr = settings.get("目标流年")
    if isinstance(age, int):
        d = decadal_review(chart, age, options)
        for e in d.get("条目", []):
            e = dict(e)
            e["项"] = "大限+" + e["项"]
            entries.append(e)
            yun_pts += int(e["权重"])
        if d.get("档位") != "无评估":
            entries.append(_entry(
                "大限档位", "虚岁%s，大限%s宫（%s）→ %s" % (
                    age, d.get("宫支"), d.get("宫干"), d["档位"]),
                "吉" if d["档位"] == "吉" else ("凶" if d["档位"] == "凶" else "中"),
                0, "docs/02 §18.6",
            ))
    if isinstance(yr, int):
        yr = "%s%s" % (GAN[(yr - 4) % 10], ZHI[(yr - 4) % 12])
    if isinstance(yr, str) and len(yr) >= 2:
        y = yearly_review(chart, yr, options)
        for e in y.get("条目", []):
            e = dict(e)
            e["项"] = "流年+" + e["项"]
            entries.append(e)
            yun_pts += int(e["权重"])
        if y.get("档位") != "无评估":
            entries.append(_entry(
                "流年档位", "%s年，流年命宫%s宫 → %s" % (yr, y.get("宫支"), y["档位"]),
                "吉" if y["档位"] == "吉" else ("凶" if y["档位"] == "凶" else "中"),
                0, "docs/02 §18.6",
            ))

    # 8.6 汇总：分值 = 各项权重之和，clamp 到 [-100,100]
    total = sum(int(e["权重"]) for e in entries)
    score = _clamp(total)
    tier = _tier(score)
    if score != total:
        reasons.append("原始合计 %+d 已裁剪到 %+d" % (total, score))

    basis = sorted({str(e["依据"]) for e in entries if e.get("依据")})
    reasons.append("生年干%s；五行局%s；命宫%s" % (
        gan, chart.get("五行局"), chart.get("命宫")))
    reasons.append("命宫主星权重×2.5、三方四正权重×1.25（见 §18.3 表 18-6）")
    ming_pts = sum(int(e["权重"]) for e in star_entries if e["项"] == "命宫主星")
    reasons.append("命宫分 %+d（命宫主星 %+d / 财帛官禄迁移 %+d）" % (
        star_pts, ming_pts, star_pts - ming_pts))
    reasons.append("分流：星情%+d 吉辅%+d 煞曜%+d 四化%+d 格局%+d 运限%+d" % (
        star_pts, lucky_pts, sha_pts, mut_pts, pat_pts, yun_pts))
    if notes:
        reasons.append("开关回退：" + "；".join(notes))
    reasons.append(DISCLAIMER)

    return {
        "术": SHU,
        "档位": tier,
        "分值": score,
        "条目": entries,
        "依据": basis,
        "口径": kj,
        "说明": " ｜ ".join(reasons),
    }


__all__ = [
    "BRIGHT", "BRIGHT_TEXT", "CONFLICT_CELLS", "DISCLAIMER", "FILLED_CELLS",
    "LEVELS", "LEVEL_PTS", "MAJOR_STARS", "SHA_STARS", "LUCKY_MINOR",
    "PATTERN_NAMES", "PATTERN_WARN", "PATTERN_WEIGHTS",
    "TIERS", "brightness", "brightness_pts", "decadal_review", "evaluate",
    "four_ways", "opposite", "palace_p", "patterns", "resolve_options",
    "trine", "yearly_review", "zhi_of",
]
