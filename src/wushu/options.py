"""口径包：所有"会改变盘面"的流派开关集中在这里。

设计原则（见 docs/10 §5）：

1. **枚举 + 名称**，不用布尔。布尔开关在第三个流派出现时就崩了
   （`geng_ke_tianfu: bool` 无法表达"天同科天相忌"）。
2. **每个开关都必须在输出里回显**（`describe()`），否则用户拿别家的盘来得不到结论。
3. **不允许静默降级**：写错的枚举值一律 `ValueError`，不做"猜你想要"。
4. 默认值 = 本仓库文档的主流程（拆补 / 《全书》四化 / 斗君 B / 早晚子 `zi23` / 立春换年）。

命名与 `docs/10` 的 EXP1–EXP4 一一对应：

======  ==========================================  ============================
实验    开关                                         取值
======  ==========================================  ============================
EXP1    ``mutagen_table``                            quanshu / tianfu_ke / tianxiang_ji
EXP2    ``doujun_scheme``                            A / B
EXP3    ``qimen_method``                             chaibu / zhirun
EXP4    ``day_divide``                               zi23 / zi00
—       ``year_divide``                             lichun / lunar
======  ==========================================  ============================
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Mapping

__all__ = [
    "MUTAGEN_BASE", "MUTAGEN_TABLES", "MUTAGEN_TABLE_NAMES",
    "DOUJUN_SCHEMES", "QIMEN_METHODS", "DAY_DIVIDES", "YEAR_DIVIDES", "SHAN24",
    "ZHIRUN_DEFAULT_EPOCH", "ZHIRUN_DEFAULT_THRESHOLD",
    "Options", "DEFAULT_OPTIONS",
]


# ---------------------------------------------------------------- 四化三口径
#: 《全书》系（默认）：庚 = 太阳禄、武曲权、太阴科、天同忌
MUTAGEN_BASE: dict[str, tuple[str, str, str, str]] = {
    "甲": ("廉贞", "破军", "武曲", "太阳"),
    "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"),
    "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"),
    "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"),
    "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"),
    "癸": ("破军", "巨门", "太阴", "贪狼"),
}

#: 三张表：只有庚干不同（差异恰好 2 格：化科、化忌），其余 9 干 36 格全同。
#: 依据 docs/10 §2.1；B、C 两表只有二手资料，⚠️依据不足，故不设为默认。
MUTAGEN_TABLES: dict[str, dict[str, tuple[str, str, str, str]]] = {
    "quanshu": dict(MUTAGEN_BASE),
    "tianfu_ke": {**MUTAGEN_BASE, "庚": ("太阳", "武曲", "天府", "天同")},
    "tianxiang_ji": {**MUTAGEN_BASE, "庚": ("太阳", "武曲", "天同", "天相")},
}

MUTAGEN_TABLE_NAMES = {
    "quanshu": "《全书》系（庚：太阴科 / 天同忌，默认）",
    "tianfu_ke": "天府化科（庚：天府科 / 天同忌）",
    "tianxiang_ji": "天同科天相忌（庚：天同科 / 天相忌）",
}

DOUJUN_SCHEMES = {
    "A": "方案 A：只数到生月（缺「再起子时顺数至生时」，docs/02 §12.4 字面）",
    "B": "方案 B：含生时项，与口诀逐字重建 C 等价（默认，iztro 系）",
}

QIMEN_METHODS = {
    "chaibu": "拆补法：节气看实际交节、元看符头，两个查询独立（默认）",
    "zhirun": "置闰法：符头连续排三元，超神过阈值在芒种/大雪后置闰",
}

DAY_DIVIDES = {"zi23": "晚子时归当日（23:00 起仍算今日，默认）",
               "zi00": "晚子时归次日（00:00 换日）"}
YEAR_DIVIDES = {"lichun": "立春换年（默认）", "lunar": "正月初一换年"}

#: 二十四山（与 fengshui.SHAN24 同序：下标 i ↔ 中心角 i*15°）。
#: 这里内联一份是为了让 options 不反向依赖排盘模块（options 是被排盘层 import 的）。
SHAN24: tuple[str, ...] = (
    "子", "癸", "丑", "艮", "寅", "甲", "卯", "乙", "辰", "巽", "巳", "丙",
    "午", "丁", "未", "坤", "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬",
)

#: 置闰法原点：冬至 1984 前最近的「甲/己且上元」符头日，JDN 2446046 = 1984-12-11
ZHIRUN_DEFAULT_EPOCH = 2446046
#: 超神阈值（日）：俗传"超神九日以上置闰"；docs/10 §4.3 标定 9，12 即失效
ZHIRUN_DEFAULT_THRESHOLD = 9

#: 别名归一：字段注释/早期代码里出现过的写法，统一收进规范值
_ALIAS: dict[str, dict[str, str]] = {
    "day_divide": {"midnight": "zi00", "late_zi": "zi23", "early_zi": "zi23"},
    "year_divide": {"zheng": "lunar", "chunjie": "lunar", "spring": "lichun"},
    "qimen_method": {"chaibu_fa": "chaibu", "zhirun_fa": "zhirun"},
}


def _norm(field_name: str, value: str, allowed: Mapping[str, str]) -> str:
    v = str(value).strip()
    v = _ALIAS.get(field_name, {}).get(v, v)
    if v not in allowed:
        raise ValueError(
            f"{field_name} 只能是 {sorted(allowed)} 之一，收到：{value!r}"
            f"（合法值含义：{allowed}）"
        )
    return v


def _norm_shan(field_name: str, value: object) -> str | None:
    """坐山/朝向：只认二十四山之一；允许"乾山""巽向"这种带后缀的写法。"""
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise TypeError(f"{field_name} 必须是二十四山之一的字符串，收到：{value!r}")
    v = value.strip()
    if v in SHAN24:
        return v
    if len(v) == 2 and v[0] in SHAN24 and v[1] in ("山", "向"):
        return v[0]
    raise ValueError(
        f"{field_name} 只能是二十四山之一（{'、'.join(SHAN24)}），收到：{value!r}"
        "（玄空飞星没有坐向就排不出宅盘，也就不评吉凶）"
    )


@dataclass(frozen=True)
class Options:
    """一次排盘用到的全部流派开关。

    >>> Options().describe()["四化表"]
    'quanshu'

    >>> Options(mutagen_table="tianxiang_ji").mutagen("庚")
    ('太阳', '武曲', '天同', '天相')
    """

    #: 四化表（EXP1）
    mutagen_table: str = "quanshu"
    #: 单干覆盖：{干: (禄, 权, 科, 忌)}，优先级高于 mutagen_table
    mutagen_override: Mapping[str, tuple[str, str, str, str]] = field(default_factory=dict)
    #: 斗君方案（EXP2）
    doujun_scheme: str = "B"
    #: 奇门定局法（EXP3）
    qimen_method: str = "chaibu"
    #: 置闰参数（仅 qimen_method="zhirun" 生效；缺一都会静默产生不同的盘）
    zhirun_epoch: int = ZHIRUN_DEFAULT_EPOCH
    zhirun_threshold: int = ZHIRUN_DEFAULT_THRESHOLD
    #: 换日口径（EXP4）
    day_divide: str = "zi23"
    #: 换年口径
    year_divide: str = "lichun"
    #: 坐山（二十四山之一，如 "乾"；None = 不提供 → 玄空只出时间盘、不评吉凶）
    shan: str | None = None
    #: 朝向（None 且给了坐山时，由排盘层按"对宫"推导）
    xiang: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "mutagen_table",
                           _norm("mutagen_table", self.mutagen_table, MUTAGEN_TABLES))
        object.__setattr__(self, "doujun_scheme",
                           _norm("doujun_scheme", self.doujun_scheme, DOUJUN_SCHEMES))
        object.__setattr__(self, "qimen_method",
                           _norm("qimen_method", self.qimen_method, QIMEN_METHODS))
        object.__setattr__(self, "day_divide",
                           _norm("day_divide", self.day_divide, DAY_DIVIDES))
        object.__setattr__(self, "year_divide",
                           _norm("year_divide", self.year_divide, YEAR_DIVIDES))
        if not isinstance(self.zhirun_epoch, int):
            raise ValueError("zhirun_epoch 必须是整数 JDN")
        thr = int(self.zhirun_threshold)
        if not (1 <= thr <= 15):
            raise ValueError(f"zhirun_threshold 必须在 1..15 之间（单位：日），收到：{thr}")
        object.__setattr__(self, "zhirun_threshold", thr)
        for g, quad in dict(self.mutagen_override).items():
            if len(quad) != 4 or not all(isinstance(x, str) for x in quad):
                raise ValueError(f"mutagen_override[{g!r}] 必须是 4 个星名的元组")
        object.__setattr__(self, "mutagen_override", dict(self.mutagen_override))
        object.__setattr__(self, "shan", _norm_shan("shan", self.shan))
        object.__setattr__(self, "xiang", _norm_shan("xiang", self.xiang))

    # ------------------------------------------------------------ 派生
    def mutagen(self, gan: str) -> tuple[str, str, str, str]:
        """取某天干的四化（禄, 权, 科, 忌），先看 override 再看表。"""
        if gan in self.mutagen_override:
            return tuple(self.mutagen_override[gan])  # type: ignore[return-value]
        return MUTAGEN_TABLES[self.mutagen_table][gan]

    def table(self) -> dict[str, tuple[str, str, str, str]]:
        """生效的完整十干四化表。"""
        base = dict(MUTAGEN_TABLES[self.mutagen_table])
        base.update({k: tuple(v) for k, v in self.mutagen_override.items()})  # type: ignore[misc]
        return base

    def replace(self, **kw) -> "Options":
        return replace(self, **kw)

    def describe(self) -> dict[str, object]:
        """回显生效口径（每个输出都必须带这一段）。"""
        return {
            "四化表": self.mutagen_table,
            "四化表说明": MUTAGEN_TABLE_NAMES[self.mutagen_table],
            "四化覆盖": dict(self.mutagen_override),
            "斗君方案": self.doujun_scheme,
            "斗君说明": DOUJUN_SCHEMES[self.doujun_scheme],
            "奇门定局": self.qimen_method,
            "奇门定局说明": QIMEN_METHODS[self.qimen_method],
            "置闰原点JDN": self.zhirun_epoch if self.qimen_method == "zhirun" else None,
            "置闰阈值日": self.zhirun_threshold if self.qimen_method == "zhirun" else None,
            "换日口径": self.day_divide,
            "换年口径": self.year_divide,
            "坐山": self.shan,
            "朝向": self.xiang,
            "坐向说明": ("未提供坐向：玄空飞星只出年月日时四盘，宅盘与吉凶一律不评"
                         if self.shan is None else
                         f"{self.shan}山" + (f"{self.xiang}向" if self.xiang else "（朝向由对宫推导）")),
        }


DEFAULT_OPTIONS = Options()
