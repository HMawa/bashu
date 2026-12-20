# -*- coding: utf-8 -*-
"""太乙神数 · 主客胜负与吉凶评估（传统断语层）。

本模块把 :mod:`wushu.taiyi` 输出的**纯结构盘面**翻译成传统太乙家所习用的
「主客胜负 / 吉凶倾向」档位。它**不新增任何排盘算法**，也不改动 ``taiyi()``；
盘面一律由 ``taiyi()`` 提供。

契约::

    evaluate(inst, result=None, options=None) -> dict

返回键：``术`` / ``档位`` / ``分值`` / ``条目`` / ``依据`` / ``口径`` / ``说明``。

设计红线（与 docs/08 引言一致）
--------------------------------
* **绝不抛异常**。任何异常输入都降级为 ``档位="无评估"``。
* **不给概率、不给具体事件**。只给传统档位与结构理由。
* 每条条目都带 ``依据`` 锚点（``docs/08 §x.y``），无锚点的项标 ``⚠️待核实``。
* **太乙传统主用于国运 / 年计**，个人用途属比附，``说明`` 里必须写明。

口径开关（``options``）
-----------------------
``积年``     ``"算外"``（默认，合《武備志》，K=10153917） / ``"算内"``（合《景祐》，K=10153916）
``算奇偶``   ``"奇吉"``（默认） / ``"奇凶"``（另派）
``位置关系`` ``"strict"``（默认，只认 taiyi() 的精确命中） / ``"loose"``（另加"三宫以内"相近判据）
``立场``     ``"主"``（默认） / ``"客"``（分值取反，见模块内说明）
"""

from __future__ import annotations

from .taiyi import (
    SHILIUSHEN,
    taiyi as _taiyi,
)

__all__ = [
    "evaluate",
    "THRESHOLDS",
    "WEIGHTS",
    "GATE_JX",
    "REL_JX",
    "DISCLAIMER",
    "LEVELS",
]

DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

#: 档位阈值（lead 指定的统一契约）：(下界含, 档位)，自高向低匹配
THRESHOLDS = [
    (50, "大吉"),
    (20, "吉"),
    (-19, "平"),
    (-49, "凶"),
]

LEVELS = ["大吉", "吉", "平", "凶", "大凶", "无评估"]

#: 各项权重（可调，调后须同步 docs/08 §9 的表与测试断言）
WEIGHTS = {
    # 1. 主客算胜负（核心）
    "主胜": 30,
    "客胜": -30,
    "算齐": 0,
    # 2. 算奇偶
    "奇吉_奇": 10,
    "奇吉_偶": -8,
    "奇凶_奇": -10,
    "奇凶_偶": 8,
    # 3. 和数（「得十六已上算曰和」）
    "主数和": 8,
    "主数不足": -6,
    "客数和": -6,
    "客数不足": 4,
    # 4. 数不和
    "口径A_和": 8,
    "口径A_不和": -12,
    "口径B_和": 4,
    "口径B_不和": -6,
    # 5. 位置关系（太乙受制则凶）
    "掩": -18,
    "迫": -12,
    "囚": -14,
    "击": -10,
    "格": -12,
    "对": -8,
    "关": -6,
    "位限": -40,        # 位置关系合计的下限，避免单环节吃掉整盘
    # 6. 二目 / 计神关系
    "二目同位": -10,
    "二目异位": 4,
    "计神同太乙": -6,
    # 7. 八门
    "直使吉": 8,
    "直使凶": -8,
    "临宫吉": 6,
    "临宫凶": -6,
    # 8. 行宫理数 × 阴阳遁
    "理合": 5,
    "理不合": -5,
}

#: 八门吉凶（docs/08 §2.7 + §9；开休生吉、死伤惊凶、杜景中）
GATE_JX = {
    "开门": "吉",
    "休门": "吉",
    "生门": "吉",
    "死门": "凶",
    "伤门": "凶",
    "惊门": "凶",
    "杜门": "中",
    "景门": "中",
}

#: 位置关系吉凶倾向（docs/08 §3 Step 12）。只表示"太乙受制程度"，不含事件。
REL_JX = {
    "掩": ("凶", "始击临太乙宫，太乙受掩"),
    "外击": ("凶", "客目在太乙前一宫"),
    "内击": ("凶", "客目在太乙后一宫"),
    "外迫": ("凶", "上目或四将在太乙前一宫"),
    "内迫": ("凶", "上目或四将在太乙后一宫"),
    "囚": ("凶", "文昌或四将与太乙同宫"),
    "关": ("凶", "主客数齐，或与太乙同宫"),
    "格": ("凶", "四将与太乙对宫"),
    "对": ("凶", "二目与太乙相冲"),
}

#: 位置关系归并到加权项
REL_GROUP = {
    "掩": "掩",
    "外击": "击",
    "内击": "击",
    "外迫": "迫",
    "内迫": "迫",
    "囚": "囚",
    "关": "关",
    "格": "格",
    "对": "对",
}

#: 结构组合（只判命中，传统上不单列为吉凶，故权重 0，仅陈列）
REL_STRUCT = ["四郭固", "郭杜", "执提"]

INTRA_ELEM = {"理天": "阳", "理地": "阴", "理人": "中"}   # 三才：天阳地阴人中

ANCHORS = [
    "docs/08 §2.5（元/紀/局）",
    "docs/08 §2.7（八门吉凶组）",
    "docs/08 §2.8（阴阳宫与数不和）",
    "docs/08 §3 Step 8（主客算走法）",
    "docs/08 §3 Step 9（大将参将与数不和）",
    "docs/08 §3 Step 12（掩击迫囚关格对判据）",
    "docs/08 §9（本章，吉凶评估表与口径）",
]


# =====================================================================
# 小工具
# =====================================================================

def _k_of_gua(gua: str) -> int:
    """卦 → 十六神环序；中 5 不入环，返回 -1。"""
    for k, _, _, typ, g in SHILIUSHEN:
        if typ == "宫" and g == gua:
            return k
    return -1


def _k_of_zhi(z: int) -> int:
    """支序 0..11 → 十六神环序（与 taiyi 内部同式：z + (z+1)//3）。"""
    return z + (z + 1) // 3


def _jishen_zhi(result):
    """取计神支序（0..11）。优先用盘面（taiyi 已算好），退回 0。"""
    try:
        return int(result["计神"]["支序"])
    except Exception:
        return 0


def level_of(score: int) -> str:
    """分值 → 档位（>=50 大吉 / 20~49 吉 / -19~19 平 / -49~-20 凶 / <=-50 大凶）。"""
    for lower, name in THRESHOLDS:
        if score >= lower:
            return name
    return "大凶"


def _clamp(v: int, lo: int = -100, hi: int = 100) -> int:
    return max(lo, min(hi, v))


def _dun(inst) -> tuple[str, float]:
    """年计用二分二至定阴阳遁：冬至→夏至为阳遁，夏至→冬至为阴遁。

    返回 ``("阳"/"阴", 太阳黄经)``。取不到则退回阳遁。
    """
    try:
        lam = float(inst.solar_longitude)
    except Exception:
        return "阳", 0.0
    yang = (lam >= 270.0) or (lam < 90.0)
    return ("阳" if yang else "阴"), lam


def _empty(reason: str, options: dict | None = None) -> dict:
    """无评估的完整返回（键不缺失、绝不抛异常）。"""
    opt = _norm_options(options)
    return {
        "术": "太乙",
        "档位": "无评估",
        "分值": 0,
        "条目": [
            {"项": "可评估性", "值": reason, "吉凶": "待核实",
             "权重": 0, "依据": "docs/08 §9.1（评估前提）"},
            {"项": "主算 / 客算", "值": "未取得", "吉凶": "待核实",
             "权重": 0, "依据": "docs/08 §3 Step 8"},
            {"项": "位置关系", "值": "未取得", "吉凶": "待核实",
             "权重": 0, "依据": "docs/08 §3 Step 12"},
            {"项": "八门 / 十六神", "值": "未取得", "吉凶": "待核实",
             "权重": 0, "依据": "docs/08 §2.7"},
        ],
        "依据": ["docs/08 §9.1（评估前提：本库只评岁计）"],
        "口径": opt,
        "说明": ("不构成评估：" + reason +
               " 太乙传统主用于国运/年计，个人使用属比附。" + DISCLAIMER),
    }


def _norm_options(options) -> dict:
    """开关归一化：非法值一律退回默认，绝不抛异常。"""
    opt = {
        "积年": "算外",
        "算奇偶": "奇吉",
        "位置关系": "strict",
        "立场": "主",
    }
    if not isinstance(options, dict):
        return opt
    if options.get("积年") in ("算外", "算内"):
        opt["积年"] = options["积年"]
    if options.get("算奇偶") in ("奇吉", "奇凶"):
        opt["算奇偶"] = options["算奇偶"]
    if options.get("位置关系") in ("strict", "loose"):
        opt["位置关系"] = options["位置关系"]
    if options.get("立场") in ("主", "客"):
        opt["立场"] = options["立场"]
    return opt


def _epoch_offset(opt: dict) -> int:
    """积年口径 → taiyi 的 epoch_offset（算外=1，算内=0）。"""
    return 1 if opt["积年"] == "算外" else 0


# =====================================================================
# 各环节
# =====================================================================

def _item(name, value, jx, weight, basis, note=None):
    d = {"项": name, "值": value, "吉凶": jx, "权重": weight, "依据": basis}
    if note:
        d["待核实"] = note
    return d


def _judge_zhu_ke(res: dict, opt: dict) -> list[dict]:
    """① 主客算胜负（本模块的核心环节）。"""
    out = []
    zhu = int(res["主算"]["数"])
    ke = int(res["客算"]["数"])

    # --- 算多寡 ---
    if zhu > ke:
        w, jx, val = WEIGHTS["主胜"], "吉", "主算 %d > 客算 %d，主胜" % (zhu, ke)
    elif ke > zhu:
        w, jx, val = WEIGHTS["客胜"], "凶", "主算 %d < 客算 %d，客胜" % (zhu, ke)
    else:
        w, jx, val = WEIGHTS["算齐"], "中", "主算 = 客算 = %d，数齐" % zhu
    out.append(_item("主客算胜负（算多寡）", val, jx, w,
                     "docs/08 §3 Step 8 + §9.2（「算多者胜」）"))

    # --- 和数：得十六已上算曰和 ---
    for side, calc in (("主", zhu), ("客", ke)):
        if calc >= 16:
            w = WEIGHTS["主数和"] if side == "主" else WEIGHTS["客数和"]
            jx = "吉" if side == "主" else "凶"
            out.append(_item("%s数是否「和」" % side,
                             "%s算 %d ≥ 16，为和数（将吏士卒之数具备）" % (side, calc),
                             jx, w, "docs/08 §3 Step 8（「得十六已上算曰和」）"))
        else:
            w = WEIGHTS["主数不足"] if side == "主" else WEIGHTS["客数不足"]
            jx = "中" if side == "主" else "吉"
            out.append(_item("%s数是否「和」" % side,
                             "%s算 %d < 16，数不足" % (side, calc),
                             jx, w, "docs/08 §3 Step 8"))

    # --- 算奇偶 ---
    rule = opt["算奇偶"]
    odd = zhu % 2 == 1
    key = ("%s_%s" % (rule, "奇" if odd else "偶"))
    good = (odd == (rule == "奇吉"))
    doctrine = "算奇者吉" if rule == "奇吉" else "算奇者凶"
    out.append(_item("主算奇偶", "主算 %d 为%s（采信「%s」）"
                     % (zhu, "奇" if odd else "偶", doctrine),
                     "吉" if good else "凶",
                     WEIGHTS[key],
                     "docs/08 §9.2（采信口径：%s，⚠️两说并存）" % doctrine,
                     None if rule == "奇吉"
                     else "⚠️待核实：「算奇者凶」一派的原文依据未取得"))
    return out


def _judge_buhe(res: dict) -> list[dict]:
    """② 数不和（两套并存口径，都输出、不合并）。"""
    out = []
    st = res["主算"]["结构"]
    for key, label, basis in (
        ("口径A_太乙宫", "太乙宫阴阳 × 算奇偶",
         "docs/08 §2.8（武備志：阳宫得奇为重阳、阴宫得偶为重阴）"),
        ("口径B_二目位", "二目位阴阳 × 算奇偶",
         "docs/08 §2.8（张良说；⚠️原文列阳位七宫漏巽）"),
    ):
        node = st.get(key) or {}
        he = bool(node.get("和"))
        w = WEIGHTS["口径A_和" if key.startswith("口径A") else "口径B_和"] if he \
            else WEIGHTS["口径A_不和" if key.startswith("口径A") else "口径B_不和"]
        note = None
        if key.startswith("口径B"):
            note = "⚠️待核实：所据张良说漏巽，本库按宫位阳/间位阴补全"
        out.append(_item("数不和 · " + label,
                         str(node.get("判", "未取得")),
                         "吉" if he else "凶", w, basis, note))
    return out


def _judge_relation(res: dict, opt: dict) -> tuple[list[dict], int]:
    """③ 太乙与主客大将 / 二目的位置关系。返回 (条目, 合计权重)。"""
    rel = res.get("位置关系") or {}
    hits = list(rel.get("命中") or [])
    out = []
    total = 0
    used = {}
    for h in hits:
        grp = REL_GROUP.get(h)
        if grp is None:
            continue                      # 四郭固/郭杜/执提 只陈列不计权重
        if grp in used:
            continue                      # 同类只计一次（如内外迫同命中）
        used[grp] = True
        jx, why = REL_JX.get(h, ("凶", h))
        w = WEIGHTS[grp]
        total += w
        out.append(_item("位置关系 · " + h, why, jx, w,
                         "docs/08 §3 Step 12（判据）+ §9.3（权重）"))

    struct = [h for h in hits if h in REL_STRUCT]
    if struct:
        out.append(_item("结构组合命中", "、".join(struct), "中", 0,
                         "docs/08 §3 Step 12（只判命中，传统不单列为吉凶）"))

    # loose 模式：另加"三宫以内相近"判据
    if opt["位置关系"] == "loose":
        k_ty = _k_of_gua(res["太乙"]["宫"])
        k_wc = int(res["文昌"]["环序"])
        k_sj = int(res["始击"]["环序"])
        for name, k in (("上目（文昌）", k_wc), ("下目（始击）", k_sj)):
            d = (k - k_ty) % 16
            d = min(d, 16 - d)
            if 1 <= d <= 3:
                total += WEIGHTS["迫"]
                out.append(_item(
                    "位置相近 · " + name,
                    "与太乙相距 %d 位（三宫以内），按 loose 口径并入「迫」" % d,
                    "凶", WEIGHTS["迫"],
                    "docs/08 §9.3（loose 口径，⚠️待核实）",
                    "⚠️待核实：原文「前一宫/后一宫」与「三宫以内」两种读法并存"))

    if not out:
        out.append(_item("位置关系", "掩/击/迫/囚/关/格/对 均未命中", "中", 0,
                         "docs/08 §3 Step 12"))
    return out, total


def _judge_ermu(res: dict) -> list[dict]:
    """④ 文昌 / 始击 / 计神 / 主目 / 客目 之间关系。"""
    out = []
    k_wc = int(res["文昌"]["环序"])
    k_sj = int(res["始击"]["环序"])
    if k_wc == k_sj:
        out.append(_item("二目同位", "文昌与始击同临「%s」" % res["文昌"]["标注"],
                         "凶", WEIGHTS["二目同位"],
                         "docs/08 §3 Step 12（掩）+ §9.4"))
    else:
        out.append(_item("二目分离", "主目 %s / 客目 %s 不同位"
                         % (res["文昌"]["标注"], res["始击"]["标注"]),
                         "吉", WEIGHTS["二目异位"],
                         "docs/08 §9.4（二目分居则主客各有所司）"))

    k_ty = _k_of_gua(res["太乙"]["宫"])
    z = _jishen_zhi(res)
    k_js = _k_of_zhi(z)
    if k_ty >= 0 and k_js == k_ty:
        out.append(_item("计神临太乙宫", "计神 %s 与太乙同宫" % res["计神"]["支"],
                         "凶", WEIGHTS["计神同太乙"],
                         "docs/08 §9.4（⚠️待核实：原文无明文权重）",
                         "⚠️待核实：计神同太乙宫的轻重无原文，本库自设权重"))
    else:
        out.append(_item("计神不临太乙宫",
                         "计神 %s、太乙 %s"
                         % (res["计神"]["支"], res["太乙"]["标号"]),
                         "中", 0, "docs/08 §9.4"))
    return out


def _judge_gates(res: dict) -> list[dict]:
    """⑤ 八门（值事门 + 太乙所临之宫的门）。"""
    out = []
    gate = res["八门"]["直使门"]
    jx = GATE_JX.get(gate, "中")
    w = WEIGHTS["直使吉"] if jx == "吉" else (WEIGHTS["直使凶"] if jx == "凶" else 0)
    out.append(_item("直使门（值事门）", gate + "，" + {"吉": "吉门", "凶": "凶门",
                                                      "中": "中门"}[jx],
                     jx, w, "docs/08 §2.7（阳遁四门 / 阴遁四门）+ §9.5"))

    gua = res["太乙"]["宫"]
    on_ty = None
    for c in res["八门"]["布宫"]:
        if c.get("卦") == gua:
            on_ty = c.get("门")
            break
    if on_ty:
        jx2 = GATE_JX.get(on_ty, "中")
        w2 = WEIGHTS["临宫吉"] if jx2 == "吉" else (
            WEIGHTS["临宫凶"] if jx2 == "凶" else 0)
        out.append(_item("太乙所临宫之门",
                         "太乙在 %s，临 %s（%s门）"
                         % (res["太乙"]["标号"], on_ty,
                            {"吉": "吉", "凶": "凶", "中": "中"}[jx2]),
                         jx2, w2, "docs/08 §2.7 + §9.5"))
    return out


def _judge_intra(res: dict, inst, opt: dict) -> list[dict]:
    """⑥ 行宫理数 × 阴阳遁 是否相合。

    这是本模块**证据最弱**的一项：原文只给"零一爲理天、零二爲理地、零三爲理人"，
    没有给"理 × 遁"的匹配吉凶。本库按三才（天阳地阴人中）自设判据，
    故整条标 ⚠️待核实、权重给得很低。
    """
    intra = str(res["太乙"]["理"])
    dun, lam = _dun(inst)
    elem = INTRA_ELEM.get(intra, "中")
    if elem == "中":
        jx, w, val = "中", 0, "太乙%s（理人），三才居中，不作吉凶偏向" % intra
    elif elem == dun:
        jx, w = "吉", WEIGHTS["理合"]
        val = "太乙%s（%s），当%s遁，理与遁相合" % (intra, elem, dun)
    else:
        jx, w = "凶", WEIGHTS["理不合"]
        val = "太乙%s（%s），当%s遁，理与遁不合" % (intra, elem, dun)
    return [_item("行宫理数 × 阴阳遁", val + "（太阳黄经 %.1f°）" % lam,
                  jx, w,
                  "docs/08 §2.3（理天/理地/理人）+ §9.6（⚠️本库自设判据）",
                  "⚠️待核实：原文无理与遁的匹配规则，此判据为本库自设")]


# =====================================================================
# 主入口
# =====================================================================

def evaluate(inst, result=None, options=None) -> dict:
    """太乙神数吉凶评估。**绝不抛异常**。

    :param inst: ``core.Instant``；可为 ``None``（此时须给 ``result``）
    :param result: ``taiyi.taiyi(...)`` 的返回；``None`` 则内部现算
    :param options: 口径开关 dict（见模块文档）
    :return: 见模块文档的返回契约
    """
    opt = _norm_options(options)

    # ---- 取盘面 ----
    res = result
    if res is None:
        if inst is None:
            return _empty("既无时刻也无盘面", options)
        try:
            res = _taiyi(inst, epoch_offset=_epoch_offset(opt))
        except Exception as exc:                       # 绝不外抛
            return _empty("排盘失败：%s" % exc.__class__.__name__, options)

    if not isinstance(res, dict):
        return _empty("盘面类型非法（非 dict）", options)
    try:
        if "主算" not in res or "客算" not in res:
            return _empty("盘面缺少主算/客算", options)
    except Exception:
        return _empty("盘面不可读", options)

    # ---- 只评岁计 ----
    scope = None
    try:
        scope = (res.get("开关") or {}).get("scope")
    except Exception:
        scope = None
    ji_name = res.get("计")
    if scope not in (None, "year") or ji_name not in (None, "岁计"):
        return _empty("只评岁计：本次为「%s」（月计/日计/时计的资料或口径不足，"
                      "见 docs/08 §4.5、§8）" % (ji_name or "未知"), options)

    # ---- 逐环节 ----
    try:
        items = []
        items += _judge_zhu_ke(res, opt)
        items += _judge_buhe(res)
        rel_items, rel_raw = _judge_relation(res, opt)
        items += rel_items
        items += _judge_ermu(res)
        items += _judge_gates(res)
        items += _judge_intra(res, inst, opt)

        # 位置关系合计触底调整：单项各自计权后再加一条"下限"补正项，
        # 使位置关系的净贡献等于 max(单项合计, 位限)，且单项权重仍可读。
        rel_capped = max(rel_raw, WEIGHTS["位限"])
        delta = rel_capped - rel_raw
        items.append(_item(
            "位置关系合计（下限补正）",
            "单项合计 %d，下限 %d，净计 %d" % (rel_raw, WEIGHTS["位限"], rel_capped),
            "凶" if rel_capped < 0 else "中", delta,
            "docs/08 §9.3（掩/迫/囚/击/格/对/关 权重合计，下限 %d）"
            % WEIGHTS["位限"]))

        score = sum(int(i["权重"]) for i in items)
        if opt["立场"] == "客":
            score = -score
        score = _clamp(score)

        lvl = level_of(score)
        note_lines = [
            "口径：积年=%s、算奇偶=%s、位置关系=%s、立场=%s。"
            % (opt["积年"], opt["算奇偶"], opt["位置关系"], opt["立场"]),
            "采信说明：「算多者胜」为骨架主判据；「算奇者吉」取《武備志》一派，"
            "另有「奇凶」一派并存（见 docs/08 §9.2 ⚠️）。",
            "「数不和」两套口径（太乙宫阴阳 / 二目位阴阳）分别计权，不合并判定。",
            "位置关系只表示太乙受制程度，不含任何事件推断。",
            "⚠️待核实：算奇吉/算奇凶两说、掩迫囚击的 strict/loose 门槛、"
            "阴遁天目与理数匹配、月计日计缺位（故仅评岁计）。",
            "太乙传统主用于国运 / 年计，个人使用属比附。" + DISCLAIMER,
        ]
        return {
            "术": "太乙",
            "档位": lvl,
            "分值": score,
            "条目": items,
            "依据": ANCHORS,
            "口径": opt,
            "说明": " ".join(note_lines),
        }
    except Exception as exc:                           # 绝不外抛
        return _empty("评估过程异常：%s" % exc.__class__.__name__, options)
