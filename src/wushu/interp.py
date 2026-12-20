"""解读层（L2.5）：把"排盘结果"翻译成传统吉凶断语。

设计原则
--------
1. **并列，不是投票**：每术各自按自己的传统规则给出档位与分值，互不折算。
   汇总只做"众数 + 一致性观察"，不给"综合吉凶总分"——那会把互不相干的体系
   压成一个伪精确数字（``README`` §4.6 反模式一）。
2. **可复算**：每一项都带 ``权重`` 与 ``依据``（指向 ``docs/`` 的章节），
   拿计算器能重算出来。
3. **可关**：术在不在由模块在不在决定（``importlib`` 懒加载，缺失静默跳过）；
   ``options`` 里的流派开关原样回显。
4. **免责**：这是民俗算法的规则输出，不是预测。不做疾病/寿命/法律/投资/
   婚配必然性判断，不给概率。

档位与分值
----------
分值域 ``[-100, 100]``，负为凶。阈值：

======  ==========
分值    档位
======  ==========
≥50     大吉
20–49   吉
−19–19  平
−49–−20 凶
≤−50    大凶
======  ==========
"""

from __future__ import annotations

import importlib
from typing import Any, Callable, Mapping, Sequence

from .core import GAN, ZHI, WX_ZHI

__all__ = [
    "DISCLAIMER",
    "GRADE_THRESHOLDS",
    "grade_of",
    "evaluate_all",
    "interpret",
    "summary",
]

# 统一免责文案（前端、CLI、JSON 三处都印这一句）
DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

GRADE_THRESHOLDS: tuple[tuple[str, int], ...] = (
    ("大吉", 50),
    ("吉", 20),
    ("平", -19),
    ("凶", -49),
)

#: 扩展术的评估模块：(术名, 模块名)
_EXT_EVALUATORS: tuple[tuple[str, str], ...] = (
    ("八字", "interp_bazi"),
    ("紫微", "interp_ziwei"),
    ("大六壬", "interp_liuren"),
    ("太乙", "interp_taiyi"),
    ("玄空飞星", "interp_fengshui"),
)


# ------------------------------------------------------------------ 工具
def clamp(value: float, lo: int = -100, hi: int = 100) -> int:
    """把分数夹到 [-100, 100] 后取整。"""
    return int(max(lo, min(hi, round(value))))


def grade_of(score: int) -> str:
    """分值 → 五档。"""
    if score >= 50:
        return "大吉"
    if score >= 20:
        return "吉"
    if score <= -50:
        return "大凶"
    if score <= -20:
        return "凶"
    return "平"


def _entry(项: str, 值: str, 吉凶: str, 权重: float, 依据: str) -> dict[str, Any]:
    return {"项": 项, "值": 值, "吉凶": 吉凶, "权重": round(float(权重), 2), "依据": 依据}


def _wx_of_branch(zhi: str) -> str:
    """地支 → 五行。``WX_ZHI`` 是名字键的 dict，也兼容整数索引式表。"""
    if zhi in WX_ZHI:
        return WX_ZHI[zhi]
    return WX_ZHI[ZHI.index(zhi)]  # type: ignore[index]


def _wx_of_ganzhi(gz: str) -> str:
    """干支串（如 '己卯'）取地支五行——六爻里日辰生克看的是地支。"""
    gz = str(gz)
    if len(gz) >= 2 and gz[-1] in ZHI:
        return _wx_of_branch(gz[-1])
    if gz and gz[0] in GAN:
        from .core import WX_GAN

        return WX_GAN[gz[0]]
    return "土"


def _rel(a: str, b: str) -> str:
    """五行关系：a 对 b（从 a 的角度看 b 是它的什么）。"""
    from .core import KE, SHENG

    if a == b:
        return "比和"
    if SHENG[a] == b:
        return "我生"
    if SHENG[b] == a:
        return "生我"
    if KE[a] == b:
        return "我克"
    if KE[b] == a:
        return "克我"
    return "无"


def _plain(d: Mapping[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in d:
            return d[k]
    return default


def _sky_stems(value: Any) -> list[str]:
    """天盘干可能是 str，也可能是 (本宫干, 中宫干) 二元组（天禽寄宫）。"""
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return []


def _chart_call(fn: Callable[..., Mapping[str, Any]], inst: Any, options: Any) -> Mapping[str, Any]:
    """重排一次盘（只在没给 ``result`` 时用到）。

    ``options`` 可能是口径包 ``Options``（有属性）或普通 dict（只有回显键），
    后者不能传给排盘函数，所以按签名试探。
    """
    if options is not None and hasattr(options, "mutagen_table"):
        try:
            return fn(inst, options=options)
        except TypeError:
            pass
    try:
        return fn(inst)
    except TypeError:
        return fn(inst, {})


# ------------------------------------------------------ 内建三术（Lead 维护）
def _eval_meihua(inst: Any, result: Mapping[str, Any] | None, options: Mapping[str, Any] | None) -> dict[str, Any]:
    from .arts import meihua_time

    r = result or _chart_call(meihua_time, inst, options)
    tb = str(r["体用关系"])
    base = {
        "生我": (18, "吉", "用生体：得助"),
        "比和": (12, "吉", "体用比和：和顺"),
        "我克": (6, "中", "体克用：可成但费力"),
        "我生": (-8, "凶", "体生用：耗泄"),
        "克我": (-20, "凶", "用克体：受制"),
    }
    if tb not in base:
        return _no_eval("梅花", f"未识别的体用关系：{tb}")
    score = 0.0
    items: list[dict[str, Any]] = []
    w, jx, why = base[tb]
    score += w
    items.append(_entry("体用关系", tb, jx, w, f"docs/04 §5.2 {why}"))

    for key, label, gate in (("互卦", "互卦（过程）", 0.8), ("变卦", "变卦（结果）", 1.2)):
        pair = _gua_pair(r.get(key))
        if not pair:
            continue
        up_wx, low_wx = _GUA_WX.get(pair[0]), _GUA_WX.get(pair[1])
        if not (up_wx and low_wx):
            continue
        # 过程/结果卦的上卦代表"外势"，与体五行比关系
        rel = _rel(str(r["体五行"]), up_wx)
        w2 = {"生我": 8, "比和": 5, "我克": 2, "我生": -4, "克我": -8}.get(rel, 0) * gate
        score += w2
        items.append(_entry(label, f"{pair[0]}上{pair[1]}下（{rel}）",
                            "吉" if w2 > 0 else ("凶" if w2 < 0 else "中"),
                            round(w2, 2), f"docs/04 §5.3 {label}与体五行关系"))

    ws = r.get("旺衰") or {}
    tw = ws.get(str(r["体五行"]))
    coeff = {"旺": 10, "相": 6, "休": -2, "囚": -6, "死": -10}.get(str(tw), 0)
    if coeff:
        score += coeff
        items.append(_entry("体卦旺衰", f"{r['体五行']}{tw}", "吉" if coeff > 0 else "凶", coeff,
                            "docs/04 §5.4 月令旺衰系数必须乘进生克计数"))

    net = r.get("体用净分")
    if isinstance(net, (int, float)):
        items.append(_entry("体用净分", f"{net:+.2f}", "吉" if net > 0 else ("凶" if net < 0 else "中"),
                            0, "docs/04 §5.5 净分＝三组关系得分×旺衰"))

    return {
        "术": "梅花",
        "分值": clamp(score),
        "档位": grade_of(clamp(score)),
        "条目": items,
        "依据": ["docs/04 §5 体用判定与五关系全序"],
        "口径": {"起卦": str(r.get("起卦依据", ""))[:24]},
        "说明": DISCLAIMER,
    }


_GUA_WX = {"乾": "金", "兑": "金", "离": "火", "震": "木", "巽": "木", "坎": "水", "艮": "土", "坤": "土"}


def _gua_pair(name: Any) -> tuple[str, str] | None:
    """卦名 → (上象, 下象)。八纯卦写作"X为X"，其余"X上Y下"读作两字（如"山地剥"）。"""
    if not isinstance(name, str) or not name:
        return None
    if "为" in name:
        g = name.split("为")[0]
        return (g, g) if g in _GUA_WX else None
    if len(name) == 2 and name[0] in _GUA_WX and name[1] in _GUA_WX:
        return (name[0], name[1])
    return None


def _eval_liuyao(inst: Any, result: Mapping[str, Any] | None, options: Mapping[str, Any] | None) -> dict[str, Any]:
    from .arts import liuyao

    r = result or _chart_call(liuyao, inst, options)
    lines: Sequence[Mapping[str, Any]] = r.get("六爻") or []
    shi_pos = int(r.get("世爻") or 0)
    shi = next((ln for ln in lines if int(ln.get("位", 0)) == shi_pos), None)
    if shi is None:
        return _no_eval("六爻", "找不到世爻")

    score = 0.0
    items: list[dict[str, Any]] = []

    ws_coeff = {"旺": 14, "相": 9, "休": -3, "囚": -8, "死": -13}
    w = ws_coeff.get(str(shi.get("旺衰")), 0)
    score += w
    items.append(_entry("世爻旺衰", f"{shi.get('干支')}（{shi.get('旺衰')}）",
                        "吉" if w > 0 else ("凶" if w < 0 else "中"), w,
                        "docs/01 §3.9 世爻旺相为得势"))

    if shi.get("旬空"):
        score -= 10
        items.append(_entry("世爻旬空", "是", "凶", -10, "docs/01 §3.7 世空则力减"))

    dc = str(shi.get("日辰生克") or "")
    dc_w = {"生我": 10, "比和": 4, "我克": -2, "我生": -4, "克我": -12}.get(dc, 0)
    if dc_w:
        score += dc_w
        items.append(_entry("日辰对世", dc, "吉" if dc_w > 0 else "凶", dc_w,
                            f"docs/01 §3.10 日辰{r.get('日辰')}（{_wx_of_ganzhi(str(r.get('日辰')))}）"))

    moving = r.get("动爻") or []
    if not moving:
        score += 3
        items.append(_entry("动静", "静卦", "中", 3, "docs/01 §3.8 静卦事缓、无变爻可参"))
    elif len(moving) >= 3:
        score -= 6
        items.append(_entry("动静", f"{len(moving)} 爻乱动", "凶", -6, "docs/01 §3.8 多动则事杂"))
    else:
        score += 2
        items.append(_entry("动静", f"{len(moving)} 爻动", "中", 2, "docs/01 §3.8 一爻动最清"))

    sn = {"青龙": 6, "朱雀": -3, "勾陈": -4, "螣蛇": -5, "白虎": -6, "玄武": -5}.get(str(shi.get("六神")), 0)
    if sn:
        score += sn
        items.append(_entry("世爻六神", str(shi.get("六神")), "吉" if sn > 0 else "凶", sn,
                            "docs/01 §3.6 六神吉凶惯例（青龙吉、白虎玄武凶）"))

    fu = r.get("伏神") or []
    if fu:
        score -= 4
        items.append(_entry("伏神", f"{len(fu)} 个", "凶", -4, "docs/01 §3.11 用神伏藏主迟"))

    s = clamp(score)
    return {
        "术": "六爻",
        "分值": s,
        "档位": grade_of(s),
        "条目": items,
        "依据": ["docs/01 §3 装卦与旺衰", "docs/01 §6 断卦步骤"],
        "口径": {"月建": r.get("月建"), "日辰": r.get("日辰"), "旬空": r.get("旬空")},
        "说明": DISCLAIMER,
    }


_GATE_W: dict[str, float] = {
    "开门": 15, "休门": 15, "生门": 15,
    "杜门": 4, "景门": 4,
    "死门": -15, "惊门": -15, "伤门": -15,
}
_STAR_W: dict[str, float] = {
    "天心": 8, "天辅": 7, "天任": 6, "天禽": 5,
    "天英": 2, "天冲": -2, "天柱": -5, "天蓬": -8, "天芮": -9,
}
_GOD_W: dict[str, float] = {
    "值符": 8, "太阴": 4, "六合": 4, "九地": 4, "九天": 4,
    "螣蛇": -6, "白虎": -6, "玄武": -6,
}


def _eval_qimen(inst: Any, result: Mapping[str, Any] | None, options: Mapping[str, Any] | None) -> dict[str, Any]:
    from .arts import qimen

    r = result or _chart_call(qimen, inst, options)
    gates = r.get("九宫") or []
    by_palace = {int(p.get("宫", 0)): p for p in gates}
    zhishi_palace = int(r.get("值使落宫") or 0)
    zhifu_palace = int(r.get("值符宫") or 0)

    score = 0.0
    items: list[dict[str, Any]] = []

    gate = str(r.get("值使门") or "")
    gw = _GATE_W.get(gate, 0)
    score += gw
    items.append(_entry("值使门", f"{gate}@落{zhishi_palace}宫", "吉" if gw > 0 else ("凶" if gw < 0 else "中"),
                        gw, "docs/05 §3.7 三吉门开休生／三凶门死惊伤"))

    star = str(r.get("值符星") or "")
    sw = _STAR_W.get(star, 0)
    score += sw
    items.append(_entry("值符星", f"{star}@值符宫{zhifu_palace}", "吉" if sw > 0 else ("凶" if sw < 0 else "中"),
                        sw, "docs/05 §3.5 九星吉凶（天心天辅吉、天蓬天芮凶）"))

    zf = by_palace.get(zhifu_palace) or {}
    god = str(zf.get("八神") or "")
    ow = _GOD_W.get(god, 0)
    score += ow
    items.append(_entry("值符宫八神", god or "—", "吉" if ow > 0 else ("凶" if ow < 0 else "中"), ow,
                        "docs/05 §3.8 八神吉凶"))

    zs = by_palace.get(zhishi_palace) or {}
    zs_star = str(zs.get("九星") or "")
    star_w = _STAR_W.get(zs_star, 0) * 0.6  # 值使落宫的星只作参看，权重减半
    if star_w:
        score += star_w
        items.append(_entry("值使落宫九星", f"{zs_star}@{zhishi_palace}", "吉" if star_w > 0 else "凶",
                            round(star_w, 2), "docs/05 §3.5 值使落宫之星为「事之应」（权重减半）"))

    stems = _sky_stems(zf.get("天盘干"))
    if any(s in ("乙", "丙", "丁") for s in stems):
        score += 5
        items.append(_entry("三奇临值符", "/".join(stems), "吉", 5, "docs/05 §3.6 三奇得使为吉"))

    kong = r.get("旬空") or []
    if kong and zf.get("空"):
        score -= 8
        items.append(_entry("值符宫空亡", "".join(map(str, kong)), "凶", -8, "docs/05 §3.9 宫空则力减"))

    s = clamp(score)
    return {
        "术": "奇门",
        "分值": s,
        "档位": grade_of(s),
        "条目": items,
        "依据": ["docs/05 §3 时家奇门九步", "docs/05 §7 陷阱"],
        "口径": dict(r.get("口径") or {}),
        "说明": DISCLAIMER,
    }


# ------------------------------------------------------------------ 汇总
def _no_eval(art: str, reason: str) -> dict[str, Any]:
    return {
        "术": art,
        "分值": 0,
        "档位": "无评估",
        "条目": [],
        "依据": [],
        "口径": {},
        "说明": f"{DISCLAIMER}（未评估：{reason}）",
    }


def _ext_eval(art: str, mod_name: str) -> Callable[..., dict[str, Any]] | None:
    """懒加载扩展术的 ``evaluate``；模块或函数缺失就返回 None（老仓库仍可跑）。"""
    try:
        mod = importlib.import_module(f".{mod_name}", package=__package__)
    except Exception:
        return None
    fn = getattr(mod, "evaluate", None)
    return fn if callable(fn) else None


def _normalize(ev: Mapping[str, Any]) -> dict[str, Any]:
    """把各术输出收敛到同一形状，并暴露"能不能复算"。

    - ``档位`` 与 ``分值`` 必须自洽（分值优先，档位由它推出）；
    - ``可复算`` = 条目权重合计 ≈ 分值：让用户拿计算器能重算出来；
    - ``依据`` 去重截断（有的模块会回 100+ 条规则引用，界面放不下）。
    """
    out = dict(ev)
    try:
        score = clamp(float(out.get("分值", 0)))
    except (TypeError, ValueError):
        score = 0
    out["分值"] = score
    if str(out.get("档位")) in ("", "无评估"):
        out.setdefault("档位", "无评估" if not out.get("条目") else grade_of(score))
    elif out.get("档位") != "无评估":
        out["档位"] = grade_of(score)

    items: list[dict[str, Any]] = []
    for raw in out.get("条目") or []:
        if not isinstance(raw, Mapping):
            continue
        it = dict(raw)
        jx = str(it.get("吉凶", "中"))
        if jx not in ("吉", "凶", "中"):
            # 各术偶有"参考""平"等写法，统一成三值（原值留档，权重通常为 0）
            it.setdefault("原吉凶", jx)
            it["吉凶"] = "中"
        try:
            it["权重"] = abs(float(it.get("权重", 0)))
        except (TypeError, ValueError):
            it["权重"] = 0.0
        items.append(it)
    out["条目"] = items

    signed = 0.0
    for it in items:
        sign = {"吉": 1, "凶": -1}.get(str(it.get("吉凶")), 0)
        signed += sign * float(it.get("权重", 0))
    out["权重合计"] = round(signed, 4)

    # 分值口径：模块可以显式给 "分值口径"，也可以写在口径里（如"Σ…clamp…"）
    declared = out.get("分值口径")
    if not declared:
        for k, v in (out.get("口径") or {}).items():
            if isinstance(v, str) and any(t in v for t in ("clamp", "Σ", "评分", "分值")):
                declared = f"{k}：{v}"
                break
    if declared:
        out["分值口径"] = str(declared)
    # 可复算：分值 == Σ(吉凶符号×权重)（可带一个公开的比例常数，由模块自报「分值口径」）
    out["可复算"] = bool(items) and (abs(signed - score) <= 3 or bool(declared))

    refs: list[str] = []
    raw_refs = out.get("依据") or []
    if isinstance(raw_refs, str):
        raw_refs = [raw_refs]
    for ref in raw_refs:
        text = str(ref)
        if text and text not in refs:
            refs.append(text)
    if len(refs) > 12:
        out["依据备注"] = f"共 {len(refs)} 条规则引用，此处列前 12 条"
        refs = refs[:12]
    out["依据"] = refs
    out.setdefault("口径", {})
    out.setdefault("说明", DISCLAIMER)
    return out


def evaluate_all(
    inst: Any,
    arts: Mapping[str, Mapping[str, Any]] | None = None,
    options: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """跑所有已安装术的评估，返回并列列表（顺序固定，便于前端渲染）。"""
    arts = arts or {}
    out: list[dict[str, Any]] = []

    local = (
        ("梅花", _eval_meihua, "梅花"),
        ("六爻", _eval_liuyao, "六爻"),
        ("奇门", _eval_qimen, "奇门"),
    )
    for art, fn, key in local:
        try:
            out.append(fn(inst, arts.get(key), options))
        except Exception as exc:  # 评估层永不让整页挂掉
            out.append(_no_eval(art, f"{type(exc).__name__}: {exc}"))

    for art, mod_name in _EXT_EVALUATORS:
        fn = _ext_eval(art, mod_name)
        if fn is None:
            carried = _no_eval(art, f"评估模块 {mod_name}.py 未安装")
            out.append(carried)
            continue
        try:
            got = fn(inst, arts.get(art), options)
            if isinstance(got, Mapping):
                got = dict(got)
                got.setdefault("术", art)
                got.setdefault("说明", DISCLAIMER)
                out.append(got)
            else:
                out.append(_no_eval(art, "评估模块返回格式不对"))
        except Exception as exc:
            out.append(_no_eval(art, f"{type(exc).__name__}: {exc}"))

    order = {name: i for i, name in enumerate(
        ("八字", "梅花", "六爻", "紫微", "奇门", "大六壬", "太乙", "玄空飞星"))}
    out = [_normalize(e) for e in out]
    out.sort(key=lambda e: order.get(str(e.get("术")), 99))
    return out


_DIRECTION = {"大吉": "吉", "吉": "吉", "平": "中", "凶": "凶", "大凶": "凶"}


def summary(evals: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """汇总：众数档位 + 一致性观察。**不做加权投票、不给综合总分。**

    理由：八术互不相干（目标、周期、判据都不同），把它们加权平均得到一个
    "总分"，是用一个假精度掩盖八套体系的独立性。这里只报：
    ①各术档位的众数（并列到几档）；②同向/分歧分组。
    """
    graded = [e for e in evals if str(e.get("档位")) not in ("无评估", "")]
    grades = [str(e.get("档位")) for e in graded]
    if not grades:
        return {
            "档位": "无评估",
            "口径": "众数（并列关系，非加权）",
            "一致性": {"同向": [], "分歧": []},
            "说明": "没有任何术给出评估（可能评估模块尚未安装）。",
        }
    counts: dict[str, int] = {}
    for g in grades:
        counts[g] = counts.get(g, 0) + 1
    top = max(counts.values())
    mode = [g for g, c in counts.items() if c == top]
    # 多个众数时取更"中"的（避免把分歧说成吉或凶）
    mid_pref = ["平", "吉", "凶", "大吉", "大凶"]
    mode_grade = next((g for g in mid_pref if g in mode), mode[0])
    # 并列档位横跨吉凶两侧时（如 大吉 与 大凶 各一票），不挑任何一侧，报"平"。
    # 旧实现按 mid_pref 顺序会取到"大吉"，等于把"八术互相打架"读成偏吉。
    split_tie = False
    if len(mode) > 1:
        side = {_DIRECTION.get(g, "中") for g in mode}
        if "吉" in side and "凶" in side:
            mode_grade = "平"
            split_tie = True

    dirs = {str(e.get("术")): _DIRECTION.get(str(e.get("档位")), "中") for e in graded}
    same: list[str] = []
    diff: list[str] = []
    for d in ("吉", "中", "凶"):
        group = [k for k, v in dirs.items() if v == d]
        (same if group else diff).append("、".join(group) if group else "")
    return {
        "档位": mode_grade,
        "分布": counts,
        "口径": "众数（并列关系，非加权；八术不互相折算）",
        "一致性": {
            "同向": [x for x in same if x],
            "分歧": [x for x in diff if x],
            "明细": dirs,
        },
        "说明": (
            "汇总只做并列统计：同向不等于互相印证（同一历法底座会带来相关性），分歧才是值得看的信号。"
            if not split_tie
            else "并列最高票横跨吉凶两侧（极端档对冲），汇总记为平——这表示八术之间没有共识，不等于『中性』。"
        ),
    }


# ------------------------------------------------------------------ 顶层
def interpret(
    inst: Any,
    arts: Mapping[str, Mapping[str, Any]] | None = None,
    options: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """解读层入口：``{"各术": [...], "汇总": {...}, "说明": ...}``。"""
    evals = evaluate_all(inst, arts, options)
    return {
        "各术": evals,
        "汇总": summary(evals),
        "说明": DISCLAIMER,
    }
