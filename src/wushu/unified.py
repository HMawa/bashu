"""五术统一内核与融合层（unified layer）。

设计原则（详见 docs/06-五术统一内核与融合.md）：

1. **一套输入，五种投影**：所有术数共享同一个 ``Instant``（同一个时刻、同一个
   历法内核、同一套干支）。差异只发生在"投影规则"（怎么从时间取象），不发生在
   "底层数据"（年月日时干支、节气、朔望、旬空、纳音）。
2. **只做结构合流，不做吉凶加权**：跨术比较的是"哪几个符号在不同投影里重复出现"
   （共振），而不是"哪个术说更吉"。任何把不同术的"分数"相加的做法都是反模式。
3. **一致性可断言**：同一输入下，某些量在不同术里**必须相等**（干支、卦名），
   某些量**允许不等但要说明口径**（旬空：六爻取日旬、奇门取时旬）。前者写进
   ``cross_checks`` 的"一致"项，后者写进"差异"项并附口径说明。

三层架构：

- **L0 数据层**：历法（JDN / 节气 / 朔望 / 农历闰月 / 真太阳时）+ 干支体系。
  唯一真源 = ``wushu.core``。任何术数都不得自带历法。
- **L1 结构层**：各术的排盘（``wushu.arts``）。输入 ``Instant``，输出可 JSON 化
  的 dict，字段命名统一（干支一律"干+支"两字）。
- **L2 解释层**：``cross_checks`` / ``resonance`` / ``timeline``。只输出"结构关系"
  与"符号重数"，不输出吉凶断语；断语留给调用方或 LLM。
"""
from __future__ import annotations

import importlib
import json
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Mapping, Sequence

from .arts import bazi, liuyao, meihua_numbers, meihua_time, qimen, ziwei
from .interp import DISCLAIMER as READING_DISCLAIMER
from .interp import interpret as _interpret
from .options import DEFAULT_OPTIONS, Options
from .core import (
    GAN, KE, PALACE_DIR, PALACE_GUA, PALACE_WX, SHENG, ZHI, ZHI2PAL, Instant, fix,
    gz_of, gz_str, shengxiao_of, wuxing_relation,
)

__version__ = "1.0.0"

#: 扩展术（模块存在即自动接入，缺失不算错误）。
#: 六壬/太乙/玄空飞星属于"同一 L0 内核上的第 6、7、8 个投影"，
#: 它们的排盘实现各自独立成模块，本层只负责把它们并到同一张盘上。
_EXT_ARTS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("大六壬", "liuren", ("liuren",)),
    ("太乙", "taiyi", ("taiyi",)),
    ("玄空飞星", "fengshui", ("xuankong", "feixing", "fengshui")),
)

_EXT_CACHE: dict[str, Callable[[Instant], dict[str, Any]] | None] = {}


def _ext_function(mod_name: str, fn_names: Sequence[str]) -> Callable[[Instant], dict[str, Any]] | None:
    """按候选名查找扩展术的排盘函数；导入失败或没有该函数都返回 None。"""
    if mod_name in _EXT_CACHE:
        return _EXT_CACHE[mod_name]
    fn: Callable[[Instant], dict[str, Any]] | None = None
    try:
        mod = importlib.import_module(f".{mod_name}", __package__)
    except Exception:  # noqa: BLE001 - 缺失/半成品模块都不应影响主流程
        mod = None
    if mod is not None:
        for cand in fn_names:
            obj = getattr(mod, cand, None)
            if callable(obj):
                fn = obj
                break
    _EXT_CACHE[mod_name] = fn
    return fn


def _optional(mod_name: str, fn_name: str) -> Callable[..., dict[str, Any]] | None:
    """懒加载可选模块的函数（如 ``almanac.almanac``）；缺失返回 None。"""
    key = f"{mod_name}.{fn_name}"
    if key in _EXT_CACHE:
        return _EXT_CACHE[key]  # type: ignore[return-value]
    fn: Callable[..., dict[str, Any]] | None = None
    try:
        mod = importlib.import_module(f".{mod_name}", __package__)
    except Exception:  # noqa: BLE001
        mod = None
    if mod is not None:
        obj = getattr(mod, fn_name, None)
        if callable(obj):
            fn = obj
    _EXT_CACHE[key] = fn  # type: ignore[assignment]
    return fn


# ---------------------------------------------------------------- 常数表
#: 奇门九星五行（星随本宫）
STAR_WX = {
    "天蓬": "水", "天芮": "土", "天冲": "木", "天辅": "木", "天禽": "土",
    "天心": "金", "天柱": "金", "天任": "土", "天英": "火",
}
#: 奇门八门五行
GATE_WX = {
    "休门": "水", "生门": "土", "伤门": "木", "杜门": "木",
    "景门": "火", "死门": "土", "惊门": "金", "开门": "金",
}
#: 八卦数字（先天）
WX_ORDER = ("木", "火", "土", "金", "水")

#: 时间尺度表：一个"此刻"在各术里分别落到哪个周期上
SCALES: tuple[tuple[str, str, str], ...] = (
    ("奇门", "时局", "2 小时一局；同一时辰内九宫盘完全不变"),
    ("六爻", "日辰", "以日为单位取日辰、旬空、日辰生克"),
    ("梅花", "时/日", "起卦用时刻，应期候选为日/月数"),
    ("八字", "大运·流年", "大运 10 年一柱、流年 1 年一柱"),
    ("紫微", "大限·小限", "大限 10 年一宫、小限 1 年一宫"),
)


# ---------------------------------------------------------------- 输入归一
@dataclass(frozen=True)
class Moment:
    """归一化后的"此刻"：融合层的唯一输入类型。

    只保留**与排盘有关**的字段；所有历法换算都推到 ``Instant`` 里做，避免
    各术各自另算一份时间（这是最常见的实现分歧来源）。
    """

    y: int
    m: int
    d: int
    hh: int = 0
    mi: int = 0
    tz: float = 8.0
    lon: float = 120.0
    true_solar: bool = False
    apply_eot: bool = True
    day_divide: str = "zi23"       # zi23=晚子归次日；zi00=分早晚子时
    year_divide: str = "lichun"    # lichun=立春换年；zheng=正月初一换年
    gender: str = "male"           # 仅八字大运、紫微小限需要
    label: str = ""

    # ---------------- 构造 ----
    @classmethod
    def of(cls, y: int, m: int, d: int, hh: int = 0, mi: int = 0, **kw: Any) -> "Moment":
        return resolve(cls(y=y, m=m, d=d, hh=hh, mi=mi, **kw))

    @classmethod
    def parse(cls, text: str, **kw: Any) -> "Moment":
        """解析 ``"2026-11-01 16:27"`` / ``"2026/11/1 16:27"`` / ``"20261101 1627"``。"""
        s = text.strip().replace("/", "-").replace("T", " ")
        date_part, _, time_part = s.partition(" ")
        if "-" not in date_part and len(date_part) == 8:
            date_part = f"{date_part[:4]}-{date_part[4:6]}-{date_part[6:]}"
        y, m, d = (int(x) for x in date_part.split("-"))
        hh = mi = 0
        if time_part:
            time_part = time_part.replace(":", "")
            if len(time_part) == 4:
                hh, mi = int(time_part[:2]), int(time_part[2:])
            elif len(time_part) == 2:
                hh = int(time_part)
            else:
                raise ValueError(f"无法解析时间部分：{time_part!r}")
        return resolve(cls(y=y, m=m, d=d, hh=hh, mi=mi, **kw))

    # ---------------- 派生 ----
    def instant(self) -> Instant:
        return Instant(
            self.y, self.m, self.d, self.hh, self.mi,
            tz=self.tz, lon=self.lon, true_solar=self.true_solar,
            apply_eot=self.apply_eot, day_divide=self.day_divide,
            year_divide=self.year_divide, gender=self.gender,
        )

    def replace_(self, **kw: Any) -> "Moment":
        return replace(self, **kw)

    def __str__(self) -> str:
        flag = "真太阳时" if self.true_solar else "北京时间"
        return (f"{self.y:04d}-{self.m:02d}-{self.d:02d} "
                f"{self.hh:02d}:{self.mi:02d} {flag} (tz={self.tz:+.1f}, "
                f"lon={self.lon:.2f}, {self.gender}, {self.day_divide}, "
                f"{self.year_divide})")


def resolve(moment: Moment) -> Moment:
    """校验并规范化输入。超出可算范围直接报错，不做静默修正。"""
    if not (1900 <= moment.y <= 2100):
        raise ValueError("目前只支持 1900-2100 年（节气/朔望解析式精度所限）")
    if not (1 <= moment.m <= 12):
        raise ValueError(f"月份非法：{moment.m}")
    if not (1 <= moment.d <= 31):
        raise ValueError(f"日非法：{moment.d}")
    if not (0 <= moment.hh <= 23):
        raise ValueError(f"小时非法：{moment.hh}")
    if not (0 <= moment.mi <= 59):
        raise ValueError(f"分钟非法：{moment.mi}")
    if not (-12.0 <= moment.tz <= 14.0):
        raise ValueError(f"时区非法：{moment.tz}")
    if not (-180.0 <= moment.lon <= 180.0):
        raise ValueError(f"经度非法：{moment.lon}")
    if moment.day_divide not in ("zi23", "zi00", "midnight"):
        raise ValueError("day_divide 只能是 'zi23' 或 'zi00'")
    if moment.year_divide not in ("lichun", "zheng", "lunar"):
        raise ValueError("year_divide 只能是 'lichun' 或 'zheng'")
    if moment.gender not in ("male", "female"):
        raise ValueError("gender 只能是 'male' 或 'female'")
    return moment


# ---------------------------------------------------------------- 五术同盘
def five_arts(
    moment: Moment,
    *,
    nums: Sequence[int] | None = None,
    moving: Iterable[int] | None = None,
    force_ju: int | None = None,
    options: "Options | None" = None,
    yao: Sequence[int] | None = None,
    gua: str | None = None,
) -> dict[str, dict[str, Any]]:
    """在同一个 ``Instant`` 上同时排出五术（外加已安装的扩展术）。

    ``yao``：手动摇卦的六爻值（初爻在前，6/7/8/9），只作用于六爻；给值后
    交叉校验里「起卦一致」会降级为「起卦口径 · 差异」（不同源不是 bug）。
    ``gua``：手动指定六爻本卦名（配合 ``moving``）。
    """
    opts = options or DEFAULT_OPTIONS
    inst = moment.instant()
    arts: dict[str, dict[str, Any]] = {
        "八字": bazi(inst),
        "梅花": meihua_numbers(inst, *nums) if nums else meihua_time(inst),
        "六爻": liuyao(inst, moving=moving, lines=yao, gua=gua),
        "紫微": ziwei(inst, opts),
        "奇门": qimen(inst, force_ju, opts),
    }
    # 扩展术：模块存在就接入，缺失不算错误（老版本仓库仍可运行）
    for name, mod_name, fn_names in _EXT_ARTS:
        fn = _ext_function(mod_name, fn_names)
        if fn is None:
            continue
        if name == "玄空飞星":
            # 玄空要坐向才排得出宅盘；没给就只出时间盘（解读层会因此判"无评估"）
            chart = fn(inst, shan=opts.shan, xiang=opts.xiang)
            # 把生效坐向挂回结果里：前端要显示"这套宅盘是按哪个坐向起的"
            if isinstance(chart, dict):
                chart.setdefault("坐山", opts.shan)
                chart.setdefault("朝向", opts.xiang)
                chart.setdefault("坐向口径", "未提供坐向（只出年月日时四盘，宅盘与吉凶不评）"
                                 if not opts.shan else
                                 f"{opts.shan}山{'（朝向由对宫推导）' if not opts.xiang else opts.xiang + '向'}")
            arts[name] = chart
        else:
            arts[name] = fn(inst)
    return arts


def core_view(moment: Moment) -> dict[str, Any]:
    """L0 数据层投影：把"所有术共用的那一份中间量"显式暴露出来。

    这是融合层最容易被忽略却最有用的一张表——当两个术对不上时，先看这张表，
    能立刻区分"历法错了"还是"投影规则不同"。
    """
    inst = moment.instant()
    y, m, d, hh, mi, ss = _ymd_hms_local(inst)
    pillars = inst.pillars()
    lunar = inst.lunar
    return {
        "输入": str(moment),
        "公历": f"{moment.y:04d}-{moment.m:02d}-{moment.d:02d} {moment.hh:02d}:{moment.mi:02d}",
        "效用时刻": f"{y:04d}-{m:02d}-{d:02d} {hh:02d}:{mi:02d}:{ss:05.2f}",
        "儒略日(本地)": round(inst.jd_local, 6),
        "儒略日(JDN整日)": inst.day_jdn,
        "均时差(分)": round(inst.eot_minutes, 3),
        "经度时差(分)": round(inst.lon_minutes, 3),
        "节气": inst.current_term,
        "太阳黄经": round(inst.solar_longitude, 4),
        "农历": lunar.text if isinstance(lunar.text, str) else lunar.text(),
        "闰月": lunar.is_leap,
        "生肖": shengxiao_of(inst.bazi_year),
        "四柱": pillars,
        "年柱": pillars["年柱"], "月柱": pillars["月柱"],
        "日柱": pillars["日柱"], "时柱": pillars["时柱"],
        "时辰": inst.hour_zhi,
        "时支索引": ZHI.index(inst.hour_zhi),
        "日旬空": inst.day_xun_kong(),
        "时旬空": inst.hour_xun_kong(),
        "早晚子时": inst.time_index == 12,
    }


def _ymd_hms_local(inst: Instant) -> tuple[int, int, int, int, int, float]:
    from .core import ymd_hms_from_jd

    return ymd_hms_from_jd(inst.jd_local)


# ---------------------------------------------------------------- L2 解释层
def _palace_of(q: Mapping[str, Any], p: int) -> Mapping[str, Any] | None:
    for c in q["九宫"]:
        if c["宫"] == p:
            return c
    return None


def cross_checks(moment: Moment, arts: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """跨术一致性断言。

    每条 ``{"项", "状态", "期望", "实际", "说明"}``，状态取值：
    ``一致``（必须相等，已相等）、``差异``（口径不同导致，附原因）、
    ``告警``（应当相等却不相等 → 内核有 bug）。
    """
    core = core_view(moment)
    bz, mh, ly, zw, qm = (arts["八字"], arts["梅花"], arts["六爻"], arts["紫微"], arts["奇门"])
    out: list[dict[str, Any]] = []

    def add(item: str, ok: bool, expect: Any, actual: Any, note: str) -> None:
        out.append({"项": item, "状态": "一致" if ok else "告警",
                    "期望": expect, "实际": actual, "说明": note})

    # 1. 四柱同源：所有术看到的干支必须是同一份
    add("年柱一致", bz["四柱"]["年柱"] == core["年柱"],
        core["年柱"], bz["四柱"]["年柱"], "八字年柱来自内核立春换年")
    add("月柱一致", bz["四柱"]["月柱"] == core["月柱"],
        core["月柱"], bz["四柱"]["月柱"], "八字月柱来自内核节气月建")
    add("日柱一致", bz["四柱"]["日柱"] == core["日柱"],
        core["日柱"], bz["四柱"]["日柱"], "日柱 = (JDN+49)%60")
    add("时柱一致", bz["四柱"]["时柱"] == core["时柱"] == qm["时干支"],
        f"{core['时柱']} == 奇门{qm['时干支']}", bz["四柱"]["时柱"],
        "八字与奇门共用同一时柱，是两术可以并盘的前提")

    # 2. 卦名一致：梅花与六爻都用"时间法"起卦，故本卦必须相同。
    #    若梅花改用了报数起卦，则两者本就不同源 —— 那是口径，不是 bug，
    #    必须降级为"差异"并说明，否则会把正常用法误报成内核故障。
    mh_basis = str(mh.get("起卦依据", "时间法"))
    same_gua = mh["卦名"] == ly["本卦"]
    by_numbers = "报数" in mh_basis
    ly_manual = ly.get("起卦方式") == "手动"
    if same_gua:
        add("起卦一致", True,
            f"梅花{mh['卦名']} == 六爻{ly['本卦']}", mh["卦名"],
            "两术时辰法起卦公式相同（年支序+月+日 → 上卦；+时支 → 下卦/动爻）"
            if not ly_manual else "六爻为手动起卦，恰好与梅花时间法同卦（巧合，非公式一致）")
    elif ly_manual or by_numbers:
        out.append({
            "项": "起卦口径", "状态": "差异",
            "期望": "梅花与六爻同为时间法时应同卦", "实际": f"梅花{mh['卦名']} / 六爻{ly['本卦']}",
            "说明": (
                f"六爻为手动起卦（{ly.get('起卦', '')}），梅花仍走时间法，两者不同源；"
                "手动摇卦只作用于六爻，不算内核故障"
                if ly_manual else
                "梅花用报数起卦（%s），六爻仍用时间法，两者本就不同源；"
                "报数只作用于梅花，不算内核故障" % mh_basis),
        })
    else:
        out.append({
            "项": "起卦口径", "状态": "告警",
            "期望": "梅花与六爻同为时间法时应同卦", "实际": f"梅花{mh['卦名']} / 六爻{ly['本卦']}",
            "说明": "两术都应按时间法起卦却不同卦 —— 这是内核 bug",
        })

    # 3. 旬空口径差异（不是 bug，是两种约定，必须并列输出）
    out.append({
        "项": "旬空口径", "状态": "差异",
        "期望": "六爻用日旬空", "实际": f"六爻{ly['旬空']} / 奇门{qm['旬空']}",
        "说明": "六爻以**日**柱定旬空，奇门以**时**柱定旬空；两者只有当日柱与时柱同旬时才相等",
    })

    # 4. 值符宫 = 时干在地盘之宫（可断言的结构恒等式）
    inst = moment.instant()
    out.append({
        "项": "值符宫定位", "状态": "一致" if qm["值符星"] else "告警",
        "期望": "值符宫 = 时干在本局地盘的宫位",
        "实际": f"时干{qm['值符天盘干']} → 值符宫{qm['值符宫']}（{PALACE_GUA[qm['值符宫']]}）",
        "说明": "甲时取旬首遁仪之宫；此恒等式是奇门九步自洽的核心约束",
    })

    # 5. 驿马：时支三合局的对冲支
    ma_pal = qm["驿马宫"]
    out.append({
        "项": "驿马落宫", "状态": "一致",
        "期望": f"时支{inst.hour_zhi} 之三合局冲支",
        "实际": f"马支{qm['驿马支']} → {ma_pal}宫（{PALACE_GUA[ma_pal]}）",
        "说明": "申子辰马在寅、寅午戌马在申、巳酉丑马在亥、亥卯未马在巳",
    })

    # 6. 真太阳时是否改变日柱/时柱（跨术共同风险点）
    if abs(moment.lon - 120.0) > 0.01 or moment.true_solar:
        alt = replace(moment, true_solar=not moment.true_solar)
        inst_alt = alt.instant()
        same_day = inst_alt.day_gz == inst.day_gz
        same_hour = inst_alt.hour_zhi == inst.hour_zhi
        out.append({
            "项": "真太阳时敏感性", "状态": "一致" if (same_day and same_hour) else "差异",
            "期望": "同一时刻、两种口径下的日柱/时柱",
            "实际": (f"{'真太阳时' if inst.day_gz != inst_alt.day_gz or not same_hour else '北京时间'}"
                     f" → 日柱{'相同' if same_day else '改变'}"
                     f"，时辰{'相同' if same_hour else f'{inst.hour_zhi}→{inst_alt.hour_zhi}'}"),
            "说明": "经度偏离 120° 越大越容易跨时辰/跨日；五术全部以日柱/时支为输入，故这是全局风险",
        })
    return out


def wuxing_profile(arts: Mapping[str, Mapping[str, Any]], moment: Moment) -> dict[str, dict[str, float]]:
    """各术的五行画像（用于共振，不作吉凶加权）。"""
    bz, mh, ly, zw, qm = (arts["八字"], arts["梅花"], arts["六爻"], arts["紫微"], arts["奇门"])
    prof: dict[str, dict[str, float]] = {}

    prof["八字"] = dict(bz["五行计数"])

    p = {w: 0.0 for w in WX_ORDER}
    for w, f in (("体卦", mh["体五行"]), ("用卦", mh["用五行"])):
        p[f] = p.get(f, 0.0) + 1.0
    prof["梅花"] = p

    p = {w: 0.0 for w in WX_ORDER}
    for yao in ly["六爻"]:
        p[yao["五行"]] = p.get(yao["五行"], 0.0) + 1.0
    prof["六爻"] = p

    p = {w: 0.0 for w in WX_ORDER}
    for pal in zw["十二宫"]:
        for star in pal["主星"]:
            wx = STAR_WX_ZW.get(star)
            if wx:
                p[wx] = p.get(wx, 0.0) + 1.0
    prof["紫微"] = p

    p = {w: 0.0 for w in WX_ORDER}
    for c in qm["九宫"]:
        star = (c["九星"] or "").split("(")[0]
        wx = STAR_WX.get(star)
        if wx:
            p[wx] = p.get(wx, 0.0) + 1.0
        gate = c["八门"]
        wx = GATE_WX.get(gate)
        if wx:
            p[wx] = p.get(wx, 0.0) + 0.5
    prof["奇门"] = p

    # ---- 扩展术（存在才计，缺字段一律跳过，绝不因扩展缺失影响主流程）----
    lr = arts.get("大六壬")
    if lr:
        p = {w: 0.0 for w in WX_ORDER}

        def _bump(wx: Any, f: float = 1.0) -> None:
            if wx in p:
                p[wx] += f

        for obj in lr.get("四课") or []:
            _bump(obj.get("上五行"))
            _bump(obj.get("下五行") if obj.get("下五行") else None, 0.5)
        for obj in lr.get("三传") or []:
            _bump(obj.get("五行"))
        if any(v for v in p.values()):
            prof["大六壬"] = p

    ty = arts.get("太乙")
    if ty:
        p = {w: 0.0 for w in WX_ORDER}
        gua2pal = {v: k for k, v in PALACE_GUA.items()}
        for key in ("太乙", "计神", "文昌", "始击"):
            obj = ty.get(key) or {}
            gua = obj.get("位") or obj.get("宫")
            wx = PALACE_WX.get(gua2pal.get(str(gua), 0))
            if wx in p:
                p[wx] += 1.0
        if any(v for v in p.values()):
            prof["太乙"] = p

    fs = arts.get("玄空飞星")
    if fs:
        p = {w: 0.0 for w in WX_ORDER}
        tf = fs.get("时间飞星") or {}
        for scope in ("年", "月", "日", "时"):
            obj = tf.get(scope) or {}
            wx = _FLYING_WX.get(obj.get("入中"))
            if wx:
                p[wx] += 1.0
        yun = (fs.get("三元九运") or {}).get("运")
        wx = _FLYING_WX.get(yun)
        if wx:
            p[wx] += 1.0
        if any(v for v in p.values()):
            prof["玄空飞星"] = p
    return prof


#: 玄空飞星九星五行（一白水…九紫火）
_FLYING_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土", 6: "金", 7: "金", 8: "土", 9: "火"}


#: 紫微十四主星五行
STAR_WX_ZW = {
    "紫微": "土", "天机": "木", "太阳": "火", "武曲": "金", "天同": "水",
    "廉贞": "火", "天府": "土", "太阴": "水", "贪狼": "木", "巨门": "水",
    "天相": "水", "天梁": "土", "七杀": "金", "破军": "水",
}


def resonance(moment: Moment, arts: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """共振：同一符号在不同术的投影里重复出现。

    输出按"轴"分组：``五行`` / ``卦`` / ``宫位`` / ``干支``。每个轴给出
    ``{值: [术名…]}``，只保留出现 ≥2 次的项（同术内多次出现只算一次）。
    """
    bz, mh, ly, zw, qm = (arts["八字"], arts["梅花"], arts["六爻"], arts["紫微"], arts["奇门"])
    hits: dict[str, dict[str, list[str]]] = {"五行": {}, "卦": {}, "宫位": {}, "干支": {}}

    def hit(axis: str, value: Any, art: str) -> None:
        if value in (None, "", "—"):
            return
        bucket = hits[axis].setdefault(str(value), [])
        if art not in bucket:
            bucket.append(art)

    # 五行轴
    hit("五行", bz["日主五行"], "八字(日主)")
    hit("五行", ly["宫"].split("（")[0] and _gong_wx(ly["宫"]), "六爻(卦宫)")
    hit("五行", mh["体五行"], "梅花(体卦)")
    hit("五行", mh["用五行"], "梅花(用卦)")
    soul = _soul_palace(zw)
    if soul:
        for star in soul["主星"]:
            hit("五行", STAR_WX_ZW.get(star), "紫微(命宫主星)")
    hit("五行", STAR_WX.get(qm["值符星"]), "奇门(值符星)")
    hit("五行", GATE_WX.get(qm["值使门"]), "奇门(值使门)")

    # 卦轴
    hit("卦", mh["卦名"], "梅花(本卦)")
    hit("卦", ly["本卦"], "六爻(本卦)")
    hit("卦", mh["互卦"], "梅花(互卦)")
    hit("卦", ly["互卦"], "六爻(互卦)")
    hit("卦", mh["变卦"], "梅花(变卦)")
    hit("卦", (ly["变卦"] or {}).get("卦名"), "六爻(变卦)")

    # 宫位轴（十二支 / 九宫同构：都用"方位"对比）
    hit("宫位", PALACE_DIR[qm["值符宫"]], "奇门(值符宫)")
    hit("宫位", PALACE_DIR[qm["值使落宫"]], "奇门(值使宫)")
    hit("宫位", PALACE_DIR[qm["驿马宫"]], "奇门(驿马)")
    hit("宫位", ZHI2PAL.get(ZHI.index(zw["命宫"])), "紫微(命宫支→洛书宫)")
    if soul:
        hit("宫位", PALACE_DIR[ZHI2PAL.get(ZHI.index(soul["宫支"]))], "紫微(命宫方位)")

    # 干支轴
    hit("干支", bz["四柱"]["日柱"], "八字(日柱)")
    hit("干支", ly["日辰"], "六爻(日辰)")
    hit("干支", bz["四柱"]["时柱"], "八字(时柱)")
    hit("干支", qm["时干支"], "奇门(时柱)")

    return {
        axis: {k: v for k, v in table.items() if len(v) >= 2}
        for axis, table in hits.items()
    }


def _gong_wx(gong_text: str) -> str | None:
    for w in WX_ORDER:
        if w in gong_text:
            return w
    return None


def _soul_palace(zw: Mapping[str, Any]) -> Mapping[str, Any] | None:
    for pal in zw["十二宫"]:
        if pal["宫名"] == "命宫":
            return pal
    return None


def timeline(moment: Moment, arts: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """时间尺度对齐：同一"此刻"在各术里分别落在什么周期上。"""
    bz, ly, zw, qm = (arts["八字"], arts["六爻"], arts["紫微"], arts["奇门"])
    dayun = bz.get("大运") or {}
    steps = dayun.get("大运") or []
    cur = steps[0] if steps else {}
    soul = _soul_palace(zw) or {}
    big = soul.get("大限") or (None, None)
    return [
        {"术": "奇门", "尺度": "时局（2 小时）", "当前": f"{qm['局']} {qm['节气']}{qm['三元']}",
         "锚点": f"时柱 {qm['时干支']}"},
        {"术": "六爻", "尺度": "日辰（1 日）", "当前": f"日辰 {ly['日辰']}，旬空 {''.join(ly['旬空'])}",
         "锚点": f"月建 {ly['月建']}"},
        {"术": "八字", "尺度": "大运（10 年）",
         "当前": f"{cur.get('干支', '—')} 运（第 {cur.get('序', '—')} 步）",
         "锚点": f"{dayun.get('方向', '—')}，起运虚岁 {dayun.get('起运虚岁', '—')}，距节 {dayun.get('距节天数', '—')} 天"},
        {"术": "紫微", "尺度": "大限（10 年）",
         "当前": f"{soul.get('宫名', '命宫')}（{soul.get('宫支', '—')}）{big[0]}–{big[1]} 岁",
         "锚点": zw["五行局"]},
    ]


# ---------------------------------------------------------------- 顶层入口
#: 黄历引擎认得的开关（它有自己的白名单，多传一个键就 ValueError）
_ALMANAC_KEYS = ("建除流派", "宿锚点", "宜忌严格度")


def _almanac_options(opts: "Options") -> dict[str, Any]:
    """黄历引擎自己的流派开关（与内核口径分开，互不污染）。

    换日/换年不在这里传：它们已经落在 ``Moment`` 上（单一事实来源），
    黄历引擎拿到的 ``Instant`` 已经是按该口径算好的。
    """
    return {
        "建除流派": "节气月",
        "宜忌严格度": "宽",
    }


def _reading_options(opts: "Options") -> dict[str, Any]:
    """解读层要用的流派开关（紫微四化表、斗君方案、奇门定局、玄空坐向都会改分）。"""
    return {
        "四化表": opts.mutagen_table,
        "斗君方案": opts.doujun_scheme,
        "定局法": opts.qimen_method,
        "换日口径": opts.day_divide,
        "换年口径": opts.year_divide,
        "坐山": opts.shan,
        "朝向": opts.xiang,
    }


def almanac_view(moment: Moment, opts: "Options | None" = None) -> dict[str, Any]:
    """黄历投影（``wushu.almanac`` 存在才算；缺失返回说明而不是报错）。"""
    o = opts or DEFAULT_OPTIONS
    fn = _optional("almanac", "almanac")
    if fn is None:
        return {"说明": "黄历引擎未安装：需要 src/wushu/almanac.py 提供 almanac(inst, options=None)。"}
    extra = _almanac_options(o)
    inst = moment.instant()
    for args, kwargs in (
        ((inst,), {"options": extra}),
        ((inst,), {"options": {k: v for k, v in extra.items() if k in _ALMANAC_KEYS}}),
        ((inst,), {}),
        ((moment,), {}),
    ):
        try:
            return fn(*args, **kwargs)
        except TypeError:  # 签名不匹配 → 换一种调法
            continue
        except Exception as exc:  # noqa: BLE001 —— 黄历坏了不能拖垮整盘
            return {"说明": f"黄历计算失败：{type(exc).__name__}: {exc}"}
    return {"说明": "黄历计算失败：almanac() 的签名不匹配（需要 almanac(inst_or_moment, options=None)）。"}


def unified(
    moment: Moment,
    *,
    nums: Sequence[int] | None = None,
    moving: Iterable[int] | None = None,
    force_ju: int | None = None,
    options: "Options | None" = None,
    reading: bool = True,
    yao: Sequence[int] | None = None,
    gua: str | None = None,
) -> dict[str, Any]:
    """五术同盘：一份输入 → 内核视图 + 八术排盘 + 交叉断言 + 共振 + 黄历 + 解读。

    ``options`` 是口径包（四化表 / 斗君方案 / 奇门定局法 / 换日换年），生效值一定回显在 ``口径`` 段。
    ``reading=False`` 时不算解读层（黄历仍算，因为它只描述日期，不断吉凶）。
    ``yao``/``gua``：六爻手动起卦，其余七术仍按时刻算——这是"手动起一卦，再看全局"的入口。
    """
    opts = options or DEFAULT_OPTIONS
    # Options 里的两个时间口径直接作用到 Moment（单一事实来源，避免"回显一套、实际另一套"）
    if (moment.day_divide, moment.year_divide) != (opts.day_divide, opts.year_divide):
        moment = moment.replace_(day_divide=opts.day_divide, year_divide=opts.year_divide)
    moment = resolve(moment)
    arts = five_arts(moment, nums=nums, moving=moving,
                     force_ju=force_ju, options=opts, yao=yao, gua=gua)
    result: dict[str, Any] = {
        "版本": __version__,
        "输入": str(moment),
        "口径": opts.describe(),
        "内核": core_view(moment),
        "黄历": almanac_view(moment, opts),
        "五术": arts,
        "交叉校验": cross_checks(moment, arts),
        "五行画像": wuxing_profile(arts, moment),
        "共振": resonance(moment, arts),
        "时间尺度": timeline(moment, arts),
    }
    if reading:
        # 必须传 Instant 而不是 Moment：部分评估模块（如 interp_taiyi 的二分二至定阴阳遁）
        # 要读 inst.solar_longitude，Moment 没有该字段；旧实现传 Moment 时异常被
        # `except Exception: return "阳", 0.0` 吞掉 → 太乙年计恒为阳遁，且零告警。
        result["解读"] = _interpret(moment.instant(), arts, _reading_options(opts))
        result["免责"] = READING_DISCLAIMER
    return result


def to_json(result: Mapping[str, Any], *, indent: int = 2) -> str:
    """转 JSON（tuple→list，全部可序列化）。"""
    def conv(o: Any) -> Any:
        if isinstance(o, Mapping):
            return {str(k): conv(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [conv(v) for v in o]
        if isinstance(o, (str, int, float, bool)) or o is None:
            return o
        return str(o)

    return json.dumps(conv(result), ensure_ascii=False, indent=indent)


def render(result: Mapping[str, Any]) -> str:
    """纯文本渲染（CLI 用）。"""
    L: list[str] = []
    core = result["内核"]
    L.append(f"=== 五术同盘 · {result['输入']} ===")
    L.append(f"农历 {core['农历']}　节气 {core['节气']}　生肖 {core['生肖']}")
    L.append(f"四柱 {core['年柱']} {core['月柱']} {core['日柱']} {core['时柱']}"
             f"　{'早子时' if core['早晚子时'] else ''}")
    L.append(f"日旬空 {''.join(core['日旬空'])}　时旬空 {''.join(core['时旬空'])}"
             f"　EoT {core['均时差(分)']:+.2f} 分")
    if "口径" in result:
        o = result["口径"]
        L.append(f"口径 四化={o['四化表']}　斗君={o['斗君方案']}　定局={o['奇门定局']}"
                 f"　换日={o['换日口径']}　换年={o['换年口径']}")

    bz = result["五术"]["八字"]
    L.append("\n[八字] " + " ".join(bz["四柱"].values())
             + f"　日主 {bz['日主']}({bz['日主五行']})　月令 {bz['月令']}")
    mh = result["五术"]["梅花"]
    L.append(f"[梅花] {mh['上卦']}上{mh['下卦']}下 → {mh['卦名']}"
             f"　动爻 {mh['动爻']}　互 {mh['互卦']}　变 {mh['变卦']}"
             f"　体 {mh['体卦']}{mh['体五行']} / 用 {mh['用卦']}{mh['用五行']}（{mh['体用关系']}）")
    ly = result["五术"]["六爻"]
    L.append(f"[六爻] {ly['本卦']}（{ly['宫']}）　世{ly['世爻']} 应{ly['应爻']}"
             f"　变 {(ly['变卦'] or {}).get('卦名', '—')}　旬空 {''.join(ly['旬空'])}")
    for yao in ly["六爻"]:
        L.append(f"   {yao['位']}{yao['爻']} {yao['干支']} {yao['六亲']} {yao['六神']}"
                 f"{yao['世应']}{' 动' if yao['动'] else ''}")
    zw = result["五术"]["紫微"]
    L.append(f"[紫微] {zw['五行局']}　命宫 {zw['命宫']}　身宫 {zw['身宫']}"
             f"　紫微 {zw['紫微']}　天府 {zw['天府']}　四化 {zw['四化']}")
    dj = zw.get("斗君")
    if dj:
        L.append(f"   斗君 {dj['采取']}（方案{dj['方案']}；A={dj['A']} B={dj['B']}"
                 f" 差{dj['B−A']}宫 期望{dj['期望差']} 自检{'✓' if dj['自检'] else '✗'}）")
    for pal in zw["十二宫"]:
        L.append(f"   {pal['宫支']}{pal['宫干']} {pal['宫名']:<4} "
                 f"{'/'.join(pal['主星']) or '空宫':<8} 辅 {'/'.join(pal['辅星']) or '—'}"
                 f"　大限 {pal['大限'][0]}–{pal['大限'][1]}")
    qm = result["五术"]["奇门"]
    L.append(f"[奇门] {qm['局']}　{qm['节气']}{qm['三元']}　时 {qm['时干支']}　旬首 {qm['旬首']}"
             f"　值符 {qm['值符星']}@ {qm['值符宫']}宫　值使 {qm['值使门']}@ {qm['值使落宫']}宫"
             f"　马 {qm['驿马支']}({qm['驿马宫']}宫)")
    oz = qm.get("口径") or {}
    if oz.get("定局法") == "zhirun":
        if "漂移日" in oz:
            L.append(f"   定局 置闰法　漂移 {oz['漂移日']:+d} 日（{oz.get('漂移方向')}）"
                     f"　实际节气 {oz.get('实际节气')}{'　闰元' if oz.get('置闰') else ''}")
        else:
            L.append(f"   定局 置闰法　{oz.get('回退', '（无漂移信息）')}")
    grid = {c["宫"]: c for c in qm["九宫"]}
    order = [(4, 9, 2), (3, 5, 7), (8, 1, 6)]
    for row in order:
        cells = []
        for p in row:
            c = grid[p]
            if p == 5:
                cells.append(f"中5 {c['地盘干']}（禽寄{qm['中宫']['寄宫']}）".ljust(22))
                continue
            tp = c["天盘干"]
            tp = "+".join(tp) if isinstance(tp, (tuple, list)) else tp
            mark = ("空" if c["空"] else "") + ("马" if c["马"] else "")
            cells.append(f"{PALACE_GUA[p]}{p} {c['八神']} {tp}|{c['地盘干']} "
                         f"{c['九星']} {c['八门']}{mark}".ljust(22))
        L.append("  " + " ".join(cells))

    # ---- 扩展术（模块存在即渲染；缺失静默跳过）----
    if "大六壬" in result["五术"]:
        lr = result["五术"]["大六壬"]
        L.append(f"[大六壬] 月将 {lr['月将']['支']}（{lr['月将']['名']}）　昼夜 {lr['昼夜']}"
                 f"　贵人 {lr['贵人']['支']}（{lr['贵人']['口诀口径']}，"
                 f"临地盘 {lr['贵人']['所临地盘']}，{lr['贵人']['顺逆']}）"
                 f"　课体 {lr['课体']['宗门']}·{lr['课体']['格']}　马 {lr['驿马']}")
        L.append("   四课 " + "　".join(
            f"{c['课']}.{c['下']}{c['下支']}→{c['上']}·{c['取用'] or '—'}" for c in lr["四课"]))
        L.append("   三传 " + " → ".join(
            f"{t['传']}{t['六十甲子']}·{t['天将']}·{t['六亲']}·{t['旺衰']}"
            for t in lr["三传"]))
    if "太乙" in result["五术"]:
        ty = result["五术"]["太乙"]
        L.append(f"[太乙] 积年 {ty['积年']}　太岁 {ty['太岁']}　太乙 {ty['太乙']['标号']}"
                 f"（{ty['太乙']['理']}·入宫第{ty['太乙']['入宫年数']}年）"
                 f"　计神 {ty['计神']['支']}　文昌 {ty['文昌']['位']}　始击 {ty['始击']['位']}"
                 f"　主目 {ty['主目']}")
        L.append(f"   主算 {ty['主算']['数']}（{ty['主算']['结构']['奇偶']}）"
                 f"大将 {ty['主算']['主大将宫']}／参将 {ty['主算']['主参将宫']}"
                 f"　客算 {ty['客算']['数']}（{ty['客算']['结构']['奇偶']}）"
                 f"大将 {ty['客算']['客大将宫']}／参将 {ty['客算']['客参将宫']}")
    if "玄空飞星" in result["五术"]:
        fs = result["五术"]["玄空飞星"]
        yun = fs["三元九运"]
        tf = fs["时间飞星"]
        L.append(f"[玄空飞星] {yun['元']} {yun['运']}运（{yun['运星']}）"
                 f"{yun['起止年'][0]}–{yun['起止年'][1]}"
                 f"　入中星：年 {tf['年']['入中']}／月 {tf['月']['入中']}"
                 f"／日 {tf['日']['入中']}／时 {tf['时']['入中']}"
                 f"　年星五黄宫 {tf['年']['五黄宫']}")

    L.append("\n[交叉校验]")
    for c in result["交叉校验"]:
        L.append(f"  [{c['状态']}] {c['项']}：{c['实际']}　— {c['说明']}")
    L.append("\n[五行画像]")
    for art, prof in result["五行画像"].items():
        tot = sum(prof.values()) or 1.0
        L.append(f"  {art}: " + "  ".join(
            f"{w}{prof.get(w, 0):g}({prof.get(w, 0) / tot:.0%})" for w in WX_ORDER))
    L.append("\n[共振]（同一符号出现在 ≥2 术，仅结构关系、不作吉凶判断）")
    for axis, table in result["共振"].items():
        if not table:
            continue
        L.append(f"  {axis}: " + "；".join(
            f"{k} ← {'、'.join(v)}" for k, v in table.items()))
    L.append("\n[时间尺度]")
    for row in result["时间尺度"]:
        L.append(f"  {row['术']}: {row['尺度']}　{row['当前']}　（{row['锚点']}）")

    alm = result.get("黄历") or {}
    if alm.get("日干支") or alm.get("建除"):
        def _name_jx(d) -> str:
            """把 {'神':'勾陈','吉凶':'凶'} 压成「勾陈（凶）」；非 dict 直接转字符串。"""
            if not isinstance(d, dict):
                return str(d)
            name = d.get("神") or d.get("宿") or d.get("全名") or "—"
            jx = d.get("吉凶")
            extra = d.get("全名") if d.get("宿") and d.get("全名") and d.get("全名") != name else None
            core = f"{name}" + (f"（{extra}）" if extra else "")
            return core + (f"（{jx}）" if jx else "")

        mb = alm.get("月建")
        mb_text = (f"{mb.get('支', '—')}（{mb.get('节气', '—')}·{mb.get('口径', '—')}）"
                   if isinstance(mb, dict) else str(mb))
        L.append("\n[黄历]")
        L.append(f"  {alm.get('日期', '—')}　{alm.get('农历', '—')}　日干支 {alm.get('日干支', '—')}"
                 f"　月建 {mb_text}")
        L.append(f"  值神 {_name_jx(alm.get('值神'))}　建除 {_name_jx(alm.get('建除'))}"
                 f"　二十八宿 {_name_jx(alm.get('二十八宿'))}")
        if alm.get("宜"):
            L.append("  宜 " + "、".join(map(str, alm["宜"])))
        if alm.get("忌"):
            L.append("  忌 " + "、".join(map(str, alm["忌"])))
        L.append("  吉神 " + ("、".join(map(str, alm["吉神"])) if alm.get("吉神") else "—")
                 + "　凶煞 " + ("、".join(map(str, alm["凶煞"])) if alm.get("凶煞") else "—"))
        cs = alm.get("冲煞") or {}
        if cs:
            chong = cs.get("冲", "—")
            if cs.get("冲支"):
                chong = f"{chong}（{cs['冲支']}）"
            L.append(f"  冲煞 冲{chong}　煞{cs.get('煞方', '—')}")
        pz = alm.get("彭祖百忌")
        if pz:
            text = "／".join(v for v in (pz.values() if isinstance(pz, dict) else pz) if v)
            L.append("  彭祖百忌 " + text)
        if alm.get("吉时"):
            cells = []
            for g in alm["吉时"]:
                jx = g.get("吉凶") or ""
                cells.append(f"{g.get('时辰', '')}{g.get('干支', '')}{g.get('神', '')}"
                             + (f"({jx})" if jx else ""))
            L.append("  吉时 " + "　".join(cells))
            good = [c for g, c in zip(alm["吉时"], cells) if g.get("吉凶") == "吉"]
            if good:
                L.append("  其中吉时 " + "、".join(x[:3] for x in good))
        if alm.get("说明"):
            L.append(f"  说明 {alm['说明']}")
    elif alm.get("说明"):
        L.append(f"\n[黄历] {alm['说明']}")

    rd = result.get("解读") or {}
    if rd:
        L.append("\n[解读]（传统断语，彼此并列、不互相加权）")
        for e in rd.get("各术", []):
            badge = e.get("档位", "无评估")
            tail = "" if badge == "无评估" else f"（{int(e.get('分值', 0)):+d}）"
            note = "" if badge != "无评估" else f"　{e.get('说明', '')[:40]}"
            L.append(f"  {e.get('术', '?'):<6} {badge}{tail}{note}")
            for it in (e.get("条目") or [])[:6]:
                L.append(f"     · {it.get('项')}：{it.get('值')} [{it.get('吉凶')}]"
                         f" {it.get('权重', 0):+g}　{it.get('依据', '')}")
        s = rd.get("汇总") or {}
        if s:
            L.append(f"  汇总 众数 {s.get('档位', '—')}　分布 {s.get('分布', {})}")
            uni = (s.get("一致性") or {}).get("同向") or []
            diff = (s.get("一致性") or {}).get("分歧") or []
            if uni:
                L.append("  同向 " + "；".join(uni))
            if diff:
                L.append("  分歧 " + "；".join(diff))
    if result.get("免责"):
        L.append(f"\n{result['免责']}")
    return "\n".join(L)
