"""八字吉凶评估模块（传统断语，规则化）。

对应文档 ``docs/03-四柱八字.md`` **§11 吉凶评估（传统断语）**。

设计约束（与其余各术共用同一契约）
--------------------------------
``evaluate(inst, result=None, options=None) -> dict``

* ``inst``    : ``core.Instant``
* ``result``  : ``arts.bazi(inst)`` 的返回（可为 ``None``，此时内部自算）
* ``options`` : dict 流派开关，见 :data:`OPTION_SCHEMA`

返回键固定为 ``术`` / ``档位`` / ``分值`` / ``分值口径`` / ``条目`` / ``依据`` /
``口径`` / ``说明``。

三条硬纪律
----------
1. **绝不抛异常**：任何缺数据 / 口径非法 / 下游模块异常，一律降级为
   ``档位="无评估"``，原因写进 ``说明``。
2. **每条 ``条目`` 都必须能被表或规则复算**（``依据`` 给出 §11.x 锚点），
   不做"玄学打分"。
3. **不做命运断言**：只输出五行喜忌与格局层面的传统评述，
   不含概率、不含具体事件、不含疾病/寿命/法律/投资/婚配的必然性判断。

分值口径
--------
``分值 = clamp(round(Σ s_i · |w_i| · SCALE), -100, 100)``，其中 ``s_i`` 为
``吉=+1 / 凶=-1 / 中=0``，``|w_i|`` 为条目权重**量级**（方向只由 ``吉凶``
承载，权重本身非负），``SCALE = 40``（§11.9）。上式原样放在返回键
``分值口径`` 里，供界面回显。
``吉凶="中"`` 的条目权重恒为 0，只承担"可复核的信息披露"职责；
它们排在 ``条目`` 末尾，打分项在前（界面默认只展示前 6 条）。
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from .arts import bazi as bazi_chart
from .arts import dayun as dayun_calc
from .arts import wangshuai
from .core import (
    BEI_KE, BEI_SHENG, CANG_GAN, GAN, KE, SHENG, WX_GAN, WX_ZHI, ZHI,
    gz_of, gz_str, shishen,
)

__all__ = [
    "evaluate", "DISCLAIMER", "OPTION_SCHEMA",
    "LING_COEF", "CANG_WEIGHT", "BRANCH_WEIGHT", "STEM_WEIGHT", "WEIGHT_SCHEMES",
    "GRADE_BANDS", "XI_JI", "GE_JU_RULES", "SHISHEN_RULES", "SHENSHA_RULES",
    "DAYUN_COEF", "SCALE", "SCORE_FORMULA", "LEVELS", "score_of", "grade_of",
    "tiaohou", "TIANYI", "LUSHEN", "YANGREN",
]

# =====================================================================
# 0. 常量与元数据
# =====================================================================

#: 固定免责文案（契约要求逐字一致，其余各术共用）
DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

#: 口径开关（§11.10）。``evaluate`` 会把生效值回显到返回的 ``口径`` 里。
OPTION_SCHEMA = {
    "强弱权重": {"默认": "得令0.40/得地0.35/得势0.25",
                 "得地优先": "得令0.30/得地0.50/得势0.20"},
    "从格判定": {"严": "从格须日主全无根且忌方≥5 见",
                 "宽": "从格允许日主有弱根或1点帮扶"},
    "调候": {"用": "中和盘以调候定喜忌（默认）",
             "不用": "中和盘不取调候，喜忌留空"},
}

#: 分值尺度：raw（权重和）→ 分值。§11.9
SCALE = 40.0

#: 吉凶 → 分值符号
SIGN = {"吉": 1.0, "凶": -1.0, "中": 0.0}

#: 分值计算口径（原样回显给界面，让"分值怎么算出来的"可追溯）。
#: 由 ``SCALE`` 动态生成，避免常量改动后文案失同步。
SCORE_FORMULA = (
    f"clamp(round(Σ(吉凶符号×|权重|)×{SCALE:g}), -100, 100)"
)

#: 强弱五档（自上而下匹配，``≥`` 该阈值即落档）。§11.2 表 T-2
GRADE_BANDS: tuple[tuple[float, str], ...] = (
    (0.72, "很强"),
    (0.58, "强"),
    (0.45, "中和"),
    (0.30, "弱"),
    (0.00, "很弱"),
)

#: 月令旺相休囚死 → 得令系数。§11.2 表 T-1
LING_COEF = {"旺": 1.00, "相": 0.75, "休": 0.40, "囚": 0.25, "死": 0.10}

#: 藏干本/中/余气权重。§11.2 表 T-1（⚠️待核实：流派另有 1.0/0.5/0.3 与 0.7/0.2/0.1）
CANG_WEIGHT = {"本气": 0.60, "中气": 0.30, "余气": 0.10}

#: 地支柱位权重（月日最重）。
BRANCH_WEIGHT = {"年支": 0.60, "月支": 1.00, "日支": 1.00, "时支": 0.80}

#: 天干柱位权重（月干透出最有力）。
STEM_WEIGHT = {"年干": 0.60, "月干": 1.00, "时干": 0.80}

#: 得地/得势的归一化分母（使"两根/两透"约等于满分）。
DE_DI_FULL = 1.50
DE_SHI_FULL = 1.80

#: 三元权重方案。§11.2
WEIGHT_SCHEMES = {
    "默认": (0.40, 0.35, 0.25),
    "得地优先": (0.30, 0.50, 0.20),
}

ROLE_NAMES = ("本气", "中气", "余气")
BIJIE = {"比肩", "劫财"}
YIN_XING = {"正印", "偏印"}
SHI_SHANG = {"食神", "伤官"}
CAI = {"正财", "偏财"}
GUAN_SHA = {"正官", "七杀"}

#: 喜忌推导表。§11.3 表 T-3：``档位 → (喜用, 忌神)`` 的五行关系名
XI_JI = {
    "弱": ("印比", "财官食伤"),
    "很弱": ("印比", "财官食伤"),
    "中和": ("调候", "—"),
    "强": ("财官食伤", "印比"),
    "很强": ("财官食伤", "印比"),
}

# ---- 神煞表（§11.6 表 T-7，数据源 docs/03 §2.11）----------------------
#: 天乙贵人（以日干起）
TIANYI = {"甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
          "乙": ("子", "申"), "己": ("子", "申"),
          "丙": ("亥", "酉"), "丁": ("亥", "酉"),
          "壬": ("卯", "巳"), "癸": ("卯", "巳"),
          "辛": ("午", "寅")}
#: 文昌（以日干起）
WENCHANG = {"甲": "巳", "乙": "午", "丙": "申", "戊": "申", "丁": "酉",
            "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"}
#: 禄神（以日干起）
LUSHEN = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
          "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
#: 羊刃 = 禄前一位。⚠️待核实：阴干另说作「乙寅/丁巳/辛申/癸亥」，故阳干稳、阴干可配。
YANGREN = {"甲": "卯", "乙": "辰", "丙": "午", "丁": "未", "戊": "午",
           "己": "未", "庚": "酉", "辛": "戌", "壬": "子", "癸": "丑"}
#: 三合局 → 桃花 / 驿马 / 华盖 / 将星 / 劫煞（以日支、年支起）
SANHE_GROUP = {"寅": 0, "午": 0, "戌": 0,
               "申": 1, "子": 1, "辰": 1,
               "巳": 2, "酉": 2, "丑": 2,
               "亥": 3, "卯": 3, "未": 3}
TAOHUA = ("卯", "酉", "午", "子")
YIMA = ("申", "寅", "亥", "巳")
HUAGAI = ("戌", "辰", "丑", "未")
JIANGXING = ("午", "子", "酉", "卯")
JIESHA = ("亥", "巳", "寅", "申")

#: 神煞吉凶与权重。§11.6 表 T-7
SHENSHA_RULES: tuple[tuple[str, str, float, str], ...] = (
    ("天乙贵人", "吉", 0.25, "docs/03 §11.6 表 T-7"),
    ("文昌", "吉", 0.15, "docs/03 §11.6 表 T-7"),
    ("禄神", "吉", 0.20, "docs/03 §11.6 表 T-7"),
    ("将星", "吉", 0.10, "docs/03 §11.6 表 T-7"),
    ("月德贵人", "吉", 0.10, "docs/03 §11.6 表 T-7"),
    ("华盖", "中", 0.00, "docs/03 §11.6 表 T-7"),
    ("驿马", "中", 0.00, "docs/03 §11.6 表 T-7"),
    ("桃花", "中", 0.00, "docs/03 §11.6 表 T-7"),
    ("劫煞", "凶", 0.15, "docs/03 §11.6 表 T-7"),
    ("旬空", "凶", 0.20, "docs/03 §11.6 表 T-7"),
)

#: 月德贵人：寅午戌月→丙、申子辰月→壬、亥卯未月→甲、巳酉丑月→庚
YUEDE = {"寅": "丙", "午": "丙", "戌": "丙",
         "申": "壬", "子": "壬", "辰": "壬",
         "亥": "甲", "卯": "甲", "未": "甲",
         "巳": "庚", "酉": "庚", "丑": "庚"}

#: 十神吉凶规则表。§11.5 表 T-6
#: (规则名, 吉凶, 权重, 依据) —— 命中条件在 :func:`_shishen_items` 里逐条实现
SHISHEN_RULES: tuple[tuple[str, str, float, str], ...] = (
    ("正官得用", "吉", 0.60, "docs/03 §11.5 表 T-6"),
    ("七杀有制", "吉", 0.50, "docs/03 §11.5 表 T-6"),
    ("七杀无制", "凶", 0.60, "docs/03 §11.5 表 T-6"),
    ("官杀混杂", "凶", 0.50, "docs/03 §11.5 表 T-6"),
    ("食神生财", "吉", 0.40, "docs/03 §11.5 表 T-6"),
    ("伤官配印", "吉", 0.40, "docs/03 §11.5 表 T-6"),
    ("伤官见官", "凶", 0.60, "docs/03 §11.5 表 T-6"),
    ("枭印夺食", "凶", 0.45, "docs/03 §11.5 表 T-6"),
    ("食伤泄秀", "吉", 0.35, "docs/03 §11.5 表 T-6"),
    ("财多身弱", "凶", 0.50, "docs/03 §11.5 表 T-6"),
    ("比劫夺财", "凶", 0.40, "docs/03 §11.5 表 T-6"),
    ("印多为忌", "凶", 0.30, "docs/03 §11.5 表 T-6"),
    ("日支逢冲", "凶", 0.40, "docs/03 §11.5 表 T-6"),
    ("月支逢冲", "凶", 0.35, "docs/03 §11.5 表 T-6"),
    ("日支逢合", "吉", 0.20, "docs/03 §11.5 表 T-6"),
)

#: 格局条件表。§11.4 表 T-5（顺序即判定优先级，从格/化格优先于正格）
GE_JU_RULES: tuple[str, ...] = (
    # 顺序即实际判定顺序（见 _ge_ju）：从格内部先判「从弱」再判「从强」，
    # 两者条件几乎互斥（一个要忌方成势、一个要财官近乎为零）。
    "化气格", "从弱格", "从强格", "建禄格", "羊刃格", "月劫格",
    "正官格", "七杀格", "正财格", "偏财格", "食神格", "伤官格", "印绶格",
)

#: 正格八格：月支本气十神 → 格名。§11.4
BEN_QI_GE = {
    "正官": "正官格", "七杀": "七杀格",
    "正财": "正财格", "偏财": "偏财格",
    "食神": "食神格", "伤官": "伤官格",
    "正印": "印绶格", "偏印": "印绶格",
    "比肩": "建禄格", "劫财": "月劫格",
}

#: 天干五合 → 化神五行。§11.4 化气格
HEHUA = {("甲", "己"): "土", ("乙", "庚"): "金", ("丙", "辛"): "水",
         ("丁", "壬"): "木", ("戊", "癸"): "火"}
#: 合化成立时对月令的要求：月令五行 ∈ {化神, 生化神者}
HEHUA_ALLOW = {"土": {"土", "火"}, "金": {"金", "土"}, "水": {"水", "金"},
               "木": {"木", "水"}, "火": {"火", "木"}}

#: 大运吉凶权重。§11.8 表 T-8（三步各 0.10，合计不超过 0.30）
DAYUN_COEF = 0.10
DAYUN_STEPS = 3

#: 档位阈值。§11.9 表 T-9
#: 与全术统一五档对齐（Lead 侧按分值重算，避免两边各说一套）：
#: ``≥50 大吉 / 20..49 吉 / -19..19 平 / -49..-20 凶 / ≤-50 大凶``。
LEVELS: tuple[tuple[int, str], ...] = (
    (50, "大吉"), (20, "吉"), (-19, "平"), (-49, "凶"), (-10 ** 9, "大凶"),
)

#: 五行列表顺序（用于输出稳定排序）
WUXING = ("木", "火", "土", "金", "水")


# =====================================================================
# 1. 小工具
# =====================================================================

def _opt(options: Any, key: str, default: str, allowed: Iterable[str]) -> str:
    """读取口径开关；非法值静默回落到默认（绝不抛异常）。"""
    allowed = tuple(allowed)
    try:
        if options is None:
            return default
        if isinstance(options, Mapping):
            val = options.get(key, default)
        else:
            val = getattr(options, key, default)
    except Exception:
        return default
    return val if val in allowed else default


def _bie_sheng(wx: str) -> str:
    """克我者（如 木 → 金）。"""
    return BEI_KE[wx]


def _sheng_wo(wx: str) -> str:
    """生我者（如 木 → 水）。"""
    return BEI_SHENG[wx]


def _zhi_chong(a: str, b: str) -> bool:
    """地支六冲：索引差 6（子午/丑未/寅申/卯酉/辰戌/巳亥）。"""
    return (ZHI.index(a) - ZHI.index(b)) % 12 == 6


def _zhi_he(a: str, b: str) -> bool:
    """地支六合：索引和 ≡ 1 (mod 12)（子丑/寅亥/卯戌/辰酉/巳申/午未）。"""
    return (ZHI.index(a) + ZHI.index(b)) % 12 == 1


def score_of(items: Sequence[Mapping[str, Any]]) -> int:
    """条目 → 分值。``clamp(round(Σ sign·|w| · SCALE), ±100)``。§11.9

    ``权重`` 一律是**量级（非负）**，方向完全由 ``吉凶`` 决定——所以这里取
    ``abs`` 是防御：历史上出现过「凶 + 负权重」双重取负把凶判成吉的 bug。
    """
    raw = 0.0
    for it in items:
        raw += SIGN[it["吉凶"]] * abs(float(it["权重"]))
    val = int(round(raw * SCALE))
    return max(-100, min(100, val))


def grade_of(score: int) -> str:
    """分值 → 档位。§11.9 表 T-9"""
    for low, name in LEVELS:
        if score >= low:
            return name
    return "大凶"


def _item(name: str, value: str, luck: str, weight: float, basis: str) -> dict:
    """构造一条可复核条目。

    ``权重`` 统一取量级（非负），方向由 ``吉凶`` 承载；``吉凶="中"`` 的条目
    权重强制为 0——保证"中"只是信息披露，不参与打分（不变式，由本函数唯一入口保证）。
    """
    return {"项": name, "值": value, "吉凶": luck,
            "权重": 0.0 if luck == "中" else abs(float(weight)),
            "依据": basis}


# =====================================================================
# 2. §11.2 日主强弱量化（得令 / 得地 / 得势）
# =====================================================================

def _strength(chart: Mapping[str, Any], scheme: str) -> dict:
    """三分法量化日主强弱。

    得令 = 月令旺相休囚死系数；
    得地 = Σ 藏干(本/中/余)×柱位，比劫根计满、印根×0.6，除以 :data:`DE_DI_FULL` 归一；
    得势 = Σ 天干(年月时)×柱位，比劫计满、印×0.8，除以 :data:`DE_SHI_FULL` 归一。
    """
    pillars = chart["四柱"]
    day_gan = chart["日主"]
    day_wx = chart["日主五行"]
    month_zhi = chart["月令"]
    month_wx = chart["月令五行"]

    ling_state = wangshuai(day_wx, month_wx)
    de_ling = LING_COEF[ling_state]

    # ---- 得地：地支通根 ----
    roots: list[dict] = []
    di_raw = 0.0
    for pos, key in (("年支", "年柱"), ("月支", "月柱"),
                     ("日支", "日柱"), ("时支", "时柱")):
        zhi = pillars[key][1]
        bw = BRANCH_WEIGHT[pos]
        for i, cg in enumerate(CANG_GAN[zhi]):
            role = ROLE_NAMES[min(i, 2)]
            cwx = WX_GAN[cg]
            if cwx == day_wx:
                kind, ratio = "比劫根", 1.0
            elif _sheng_wo(day_wx) == cwx:
                kind, ratio = "印根", 0.6
            else:
                continue
            val = CANG_WEIGHT[role] * bw * ratio
            di_raw += val
            roots.append({"位": pos, "支": zhi, "藏干": cg, "class": role,
                          "类型": kind, "值": round(val, 4)})
    de_di = min(1.0, di_raw / DE_DI_FULL)

    # ---- 得势：天干帮扶 ----
    stems: list[dict] = []
    shi_raw = 0.0
    for pos, key in (("年干", "年柱"), ("月干", "月柱"), ("时干", "时柱")):
        gan = pillars[key][0]
        gw = STEM_WEIGHT[pos]
        gwx = WX_GAN[gan]
        if gwx == day_wx:
            kind, ratio = "比劫", 1.0
        elif _sheng_wo(day_wx) == gwx:
            kind, ratio = "印", 0.8
        else:
            continue
        val = gw * ratio
        shi_raw += val
        stems.append({"位": pos, "干": gan, "类型": kind, "值": round(val, 4)})
    de_shi = min(1.0, shi_raw / DE_SHI_FULL)

    w1, w2, w3 = WEIGHT_SCHEMES[scheme]
    total = w1 * de_ling + w2 * de_di + w3 * de_shi
    grade = GRADE_BANDS[-1][1]
    for low, name in GRADE_BANDS:
        if total >= low:
            grade = name
            break

    return {
        "得令": round(de_ling, 4), "得地": round(de_di, 4), "得势": round(de_shi, 4),
        "强弱分": round(total, 4), "档": grade,
        "月令旺衰": ling_state, "根": roots, "帮扶": stems,
        "权重": [w1, w2, w3], "得地原始": round(di_raw, 4), "得势原始": round(shi_raw, 4),
    }


# =====================================================================
# 3. §11.3 调候与扶抑取用
# =====================================================================

#: 月支 → 寒暖燥湿（§11.3 表 T-4 的第一维）
SEASON = {}
for _z in "亥子丑":
    SEASON[_z] = "寒"
for _z in "寅卯辰":
    SEASON[_z] = "温"
for _z in "巳午未":
    SEASON[_z] = "暖"
for _z in "申酉戌":
    SEASON[_z] = "凉"

#: 寒暖基调 → 调候五行基调（寒需火暖、暖需水润、温喜火发荣、凉喜火炼金）
SEASON_BASE = {"寒": "火", "温": "火", "暖": "水", "凉": "火"}


def tiaohou(day_gan: str, month_zhi: str) -> str:
    """调候用神（五行）。

    规则化版本（§11.3 表 T-4，**10 天干 × 12 月 = 120 格全部由本函数生成**）：

    1. 由月支定寒暖基调：寒(亥子丑)→火、温(寅卯辰)→火、暖(巳午未)→水、凉(申酉戌)→火；
    2. 若基调五行恰等于日干五行（"以火济火"无意义），改用**生该基调者**引通；
    3. 其余情形直接取基调。

    ⚠️待核实：本表是规则化近似，非《穷通宝鉴》逐条原文；流派差异见 docs/10。
    """
    base = SEASON_BASE[SEASON[month_zhi]]
    if WX_GAN[day_gan] == base:
        base = _sheng_wo(base)
    return base


def _xiji(day_gan: str, day_wx: str, grade: str, month_zhi: str,
          use_tiaohou: bool) -> dict:
    """扶抑取用：输出喜用五行 / 忌神五行（两者必然互斥）。"""
    if grade in ("弱", "很弱"):
        yin = _sheng_wo(day_wx)                 # 印
        xi = [yin, day_wx]                      # 印 + 比劫
        ji = [SHENG[day_wx], KE[day_wx], _bie_sheng(day_wx)]
        mode = "扶抑·弱者喜印比"
    elif grade in ("强", "很强"):
        xi = [SHENG[day_wx], KE[day_wx], _bie_sheng(day_wx)]   # 食伤/财/官杀
        ji = [_sheng_wo(day_wx), day_wx]                       # 印/比劫
        mode = "扶抑·强者喜财官食伤"
    else:
        if not use_tiaohou:
            return {"喜用": [], "忌神": [], "取用方式": "中和·不取调候（喜忌留空）",
                    "调候": None}
        th = tiaohou(day_gan, month_zhi)
        mode = "调候·中和盘以调候为用"
        # 喜 = 调候五行；忌 = 克调候者。两者必不同五行 → 天然互斥。
        return {"喜用": [th], "忌神": [_bie_sheng(th)],
                "取用方式": mode, "调候": th}

    def _uniq(seq: Sequence[str]) -> list[str]:
        out: list[str] = []
        for w in seq:
            if w not in out:
                out.append(w)
        return out

    xi, ji = _uniq(xi), _uniq(ji)
    # 互斥保证（理论上不会触发，防御式保留）
    ji = [w for w in ji if w not in xi]
    return {"喜用": xi, "忌神": ji, "取用方式": mode, "调候": None}


# =====================================================================
# 4. §11.4 传统格局判定（规则化，顺序即优先级）
# =====================================================================

def _ten_god_counts(chart: Mapping[str, Any]) -> dict[str, int]:
    """十神计数：3 个天干（不含日干）+ 4 柱藏干。"""
    counts = {k: 0 for k in
              ("比肩", "劫财", "食神", "伤官", "正财", "偏财",
               "正官", "七杀", "正印", "偏印")}
    for pos, ss in chart["天干十神"].items():
        if pos == "日干":
            continue
        counts[ss] = counts.get(ss, 0) + 1
    for ss_list in chart["藏干十神"].values():
        for ss in ss_list:
            counts[ss] = counts.get(ss, 0) + 1
    return counts


def _ge_ju(chart: Mapping[str, Any], strength: Mapping[str, Any],
           counts: Mapping[str, int], strict_cong: bool) -> dict:
    """格局判定。返回 ``{"主格","候选","依据","条件"}``，互斥性由优先级保证。"""
    pillars = chart["四柱"]
    day_gan = chart["日主"]
    month_zhi = chart["月令"]
    month_wx = chart["月令五行"]
    notes: list[str] = []
    candidates: list[str] = []

    def _sum(keys: Iterable[str]) -> int:
        return sum(counts.get(k, 0) for k in keys)

    bang = _sum(BIJIE)          # 比劫
    yin = _sum(YIN_XING)        # 印
    yinbi = bang + yin
    shi_shang = _sum(SHI_SHANG)
    cai = _sum(CAI)
    guan_sha = _sum(GUAN_SHA)

    # ---- (1) 化气格 ----
    # 成立条件（两步，任一即可）：
    #   真化：月令本气五行 == 化神五行；
    #   假化：月令五行属「化神或生化神者」，且化神四干透出。
    # ⚠️待核实：化气格流派条件极多（还有"日支不受伤""无争合"等），此处只取最硬的两条。
    all_gans = [pillars["年柱"][0], pillars["月柱"][0],
                pillars["日柱"][0], pillars["时柱"][0]]
    other_gans = [pillars["月柱"][0], pillars["时柱"][0], pillars["年柱"][0]]
    for g in other_gans:
        key = (day_gan, g) if (day_gan, g) in HEHUA else (g, day_gan)
        if key not in HEHUA:
            continue
        hua = HEHUA[key]
        ben_qi_wx = WX_GAN[CANG_GAN[month_zhi][0]]
        zhen = ben_qi_wx == hua
        jia = month_wx in HEHUA_ALLOW[hua] and hua in [WX_GAN[x] for x in all_gans]
        if zhen or jia:
            kind = "真化" if zhen else "假化"
            notes.append(f"日干{day_gan}与{g}相合，化神{hua}；月令{month_zhi}本气{ben_qi_wx}、"
                         f"月令五行{month_wx}、化神{'透干' if hua in [WX_GAN[x] for x in all_gans] else '不透'} "
                         f"→ 化气格（{kind}）")
            return {"主格": "化气格", "候选": ["化气格"], "依据": notes,
                    "条件": f"{key[0]}{key[1]}合化{hua}，{kind}，月令{month_zhi}"}
        candidates.append("化气格(未成立)")

    # ---- (2) 从格 ----
    de_di_raw = float(strength["得地原始"])
    bang_gan = sum(1 for s in strength["帮扶"] if s["类型"] == "比劫")
    yin_gan = sum(1 for s in strength["帮扶"] if s["类型"] == "印")
    score = float(strength["强弱分"])
    if strict_cong:
        cong_ruo = de_di_raw == 0 and (bang_gan + yin_gan) == 0 and (
            cai + guan_sha + shi_shang) >= 5
        cong_qiang = score >= 0.80 and (cai + guan_sha) == 0 and yinbi >= 5
    else:
        cong_ruo = de_di_raw < 0.20 and (bang_gan + yin_gan) <= 1 and (
            cai + guan_sha + shi_shang) >= 4
        cong_qiang = score >= 0.72 and (cai + guan_sha) <= 1 and yinbi >= 4
    if cong_ruo:
        notes.append(f"日主支无有效根、天干无帮扶，财官食伤共 {cai + guan_sha + shi_shang} 见"
                     f" → 从弱格（{'严' if strict_cong else '宽'}口径）")
        return {"主格": "从弱格", "候选": ["从弱格"], "依据": notes,
                "条件": "无根无帮扶 + 忌方成势"}
    if cong_qiang:
        notes.append(f"强弱分 {score} ≥ 门槛、无财官、印比 {yinbi} 见 → 从强格"
                     f"（{'严' if strict_cong else '宽'}口径）")
        return {"主格": "从强格", "候选": ["从强格"], "依据": notes,
                "条件": "印比成势 + 无财官破格"}

    # ---- (3) 建禄 / 羊刃 / 月劫 ----
    if month_zhi == LUSHEN[day_gan]:
        return {"主格": "建禄格", "候选": ["建禄格"], "依据":
                [f"月支{month_zhi} = 日干{day_gan}之禄 → 建禄格"],
                "条件": f"月支 == 禄神({LUSHEN[day_gan]})"}
    if month_zhi == YANGREN[day_gan]:
        name = "羊刃格" if GAN.index(day_gan) % 2 == 0 else "月劫格"
        notes.append(f"月支{month_zhi} = 日干{day_gan}之刃"
                     f"（{'阳干取刃' if name == '羊刃格' else '阴干按禄前一位，⚠️待核实'}）")
        return {"主格": name, "候选": [name], "依据": notes,
                "条件": f"月支 == 刃位({YANGREN[day_gan]})"}

    # ---- (4) 八正格：月支本气十神 ----
    ben_qi = CANG_GAN[month_zhi][0]
    ben_ss = shishen(day_gan, ben_qi)
    ge = BEN_QI_GE.get(ben_ss, "印绶格")
    notes.append(f"月支{month_zhi}本气{ben_qi}，对日干{day_gan}为{ben_ss} → {ge}")

    if ge == "七杀格":
        if _sum(SHI_SHANG) >= 1:
            notes.append("有食伤制杀 → 七杀有制")
        elif _sum(YIN_XING) >= 1:
            notes.append("有印化杀 → 杀印相生")
        else:
            notes.append("无食伤制、无印化 → 七杀无制")
    if ge == "伤官格":
        if _sum(GUAN_SHA) >= 1:
            notes.append("伤官与官杀并见 → 伤官见官")
        if _sum(YIN_XING) >= 1:
            notes.append("伤官见印 → 伤官配印")
    if ge == "印绶格" and counts.get("偏印", 0) >= 1 and counts.get("食神", 0) >= 1:
        notes.append("偏印与食神并见 → 枭印夺食")
    if _sum(GUAN_SHA) >= 2 and counts.get("正官", 0) >= 1 and counts.get("七杀", 0) >= 1:
        notes.append("正官七杀并见 → 官杀混杂")

    # 建禄/月劫的两种口径：严格取「月支 == 临官禄位 / 刃位」，广义取「月支本气与
    # 日干同类」。广义口径会把 己丑(己之墓)、乙未 之类也叫建禄，标出来供核对。
    if ge == "建禄格" and month_zhi != LUSHEN[day_gan]:
        notes.append(f"广义建禄：月支{month_zhi}本气为比肩但非临官禄位"
                     f"（{day_gan}禄在{LUSHEN[day_gan]}）⚠️待核实")
    if ge == "月劫格" and month_zhi != YANGREN[day_gan]:
        notes.append(f"广义月劫：月支{month_zhi}本气为劫财但非刃位"
                     f"（{day_gan}刃在{YANGREN[day_gan]}）⚠️待核实")

    candidates.insert(0, ge)
    return {"主格": ge, "候选": candidates, "依据": notes,
            "条件": f"月支本气十神 = {ben_ss}"}


# =====================================================================
# 5. §11.5 十神吉凶条目 + §11.6 神煞条目
# =====================================================================

def _pos_of(items: Sequence[Mapping[str, Any]], key: str, val: str) -> list[str]:
    return [i["位"] for i in items if i[key] == val]


def _shishen_items(chart: Mapping[str, Any], strength: Mapping[str, Any],
                   xiji: Mapping[str, Any], counts: Mapping[str, int],
                   ge: Mapping[str, Any]) -> list[dict]:
    """十神组合的传统评述。每条命中都给出可复算的计数依据。§11.5 表 T-6"""
    out: list[dict] = []
    grade = strength["档"]
    c = counts
    guan, sha = c["正官"], c["七杀"]
    shi, shang = c["食神"], c["伤官"]
    zheng_yin, pian_yin = c["正印"], c["偏印"]
    zheng_cai, pian_cai = c["正财"], c["偏财"]
    bang = c["比肩"] + c["劫财"]

    if guan >= 1 and grade in ("中和", "强", "很强") and shang == 0:
        out.append(_item("正官得用", f"正官{guan}见（无伤官破）",
                         "吉", 0.60, "docs/03 §11.5 表 T-6"))
    if sha >= 1:
        if shi + zheng_yin + pian_yin >= 1:
            out.append(_item("七杀有制",
                             f"七杀{sha}见，食伤{shi}、印{zheng_yin + pian_yin}可制化",
                             "吉", 0.50, "docs/03 §11.5 表 T-6"))
        else:
            out.append(_item("七杀无制", f"七杀{sha}见，无食伤制、无印化",
                             "凶", 0.60, "docs/03 §11.5 表 T-6"))
    if guan >= 1 and sha >= 1:
        out.append(_item("官杀混杂", f"正官{guan}、七杀{sha}并见",
                         "凶", 0.50, "docs/03 §11.5 表 T-6"))
    if shi >= 1 and (zheng_cai + pian_cai) >= 1:
        out.append(_item("食神生财", f"食神{shi}、财{zheng_cai + pian_cai}相生",
                         "吉", 0.40, "docs/03 §11.5 表 T-6"))
    if shang >= 1 and guan >= 1:
        out.append(_item("伤官见官", f"伤官{shang}与正官{guan}并见",
                         "凶", 0.60, "docs/03 §11.5 表 T-6"))
    if shang >= 1 and (zheng_yin + pian_yin) >= 1:
        out.append(_item("伤官配印",
                         f"伤官{shang}、印{zheng_yin + pian_yin}并见",
                         "吉", 0.40, "docs/03 §11.5 表 T-6"))
    if pian_yin >= 1 and shi >= 1 and (zheng_cai + pian_cai) == 0:
        out.append(_item("枭印夺食", f"偏印{pian_yin}、食神{shi}并见且无财制印",
                         "凶", 0.45, "docs/03 §11.5 表 T-6"))
    if grade in ("强", "很强") and (shi + shang) >= 1:
        out.append(_item("食伤泄秀", f"身{grade}，食伤{shi + shang}可泄",
                         "吉", 0.35, "docs/03 §11.5 表 T-6"))
    if (zheng_cai + pian_cai) >= 2 and grade in ("弱", "很弱"):
        out.append(_item("财多身弱",
                         f"财{zheng_cai + pian_cai}见而日主{grade}",
                         "凶", 0.50, "docs/03 §11.5 表 T-6"))
    if bang >= 2 and (zheng_cai + pian_cai) >= 1:
        out.append(_item("比劫夺财", f"比劫{bang}、财{zheng_cai + pian_cai}",
                         "凶", 0.40, "docs/03 §11.5 表 T-6"))
    if (zheng_yin + pian_yin) >= 2 and grade in ("强", "很强"):
        out.append(_item("印多为忌",
                         f"印{zheng_yin + pian_yin}见而日主{grade}",
                         "凶", 0.30, "docs/03 §11.5 表 T-6"))

    # ---- 刑冲合害：只看日支 / 月支 ----
    pillars = chart["四柱"]
    day_zhi = pillars["日柱"][1]
    month_zhi = chart["月令"]
    others = [pillars["年柱"][1], pillars["月柱"][1], pillars["时柱"][1]]
    chong_day = [z for z in others if _zhi_chong(z, day_zhi)]
    chong_month = [z for z in others if _zhi_chong(z, month_zhi)]
    he_day = [z for z in others if _zhi_he(z, day_zhi)]
    if chong_day:
        out.append(_item("日支逢冲", f"日支{day_zhi}被{'/'.join(chong_day)}冲",
                         "凶", 0.40, "docs/03 §11.5 表 T-6"))
    if chong_month and month_zhi not in [pillars["日柱"][1]]:
        out.append(_item("月支逢冲", f"月支{month_zhi}被{'/'.join(chong_month)}冲",
                         "凶", 0.35, "docs/03 §11.5 表 T-6"))
    if he_day and not chong_day:
        out.append(_item("日支逢合", f"日支{day_zhi}与{'/'.join(he_day)}六合",
                         "吉", 0.20, "docs/03 §11.5 表 T-6"))
    return out


def _shen_sha_hits(chart: Mapping[str, Any]) -> list[tuple[str, str, list[str]]]:
    """神煞命中表：``[(名称, 命中支, [落位...])]``。§11.6 表 T-7 数据源 docs/03 §2.11"""
    pillars = chart["四柱"]
    day_gan = chart["日主"]
    month_zhi = chart["月令"]
    pos_zhi = {"年支": pillars["年柱"][1], "月支": pillars["月柱"][1],
               "日支": pillars["日柱"][1], "时支": pillars["时柱"][1]}
    hits: list[tuple[str, str, list[str]]] = []

    def _scan(name: str, targets: Sequence[str]) -> None:
        for t in targets:
            where = [p for p, z in pos_zhi.items() if z == t]
            if where:
                hits.append((name, t, where))

    _scan("天乙贵人", TIANYI[day_gan])
    _scan("文昌", [WENCHANG[day_gan]])
    _scan("禄神", [LUSHEN[day_gan]])
    _scan("羊刃", [YANGREN[day_gan]])
    for basis in (pillars["日柱"][1], pillars["年柱"][1]):
        g = SANHE_GROUP[basis]
        _scan("桃花", [TAOHUA[g]])
        _scan("驿马", [YIMA[g]])
        _scan("华盖", [HUAGAI[g]])
        _scan("将星", [JIANGXING[g]])
        _scan("劫煞", [JIESHA[g]])
    de = YUEDE[month_zhi]
    gan_pos = {"年干": pillars["年柱"][0], "月干": pillars["月柱"][0],
               "时干": pillars["时柱"][0]}
    where = [p for p, gg in gan_pos.items() if gg == de]
    if where:
        hits.append(("月德贵人", de, where))

    kong = tuple(chart["旬空"]["日柱"])
    for pos, z in pos_zhi.items():
        if z in kong:
            hits.append(("旬空", z, [pos]))
    # 同神煞多名同支去重
    seen: dict[tuple[str, str], tuple[str, str, list[str]]] = {}
    for name, z, where in hits:
        key = (name, z)
        if key in seen:
            merged = sorted(set(seen[key][2]) | set(where))
            seen[key] = (name, z, merged)
        else:
            seen[key] = (name, z, where)
    return list(seen.values())


def _shensha_items(chart: Mapping[str, Any], strength: Mapping[str, Any]) -> list[dict]:
    """神煞条目。羊刃按身强弱改判（帮身/助凶）。§11.6 表 T-7"""
    table = {name: (luck, w, basis) for name, luck, w, basis in SHENSHA_RULES}
    out: list[dict] = []
    for name, zhi, where in _shen_sha_hits(chart):
        if name == "羊刃":
            if strength["档"] in ("弱", "很弱"):
                out.append(_item("羊刃帮身", f"羊刃{zhi}（{'/'.join(where)}）扶弱",
                                 "吉", 0.10, "docs/03 §11.6 表 T-7"))
            else:
                out.append(_item("羊刃助凶", f"羊刃{zhi}（{'/'.join(where)}）日主已不弱",
                                 "凶", 0.20, "docs/03 §11.6 表 T-7"))
            continue
        luck, w, basis = table[name]
        out.append(_item(name, f"{zhi}（{'/'.join(where)}）", luck, w, basis))
    return out


# =====================================================================
# 6. §11.7 大运吉凶
# =====================================================================

def _dayun_items(chart: Mapping[str, Any], xiji: Mapping[str, Any]) -> list[dict]:
    """前三步大运：用神到位吉、忌神到位凶、其余中。§11.8 表 T-8"""
    xi = set(xiji.get("喜用") or [])
    ji = set(xiji.get("忌神") or [])
    pill = chart["四柱"]
    day_zhi = pill["日柱"][1]
    out: list[dict] = []
    dy = chart.get("大运") or {}
    steps = (dy.get("大运") or [])[:DAYUN_STEPS]
    for st in steps:
        gz = st["干支"]
        gan, zhi = gz[0], gz[1]
        gwx, zwx = WX_GAN[gan], WX_ZHI[zhi]
        good = (gwx in xi) + (zwx in xi)
        bad = (gwx in ji) + (zwx in ji)
        if good > bad:
            luck, val, w = "吉", f"{gz}：{gwx}{zwx}属用神，用神到位", DAYUN_COEF
        elif bad > good:
            luck, val, w = "凶", f"{gz}：{gwx}{zwx}属忌神，忌神到位", DAYUN_COEF
        else:
            luck, val, w = "中", f"{gz}：用忌混杂或无涉，平", 0.0
        extra = []
        if _zhi_chong(zhi, day_zhi):
            extra.append("冲日支")
        if _zhi_he(zhi, day_zhi):
            extra.append("合日支")
        if zhi in YIMA[SANHE_GROUP[pill["日柱"][1]]]:
            extra.append("驿马")
        if extra:
            val += "；" + "、".join(extra)
        out.append(_item(f"大运{st['序']} {gz}", val, luck, w,
                         "docs/03 §11.8 表 T-8"))
    return out


def _liunian_items(chart: Mapping[str, Any], xiji: Mapping[str, Any],
                   start_year: int) -> list[dict]:
    """起运首年流年一条（不做事件推断）。§11.8"""
    xi, ji = set(xiji.get("喜用") or []), set(xiji.get("忌神") or [])
    gz = gz_str(_year_gz_index(start_year))
    gwx, zwx = WX_GAN[gz[0]], WX_ZHI[gz[1]]
    good = (gwx in xi) + (zwx in xi)
    bad = (gwx in ji) + (zwx in ji)
    if good > bad:
        luck, weight = "吉", DAYUN_COEF
    elif bad > good:
        luck, weight = "凶", DAYUN_COEF
    else:
        luck, weight = "中", 0.0        # 「中」权重恒 0（不参与打分）
    return [_item(f"流年{start_year} {gz}",
                  f"{gwx}{zwx}与喜忌比较：用{good}、忌{bad}",
                  luck, weight, "docs/03 §11.8 表 T-8")]


def _year_gz_index(year: int) -> int:
    """公历年 → 年柱六十甲子序号（``(Y-4)`` 映射，docs/03 §3.5）。"""
    return (year - 4) % 60


# =====================================================================
# 7. 契约入口
# =====================================================================

def _no_eval(reason: str, options: Any = None) -> dict:
    return {
        "术": "八字",
        "档位": "无评估",
        "分值": 0,
        "分值口径": SCORE_FORMULA,
        "条目": [],
        "依据": [f"docs/03 §11 无法评估：{reason}"],
        "口径": _kou_jing(options),
        "说明": f"无评估：{reason}。{DISCLAIMER}",
    }


def _kou_jing(options: Any) -> dict:
    return {
        "强弱权重": _opt(options, "强弱权重", "默认", WEIGHT_SCHEMES),
        "从格判定": _opt(options, "从格判定", "严", ("严", "宽")),
        "调候": _opt(options, "调候", "用", ("用", "不用")),
    }


def evaluate(inst: Any, result: Any = None, options: Any = None) -> dict:
    """八字吉凶评估（统一契约）。见模块 docstring。"""
    try:
        return _evaluate(inst, result, options)
    except Exception as exc:                      # noqa: BLE001 —— 契约要求绝不抛异常
        return _no_eval(f"评估过程异常（{type(exc).__name__}: {exc}）", options)


def _evaluate(inst: Any, result: Any, options: Any) -> dict:
    kou_jing = _kou_jing(options)
    scheme = kou_jing["强弱权重"]
    strict_cong = kou_jing["从格判定"] == "严"
    use_tiaohou = kou_jing["调候"] == "用"

    # ---- 取盘：优先用传入的 result，其次自算 ----
    if isinstance(result, Mapping) and "四柱" in result:
        chart = result
    elif inst is None:
        if result is None:
            return _no_eval("未提供出生时刻 inst 且未传入 result", options)
        return _no_eval("传入的 result 缺少「四柱」字段", options)
    else:
        chart = bazi_chart(inst)
    if not isinstance(chart, Mapping) or "四柱" not in chart:
        return _no_eval("排盘结果缺少四柱", options)
    if "大运" not in chart:
        chart = dict(chart)
        chart["大运"] = dayun_calc(inst) if inst is not None else {}
    pillars = chart["四柱"]
    for key in ("年柱", "月柱", "日柱", "时柱"):
        if key not in pillars or len(pillars[key]) != 2:
            return _no_eval(f"四柱.{key} 缺失或格式异常", options)

    day_gan = chart["日主"]
    day_wx = chart["日主五行"]
    month_zhi = chart["月令"]

    # ---- 逐层计算 ----
    strength = _strength(chart, scheme)
    grade = strength["档"]
    xiji = _xiji(day_gan, day_wx, grade, month_zhi, use_tiaohou)
    counts = _ten_god_counts(chart)
    ge = _ge_ju(chart, strength, counts, strict_cong)

    items: list[dict] = []
    # 基础披露条目（权重 0，只做可复核信息，不影响分值）
    items.append(_item("日主强弱",
                       f"{day_gan}{day_wx}，月令{month_zhi}({chart['月令五行']}){strength['月令旺衰']}；"
                       f"得令{strength['得令']}·得地{strength['得地']}·得势{strength['得势']}"
                       f" → 强弱分{strength['强弱分']}（{grade}）",
                       "中", 0.0, "docs/03 §11.2 表 T-1/T-2"))
    xi_txt = "/".join(xiji["喜用"]) or "—"
    ji_txt = "/".join(xiji["忌神"]) or "—"
    items.append(_item("喜忌取用",
                       f"{xiji['取用方式']}；喜{xi_txt}，忌{ji_txt}",
                       "中", 0.0, "docs/03 §11.3 表 T-3/T-4"))
    items.append(_item(f"格局·{ge['主格']}",
                       ge["条件"] + ("；" + "；".join(ge["依据"]) if ge["依据"] else ""),
                       "中", 0.0, "docs/03 §11.4 表 T-5"))
    if xiji.get("调候"):
        items.append(_item("调候用神",
                           f"{day_gan}日生于{month_zhi}月，调候取{xiji['调候']}",
                           "中", 0.0, "docs/03 §11.3 表 T-4"))

    # 有分值的条目
    items.extend(_shishen_items(chart, strength, xiji, counts, ge))
    items.extend(_shensha_items(chart, strength))
    items.extend(_dayun_items(chart, xiji))
    start_year = (chart.get("大运") or {}).get("起运年")
    if isinstance(start_year, int):
        items.extend(_liunian_items(chart, xiji, start_year))

    # ---- 条目排序：先排真正参与打分的（|权重|>0），再排权重 0 的披露项 ----
    # 界面默认只展示前 6 条、其余折叠，所以打分项必须在前；同权重按 |权重| 降序。
    items.sort(key=lambda it: (0 if abs(it["权重"]) > 0 else 1, -abs(it["权重"])))

    score = score_of(items)
    level = grade_of(score)

    # ---- 依据（每条带 docs/03 §x.y 锚点）----
    basis: list[str] = [
        "docs/03 §11.2 表 T-1/T-2 —— 得令/得地/得势三分与五档映射",
        "docs/03 §11.3 表 T-3/T-4 —— 扶抑取用与调候用神表",
        "docs/03 §11.4 表 T-5 —— 格局条件与判定优先级",
        "docs/03 §11.5 表 T-6 —— 十神组合吉凶与权重",
        "docs/03 §11.6 表 T-7 —— 神煞吉凶与权重",
        "docs/03 §11.8 表 T-8 —— 大运三步与流年简评",
        "docs/03 §11.9 表 T-9 —— 档位阈值与分值 clamp",
        "docs/03 §11.10 —— 口径开关 强弱权重/从格判定/调候",
    ]
    # 格局判定过程属于启发式，也要带锚点（Lead 侧按「每条依据都有 docs/03 锚点」联调）
    for note in ge["依据"]:
        basis.append(f"docs/03 §11.4 —— {note}")
    for it in items:
        anchor = it["依据"]
        if anchor not in basis:
            basis.append(anchor)

    return {
        "术": "八字",
        "档位": level,
        "分值": score,
        "分值口径": SCORE_FORMULA,
        "条目": items,
        "依据": basis,
        "口径": kou_jing,
        "说明": DISCLAIMER,
    }
