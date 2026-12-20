#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星：星组合吉凶评估（传统断语层）。

配套文档：``docs/09-玄空飞星.md`` **§18 星组合吉凶评估（传统断语）**
（注：任务书把这一节叫作「§10」，但本文 §10 已被「宅盘组合结构」占用，
故顺延为 §18；正文 §0–§17 仍只述「星落何宫 / 组合结构」，**不含任何断语**，
断语只出现在本节与 §18 对应的本模块里。）

设计边界（先读这一段再用）
------------------------------------------------------------------
1. 本模块**只做数理层面**的分数汇总：把「哪颗星落在哪个宫」映射成传统上
   被用来判断的**分类标签**（吉 / 凶 / 平）并求和。飞星吉凶本身属
   「形理之争」——峦头（实际地形）不论、只论飞星，得出的只能是**倾向标签**。
2. **不给结论、不给概率、不给具体事件**。所有「病符」「回禄」「劫盗」等
   都是传统**名目/结构名**，不是预测。疾病、寿命、法律、投资、婚配的
   必然性判断一律不做（见 :data:`DISCLAIMER`）。
3. 缺坐向时**必须**返回 ``"档位": "无评估"``：玄空的宅盘断语建立在
   山星/向星两盘之上，没有坐向就没有这两盘，拿运盘硬编属于伪造。

对外只有一个入口
------------------------------------------------------------------
``evaluate(inst, result=None, options=None) -> dict``
返回键：``术`` / ``档位`` / ``分值`` / ``条目`` / ``依据`` / ``口径`` / ``说明``
（另加 ``时间层`` 与 ``输入`` 两个辅助键，见 §18.6）。

数值模型
------------------------------------------------------------------
::

    分值 = clamp( round( Σ 计入分值条目的「权重」 ), -100, +100 )

    档位：>=50 大吉 | 20..49 吉 | -19..19 平 | -49..-20 凶 | <=-50 大凶 | 无坐向=无评估

权重表（与 §18.6 一致）：

==========================  ==============  ==============================
条目                        权重区间        说明
==========================  ==============  ==============================
双星组合（坐山宫）          ±30             山星(丁) × 向星(财) 同宫
双星组合（向首宫）          ±24             同上，权重 ×0.8
中宫运星（当运之气）        ±15             当运星入中，权重 ×1.0
坐山星性情                  ±7.5            权重 ×0.5
向首星性情                  ±7.5            权重 ×0.5
五黄（三盘取最重）          -20..-4         §18.3
五黄叠加（年月日时）        -6 × 层数       单调：层数越多越负
双五（山向皆五）            -10             罕见
当运星到山 / 到向           +8 / +8         结构
双旺结构（到山又到向）      +6              结构
双星同宫（山向同气）        ±10 上限        结构
三般卦 / 父母三般卦 / 连珠   ±6 / ±6 / ±4    ⚠️待核实
零正                       0               只报方位，不计分
==========================  ==============  ==============================

所有 ⚠️待核实 标记的含义见文档 §18.7。
"""

from __future__ import annotations

import dataclasses
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .core import PALACE_DIR, PALACE_GUA, PALACE_WX, ZHI
from .fengshui import (
    OPPOSITE,
    RING,
    STAR_ALIAS,
    STAR_COLOR,
    STAR_NAME,
    STAR_WX,
    wrap9,
    xuankong,
)

__all__ = [
    "DISCLAIMER", "GRADES", "ENTRY_KEYS", "XUAN_KONG_WEIGHT",
    "STAR_TEMPER", "DUAL_TABLE", "DUAL_LOOKUP",
    "WUHUANG_ROLE_BASE", "WUHUANG_LAYER_STEP", "WUHUANG_NAMES",
    "LAYER_WEIGHTS", "YEAR_MONTH_DAY_HOUR_MODES", "OPTION_DEFAULTS",
    "JIGONG_NAMES", "JIANXIANG_NAMES", "SANBAN_GROUPS",
    "clamp", "grade_of", "star_temper", "wx_relation", "dual_grade",
    "wuhuang_role", "wuhuang_base", "wuhuang_layer_penalty",
    "sanban_gong", "fumu_sanban", "lianzhu_gong", "lingzheng",
    "normalize_options", "evaluate",
]

#: 免责声明：**原文固定**，任何输出都必须逐字包含这一串（测试会断言）。
DISCLAIMER = "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。"

#: 合法档位（含无评估）。
GRADES: Tuple[str, ...] = ("大吉", "吉", "平", "凶", "大凶", "无评估")

#: 条目必备字段（顺序即输出顺序）。
ENTRY_KEYS: Tuple[str, ...] = ("项", "值", "吉凶", "权重", "依据")

#: 本术名。
XUAN_KONG_WEIGHT = "玄空飞星"


# ==========================================================================
# 一、九星性情表（§18.1）
# ==========================================================================
# 每星给：名 / 别名 / 五行 / 色 / 象（传统性情关键词）/ 属性 / 宜 / 忌 /
# 权重（中宫入中时的满分贡献）/ 自评档 / 确定度。
#
# 权重符号约定：正 = 传统归「吉」侧，负 = 传统归「凶」侧，0 = 中性。
#
# ⚠️待核实：九星性情的「权重」是本模块的**量化约定**，古籍只给吉凶分类，
# 不给数值；数值仅用于同口径比较，不代表任何强度预言。

STAR_TEMPER: Dict[int, Dict[str, Any]] = {
    1: {
        "名": "一白", "别名": "贪狼", "五行": "水", "色": "白",
        "象": "人缘 · 文书 · 官贵 · 桃花",
        "属性": "吉", "权重": 8,
        "宜": "文书、契据、交际、迁动",
        "忌": "土重之方（土克水）、久静不动",
        "自评档": "吉", "确定度": "确证",
        "备注": "九星以「贪狼」为首，传统归吉侧；「桃花」之目流派出入大。",
    },
    2: {
        "名": "二黑", "别名": "巨门", "五行": "土", "色": "黑",
        "象": "病符 · 口舌 · 暗昧 · 阴私",
        "属性": "凶", "权重": -8,
        "宜": "静态空间、储物、医疗相关的传统取象",
        "忌": "卧息之所、久坐久留（传统「病符」之目）",
        "自评档": "凶", "确定度": "确证",
        "备注": "传统名目「病符」；本模块不据此推断任何健康状况。",
    },
    3: {
        "名": "三碧", "别名": "禄存", "五行": "木", "色": "碧",
        "象": "争斗 · 官非 · 是非 · 震动",
        "属性": "凶", "权重": -6,
        "宜": "动态、发声、需要「动」的传统取象",
        "忌": "静室、卧息之所（传统「是非」之目）",
        "自评档": "凶", "确定度": "确证",
        "备注": "传统名目「蚩尤/禄存」，主争斗之象；不作法律结果判断。",
    },
    4: {
        "名": "四绿", "别名": "文曲", "五行": "木", "色": "绿",
        "象": "文昌 · 考学 · 书契 · 名声",
        "属性": "吉", "权重": 8,
        "宜": "书房、考试、文书、签契",
        "忌": "金重之方（金克木）",
        "自评档": "吉", "确定度": "确证",
        "备注": "「四绿文昌」为通行说法。",
    },
    5: {
        "名": "五黄", "别名": "廉贞", "五行": "土", "色": "黄",
        "象": "灾病 · 土煞 · 阻塞 · 中宫之君",
        "属性": "大凶", "权重": -15,
        "宜": "静、空、不动（传统「宜静不宜动」）",
        "忌": "动土、修造、久留（传统「五黄」之目）",
        "自评档": "大凶", "确定度": "确证",
        "备注": "五黄另由 §18.3 单独计权，此处仅作九星性情基线。",
    },
    6: {
        "名": "六白", "别名": "武曲", "五行": "金", "色": "白",
        "象": "权贵 · 武职 · 财禄 · 决断",
        "属性": "吉", "权重": 10,
        "宜": "决断、权责、金属性的传统取象",
        "忌": "火重之方（火克金）",
        "自评档": "吉", "确定度": "确证",
        "备注": "「六白武曲」传统归吉侧。",
    },
    7: {
        "名": "七赤", "别名": "破军", "五行": "金", "色": "赤",
        "象": "口舌 · 破损 · 盗失 · 肃杀",
        "属性": "凶", "权重": -10,
        "宜": "拆除、更新、破损修补的传统取象",
        "忌": "财位、门路（传统「破军」之目）",
        "自评档": "凶", "确定度": "确证",
        "备注": "不作任何「破财金额/被盗」之类的具体推断。",
    },
    8: {
        "名": "八白", "别名": "左辅", "五行": "土", "色": "白",
        "象": "财喜 · 田宅 · 积蓄 · 稳定",
        "属性": "吉", "权重": 12,
        "宜": "置业、积蓄、稳定经营的传统取象",
        "忌": "木重之方（木克土）",
        "自评档": "吉", "确定度": "确证",
        "备注": "八运当运星，故权重居九星之首。",
    },
    9: {
        "名": "九紫", "别名": "右弼", "五行": "火", "色": "紫",
        "象": "喜庆 · 婚喜 · 名声 · 火",
        "属性": "吉", "权重": 10,
        "宜": "喜庆、声名、火性的传统取象",
        "忌": "金重之方（火克金）、火过旺处",
        "自评档": "吉", "确定度": "确证",
        "备注": "九紫与七赤同宫的传统名目见 §18.2「回禄」。",
    },
}


def star_temper(star: int) -> Dict[str, Any]:
    """取某星的性情行（1..9）；越界抛 ``ValueError``。"""
    s = int(star)
    if s not in STAR_TEMPER:
        raise ValueError("星号须在 1..9：%r" % (star,))
    return STAR_TEMPER[s]


# ==========================================================================
# 二、双星组合表（§18.2）
# ==========================================================================
# 双星 = 同一宫里「山星」与「向星」两星。传统分工：
#   山星（又名「丁星」）传统上用于看人口/居处一侧；
#   向星（又名「财星」）传统上用于看财禄/门户一侧。
# 本表按「名目 → 档 → 权重」给出 24 组，**未列组合走五行生克兜底**。
#
# 字段：山星 / 向星 / 名目 / 象 / 档 / 权重 / 对称 / 确定度 / 备注
#   对称=True 表示 (a,b) 与 (b,a) 同一条（多数传统名目只讲两星相遇，不讲先后）。

DUAL_TABLE: Tuple[Dict[str, Any], ...] = (
    {"a": 1, "b": 4, "名目": "一四同宫（文昌）", "象": "文书 · 考学 · 名声",
     "档": "吉", "权重": 18, "对称": True, "确定度": "确证",
     "备注": "通行口诀「一四同宫，准发科名之显」，是本表最稳的一条。"},
    {"a": 1, "b": 6, "名目": "一六共宗（官贵）", "象": "功名 · 权责 · 决断",
     "档": "吉", "权重": 16, "对称": True, "确定度": "确证",
     "备注": "河图「一六共宗」，传统归吉。"},
    {"a": 1, "b": 9, "名目": "一九（坎离交）", "象": "名声 · 交际 · 桃花之目",
     "档": "吉", "权重": 12, "对称": True, "确定度": "⚠️待核实",
     "备注": "坎离相对，传统有「桃花」之目；吉凶两说并存，暂按吉侧低权。"},
    {"a": 2, "b": 5, "名目": "二五交加（病符）", "象": "病符 · 阻塞 · 久静",
     "档": "大凶", "权重": -30, "对称": True, "确定度": "确证",
     "备注": "「二五交加」是玄空最忌组合之一；本模块不据此推断任何健康状况。"},
    {"a": 2, "b": 3, "名目": "二三斗牛（斗牛煞）", "象": "争斗 · 纠纷 · 动气",
     "档": "凶", "权重": -16, "对称": True, "确定度": "确证",
     "备注": "「斗牛煞」为通行名目；不作法律结果判断。"},
    {"a": 2, "b": 7, "名目": "二七（土金相生而气杂）", "象": "口舌 · 阴私 · 缓滞",
     "档": "凶", "权重": -14, "对称": True, "确定度": "⚠️待核实",
     "备注": "二七之目各家不一，或归口舌、或归疾病；此处取低权负分。"},
    {"a": 3, "b": 7, "名目": "三七叠至（劫盗）", "象": "失物 · 争斗 · 官非",
     "档": "凶", "权重": -20, "对称": True, "确定度": "确证",
     "备注": "「三七叠至，劫盗官非」为通行名目。"},
    {"a": 3, "b": 6, "名目": "三六（金木交战）", "象": "冲动 · 折损",
     "档": "凶", "权重": -14, "对称": True, "确定度": "⚠️待核实",
     "备注": "借五行「金克木」立名，古籍少专名。"},
    {"a": 4, "b": 9, "名目": "四九为友（木火通明）", "象": "文明 · 名声 · 喜庆",
     "档": "吉", "权重": 16, "对称": True, "确定度": "确证",
     "备注": "「木火通明」为通行说法。"},
    {"a": 5, "b": 6, "名目": "五六（土金）", "象": "权责 · 缓滞",
     "档": "平", "权重": -6, "对称": True, "确定度": "⚠️待核实",
     "备注": "土生金，按五行本应偏吉；因五黄在场故取负低权。"},
    {"a": 5, "b": 7, "名目": "五七（土金·五黄在场）", "象": "阻 · 破损",
     "档": "平", "权重": -8, "对称": True, "确定度": "⚠️待核实",
     "备注": "五黄与七赤同宫，各家有「五七」之名。"},
    {"a": 5, "b": 9, "名目": "五九（火土相生·五黄在场）", "象": "燥 · 声名",
     "档": "平", "权重": -4, "对称": True, "确定度": "⚠️待核实",
     "备注": "火生土，反使五黄得生，故仍取小负。"},
    {"a": 5, "b": 1, "名目": "五一（土克水·五黄在场）", "象": "阻 · 文书受抑",
     "档": "凶", "权重": -12, "对称": True, "确定度": "⚠️待核实",
     "备注": "五黄克一白，传统归「五黄在场则不论生克先取负」。"},
    {"a": 5, "b": 3, "名目": "五三（木克土·五黄在场）", "象": "冲动 · 滞",
     "档": "凶", "权重": -12, "对称": True, "确定度": "⚠️待核实",
     "备注": "三碧克五黄，动象与土煞相激。"},
    {"a": 5, "b": 4, "名目": "五四（木克土·五黄在场）", "象": "文滞 · 阻",
     "档": "凶", "权重": -12, "对称": True, "确定度": "⚠️待核实",
     "备注": "四绿克五黄。"},
    {"a": 5, "b": 8, "名目": "五八（土土比和·五黄在场）", "象": "阻 · 积蓄受抑",
     "档": "平", "权重": -6, "对称": True, "确定度": "⚠️待核实",
     "备注": "八白与五黄同属土，比和而五黄在场，取小负。"},
    {"a": 5, "b": 5, "名目": "双五（山向皆五）", "象": "阻塞 · 极静",
     "档": "大凶", "权重": -40, "对称": True, "确定度": "⚠️待核实",
     "备注": "一宫同得山向二五黄，九星盘内极罕见；古籍无统一断法。"},
    {"a": 6, "b": 7, "名目": "六七交剑（交剑煞）", "象": "是非 · 官讼 · 争执",
     "档": "凶", "权重": -20, "对称": True, "确定度": "确证",
     "备注": "「六七交剑」为通行名目。"},
    {"a": 6, "b": 8, "名目": "六八为足（富贵）", "象": "积蓄 · 权财 · 稳固",
     "档": "大吉", "权重": 30, "对称": True, "确定度": "确证",
     "备注": "「六八为足」为通行名目，本表最高正权。"},
    {"a": 7, "b": 9, "名目": "九七合辙（回禄）", "象": "火 · 燥 · 破损",
     "档": "凶", "权重": -22, "对称": True, "确定度": "确证",
     "备注": "「九七合辙，回禄之灾」；传统与火事相联，本模块不作任何事故推断。"},
    {"a": 8, "b": 9, "名目": "八九（土火相生）", "象": "喜庆 · 积蓄",
     "档": "吉", "权重": 18, "对称": True, "确定度": "⚠️待核实",
     "备注": "八白九紫同宫，传统多归喜；名目不如一四/六八稳定。"},
    {"a": 3, "b": 8, "名目": "三八（木克土）", "象": "耗损 · 滞",
     "档": "凶", "权重": -14, "对称": True, "确定度": "⚠️待核实",
     "备注": "按五行「木克土」立名。"},
    {"a": 2, "b": 9, "名目": "二九（火生土）", "象": "名声 · 燥",
     "档": "吉", "权重": 10, "对称": True, "确定度": "⚠️待核实",
     "备注": "火生土，传统偏吉；亦有因二黑在场而取平者。"},
    {"a": 1, "b": 8, "名目": "一八（土克水）", "象": "阻 · 缓",
     "档": "平", "权重": 4, "对称": True, "确定度": "⚠️待核实",
     "备注": "按五行「土克水」应偏负；因八白权重独高而取小正，属本模块约定。"},
    {"a": 1, "b": 2, "名目": "一二（土克水）", "象": "阻 · 病符在场",
     "档": "凶", "权重": -12, "对称": True, "确定度": "⚠️待核实",
     "备注": "二黑在场，故取负。"},
    {"a": 3, "b": 4, "名目": "三四（木木比和）", "象": "文 · 争",
     "档": "平", "权重": 2, "对称": True, "确定度": "⚠️待核实",
     "备注": "同气比和，传统或归文昌、或归兄弟争。"},
    {"a": 6, "b": 9, "名目": "六九（火克金）", "象": "折损 · 燥",
     "档": "凶", "权重": -12, "对称": True, "确定度": "⚠️待核实",
     "备注": "按五行「火克金」立名。"},
    {"a": 7, "b": 8, "名目": "七八（土生金）", "象": "积蓄 · 肃",
     "档": "吉", "权重": 10, "对称": True, "确定度": "⚠️待核实",
     "备注": "土生金，传统偏吉。"},
    # ---- 双星同星（山向同气：两盘在同一宫得同一星）----
    {"a": 1, "b": 1, "名目": "双一（同气贪狼）", "象": "人缘 · 文书叠加",
     "档": "吉", "权重": 12, "对称": True, "确定度": "⚠️待核实",
     "备注": "同星重见，传统或称「同气」；两名目并存，取低权正分。"},
    {"a": 2, "b": 2, "名目": "双二（同气巨门）", "象": "病符叠加 · 阻",
     "档": "凶", "权重": -16, "对称": True, "确定度": "⚠️待核实",
     "备注": "二黑重见，传统归「病符」加重；不据此推断健康状况。"},
    {"a": 3, "b": 3, "名目": "双三（同气禄存）", "象": "争斗叠加",
     "档": "凶", "权重": -14, "对称": True, "确定度": "⚠️待核实",
     "备注": "三碧重见。"},
    {"a": 4, "b": 4, "名目": "双四（同气文曲）", "象": "文昌叠加",
     "档": "吉", "权重": 10, "对称": True, "确定度": "⚠️待核实",
     "备注": "四绿重见，传统多归文昌。"},
    {"a": 6, "b": 6, "名目": "双六（同气武曲）", "象": "权责叠加",
     "档": "吉", "权重": 16, "对称": True, "确定度": "⚠️待核实",
     "备注": "六白重见。"},
    {"a": 7, "b": 7, "名目": "双七（同气破军）", "象": "破损叠加 · 肃",
     "档": "凶", "权重": -16, "对称": True, "确定度": "⚠️待核实",
     "备注": "七赤重见。"},
    {"a": 8, "b": 8, "名目": "双八（同气左辅）", "象": "田宅 · 积蓄叠加",
     "档": "吉", "权重": 20, "对称": True, "确定度": "⚠️待核实",
     "备注": "八白重见；八运时尤常被提及，本模块只记结构。"},
    {"a": 9, "b": 9, "名目": "双九（同气右弼）", "象": "喜庆叠加 · 燥",
     "档": "吉", "权重": 16, "对称": True, "确定度": "⚠️待核实",
     "备注": "九紫重见；亦有因火过旺而取平者。"},
)


def _build_duel_lookup() -> Dict[Tuple[int, int], Dict[str, Any]]:
    """把 DUAL_TABLE 展开成 (山星, 向星) → 行 的查找表（对称项双向登记）。"""
    out: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for row in DUAL_TABLE:
        a, b = int(row["a"]), int(row["b"])
        out[(a, b)] = row
        if row.get("对称", True):
            out[(b, a)] = row
    return out


#: (山星, 向星) → 双星行。
DUAL_LOOKUP: Dict[Tuple[int, int], Dict[str, Any]] = _build_duel_lookup()

#: 五行生克（本模块自持，不依赖 core 的常量命名）。
_WX_SHENG: Dict[str, str] = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
_WX_KE: Dict[str, str] = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

#: 五行兜底的分值：相生 / 比和 / 相克。
WX_FALLBACK_SCORE: Dict[str, int] = {"相生": 8, "比和": 0, "相克": -10}


def wx_relation(a: int, b: int) -> Tuple[str, int, str]:
    """两星五行的关系 → ``(关系, 分值, 说明)``。

    关系取 ``"相生"`` / ``"比和"`` / ``"相克"``；
    分值见 :data:`WX_FALLBACK_SCORE`。
    """
    wa, wb = STAR_WX[int(a)], STAR_WX[int(b)]
    if wa == wb:
        return ("比和", WX_FALLBACK_SCORE["比和"], "两星同属%s，比和" % wa)
    if _WX_SHENG[wa] == wb:
        return ("相生", WX_FALLBACK_SCORE["相生"], "%s生%s" % (wa, wb))
    if _WX_SHENG[wb] == wa:
        return ("相生", WX_FALLBACK_SCORE["相生"], "%s生%s" % (wb, wa))
    if _WX_KE[wa] == wb:
        return ("相克", WX_FALLBACK_SCORE["相克"], "%s克%s" % (wa, wb))
    return ("相克", WX_FALLBACK_SCORE["相克"], "%s克%s" % (wb, wa))


def _grade_from_score(score: int) -> str:
    if score >= 18:
        return "大吉"
    if score >= 8:
        return "吉"
    if score <= -22:
        return "大凶"
    if score <= -12:
        return "凶"
    return "平"


def dual_grade(shan_star: int, xiang_star: int) -> Dict[str, Any]:
    """双星组合判：先查 :data:`DUAL_LOOKUP`，未列组合用五行生克兜底。

    :return: ``{"山星","向星","名目","象","档","权重","确定度","备注","来源"}``
    """
    a, b = int(shan_star), int(xiang_star)
    row = DUAL_LOOKUP.get((a, b))
    if row is not None:
        return {
            "山星": a, "向星": b,
            "名目": row["名目"], "象": row["象"],
            "档": row["档"], "权重": int(row["权重"]),
            "确定度": row["确定度"], "备注": row["备注"],
            "来源": "双星表",
        }
    rel, score, why = wx_relation(a, b)
    return {
        "山星": a, "向星": b,
        "名目": "未列组合（五行兜底：%s）" % rel,
        "象": why,
        "档": _grade_from_score(score),
        "权重": score,
        "确定度": "⚠️待核实",
        "备注": "本表未收此组合，按两星五行生克给默认分；五行断双星是通行兜底法，细则各家不一。",
        "来源": "五行兜底",
    }


# ==========================================================================
# 三、五黄到宫表（§18.3）
# ==========================================================================
# 传统口径：五黄「宜静不宜动」，所到之宫按位置类型给基础负分；年月日时
# 四盘的五黄若再落同一宫，则**逐层叠加**（权重单调）。

#: 五黄位置类型 → 基础分。
WUHUANG_ROLE_BASE: Dict[str, int] = {
    "坐山宫": -20,
    "向首宫": -20,
    "中宫": -12,
    "其他宫": -4,
}

#: 年月日时四盘五黄叠加，每多一层的追加分（负）。
WUHUANG_LAYER_STEP: int = -6

#: 五黄位置类型的说明（供输出）。
WUHUANG_NAMES: Dict[str, str] = {
    "坐山宫": "五黄落坐山宫：传统归「山宫受五黄」",
    "向首宫": "五黄落向首宫：传统归「向宫受五黄」",
    "中宫": "五黄落中宫：传统归「五黄入中」",
    "其他宫": "五黄落旁宫：传统归「五黄在客位」",
}


def wuhuang_role(pal: int, g_shan: int, g_xiang: int) -> str:
    """某宫在宅盘里的位置类型：坐山宫 / 向首宫 / 中宫 / 其他宫。"""
    p = int(pal)
    if p == int(g_shan):
        return "坐山宫"
    if p == int(g_xiang):
        return "向首宫"
    if p == 5:
        return "中宫"
    return "其他宫"


def wuhuang_base(role: str) -> int:
    """五黄基础分（按位置类型）；未知类型按「其他宫」处理。"""
    return int(WUHUANG_ROLE_BASE.get(role, WUHUANG_ROLE_BASE["其他宫"]))


def wuhuang_layer_penalty(layers: int) -> int:
    """年月日时四盘五黄叠加的追加分：``-6 × 层数``（层数越多越负，单调）。"""
    n = int(layers)
    if n <= 0:
        return 0
    return WUHUANG_LAYER_STEP * n


# ==========================================================================
# 四、四盘叠加权重（§18.4）
# ==========================================================================
# 运 / 年 / 月 / 日 / 时 五个「入中星」各自的权重。
# 口径：**只论飞星、峦头不论**；年月日时属「日家选择」层面，不是宅命盘。

#: 各层权重。
LAYER_WEIGHTS: Dict[str, float] = {
    "运": 1.0,
    "年": 0.5,
    "月": 0.3,
    "日": 0.2,
    "时": 0.1,
}

#: 「年月日时」开关的取值 → 实际参与的层。
YEAR_MONTH_DAY_HOUR_MODES: Dict[str, Tuple[str, ...]] = {
    "全用": ("年", "月", "日", "时"),
    "仅年月": ("年", "月"),
}

#: 开关默认值。
OPTION_DEFAULTS: Dict[str, Any] = {
    "五黄寄宫": "艮8",
    "下卦": "下卦",
    "年月日时": "全用",
}

#: 五黄寄宫开关 → ``jigong`` 参数。
JIGONG_NAMES: Dict[str, int] = {
    "坤2": 2, "艮8": 8,
    "2": 2, "8": 8,
    "坤": 2, "艮": 8,
}

#: 下卦/替卦开关 → ``jianxiang_mode`` 参数。
JIANXIANG_NAMES: Dict[str, str] = {
    "下卦": "xiagua", "替卦": "tigua",
    "xiagua": "xiagua", "tigua": "tigua",
}

#: 允许出现在 options 里的键（其余进「未识别开关」回显）。
_OPTION_KEYS: Tuple[str, ...] = (
    "五黄寄宫", "下卦", "年月日时",
    # 扩展键：便于只给 inst 时直接排宅盘
    "坐山", "向首", "运", "年干支换年",
)


# ==========================================================================
# 五、三般卦 / 父母三般卦 / 连珠 / 零正（§18.5）
# ==========================================================================
# 三般卦的「三般」= 一四七 / 二五八 / 三六九 三组（洛书数与河图生成数的三组
# 对应）。⚠️待核实：各家对「三般卦」的定义不统一，本模块采用「同组即同气」
# 的可数条件，只作结构标签。

#: 三组 → 组内星号。
SANBAN_GROUPS: Tuple[Tuple[int, int, int], ...] = (
    (1, 4, 7), (2, 5, 8), (3, 6, 9),
)


def sanban_gong(star: int) -> int:
    """某星属于第几组三般卦：0/1/2。"""
    s = wrap9(int(star))
    for i, grp in enumerate(SANBAN_GROUPS):
        if s in grp:
            return i
    raise ValueError("星号须在 1..9：%r" % (star,))  # 不可达


def sanban(yun: int, shan_center: int, xiang_center: int) -> Dict[str, Any]:
    """三般卦：山星入中 / 向星入中 / 当运星 三者同组。

    :return: ``{"成立","组","三星","说明"}``
    """
    ys, ss, xs = wrap9(int(yun)), wrap9(int(shan_center)), wrap9(int(xiang_center))
    groups = (sanban_gong(ys), sanban_gong(ss), sanban_gong(xs))
    ok = len(set(groups)) == 1
    grp = SANBAN_GROUPS[groups[0]] if ok else None
    return {
        "成立": ok,
        "组": ("%d%d%d" % grp) if grp else None,
        "三星": (ys, ss, xs),
        "说明": (
            "运星%s、山星%s、向星%s 同属三般卦第 %d 组 %s"
            % (ys, ss, xs, groups[0] + 1, "%d%d%d" % SANBAN_GROUPS[groups[0]])
            if ok else
            "运星%s(第%d组)、山星%s(第%d组)、向星%s(第%d组) 不同组，三般卦不成立"
            % (ys, groups[0] + 1, ss, groups[1] + 1, xs, groups[2] + 1)
        ),
    }


def fumu_sanban(yun: int, g_shan: int, g_xiang: int,
                pan_yun: Mapping[int, int]) -> Dict[str, Any]:
    """父母三般卦：三盘运星（坐山宫 / 向首宫 / 中宫）同属一组三般卦。

    :return: ``{"成立","组","三星","说明"}``
    """
    ys = wrap9(int(pan_yun[int(g_shan)]))
    yc = wrap9(int(pan_yun[5]))
    yx = wrap9(int(pan_yun[int(g_xiang)]))
    groups = (sanban_gong(ys), sanban_gong(yc), sanban_gong(yx))
    ok = len(set(groups)) == 1
    return {
        "成立": ok,
        "组": ("%d%d%d" % SANBAN_GROUPS[groups[0]]) if ok else None,
        "三星": (ys, yc, yx),
        "说明": (
            "坐山宫运星%s、中宫运星%s、向首宫运星%s 同组，父母三般卦成立"
            % (ys, yc, yx) if ok else
            "坐山宫运星%s、中宫运星%s、向首宫运星%s 不同组，父母三般卦不成立"
            % (ys, yc, yx)
        ),
    }


def _three_in_row(stars: Sequence[int]) -> bool:
    """三星数序是否相连（允许 8-9-1 这类模 9 回绕）。"""
    s = [int(x) for x in stars]
    for base in s:
        if sorted((x - base) % 9 for x in s) == [0, 1, 2]:
            return True
    return False


def lianzhu_gong(pan_yun: Mapping[int, int], pan_shan: Mapping[int, int],
                 pan_xiang: Mapping[int, int]) -> List[int]:
    """连珠：某宫内三盘（运星/山星/向星）**三星数序相连**（模 9，如 3-4-5、8-9-1）。

    ⚠️待核实：「连珠」各家定义不一（有「两星相连」与「三盘相连」两说），
    此处取较严的「三盘相连」版本；「两星相连」几乎每宫都成立，不具区分度。
    """
    out: List[int] = []
    for pal in range(1, 10):
        if _three_in_row((int(pan_yun[pal]), int(pan_shan[pal]), int(pan_xiang[pal]))):
            out.append(pal)
    return out


def lingzheng(yun: int) -> Dict[str, Any]:
    """零正：正神 = 当运星的本位宫，零神 = 其对宫（洛书合十对宫）。

    :return: ``{"正神宫","零神宫","正神卦","零神卦","正神方位","零神方位","说明"}``
    """
    y = wrap9(int(yun))
    zg = y
    lg = OPPOSITE[y]
    return {
        "正神宫": zg,
        "零神宫": lg,
        "正神卦": PALACE_GUA[zg],
        "零神卦": PALACE_GUA[lg],
        "正神方位": PALACE_DIR[zg],
        "零神方位": PALACE_DIR[lg],
        "说明": "第%d运：正神在%s宫（%s），零神在%s宫（%s）"
                % (y, PALACE_GUA[zg], PALACE_DIR[zg], PALACE_GUA[lg], PALACE_DIR[lg]),
    }


# ==========================================================================
# 六、评分与档位（§18.6）
# ==========================================================================


def clamp(value: float, low: int = -100, high: int = 100) -> int:
    """把分值夹到 ``[low, high]``，四舍五入成整数。"""
    try:
        v = int(round(float(value)))
    except (TypeError, ValueError):
        v = 0
    return max(int(low), min(int(high), v))


def grade_of(score: float) -> str:
    """分值 → 档位。阈值：>=50 大吉 / 20..49 吉 / -19..19 平 / -49..-20 凶 / <=-50 大凶。"""
    s = clamp(score)
    if s >= 50:
        return "大吉"
    if s >= 20:
        return "吉"
    if s >= -19:
        return "平"
    if s >= -49:
        return "凶"
    return "大凶"


# ==========================================================================
# 七、开关归一
# ==========================================================================


def normalize_options(options: Optional[Any] = None) -> Tuple[Dict[str, Any], List[str]]:
    """把 ``options`` 归一成合法开关字典（**绝不抛异常**）。

    :param options: 可以是 dict / :class:`wushu.options.Options` / None
    :return: ``(生效开关, 未识别或已修正的键列表)``
    """
    eff = dict(OPTION_DEFAULTS)
    notes: List[str] = []
    if options is None:
        return eff, notes
    raw: Dict[str, Any]
    if isinstance(options, Mapping):
        raw = dict(options)
    else:
        # 容忍 dataclass 形式的 Options：只取本模块认识的字段
        raw = {}
        for key in _OPTION_KEYS:
            if hasattr(options, key):
                raw[key] = getattr(options, key)
        if hasattr(options, "year_divide"):
            raw.setdefault("年干支换年", getattr(options, "year_divide"))
        if not raw:
            notes.append("options 类型 %s 无法识别，已忽略" % type(options).__name__)
    for key in _OPTION_KEYS:
        if key not in raw:
            continue
        val = raw[key]
        if key == "五黄寄宫":
            if str(val) in JIGONG_NAMES:
                eff[key] = str(val)
            else:
                notes.append("五黄寄宫=%r 非法（应为 坤2 / 艮8），已回退默认 %r"
                             % (val, eff[key]))
        elif key == "下卦":
            if str(val) in JIANXIANG_NAMES:
                eff[key] = str(val)
            else:
                notes.append("下卦=%r 非法（应为 下卦 / 替卦），已回退默认 %r"
                             % (val, eff[key]))
        elif key == "年月日时":
            if str(val) in YEAR_MONTH_DAY_HOUR_MODES:
                eff[key] = str(val)
            else:
                notes.append("年月日时=%r 非法（应为 全用 / 仅年月），已回退默认 %r"
                             % (val, eff[key]))
        else:
            eff[key] = val
    for key in raw:
        if key not in _OPTION_KEYS:
            notes.append("未识别开关 %r（已忽略）" % (key,))
    return eff, notes


# ==========================================================================
# 八、对外入口
# ==========================================================================


def _entry(item: str, value: Any, fortune: str, weight: float,
           basis: str, counted: bool = True, **extra: Any) -> Dict[str, Any]:
    """造一条「条目」。必备字段见 :data:`ENTRY_KEYS`，``extra`` 追加机器可读字段。"""
    row = {
        "项": str(item),
        "值": value,
        "吉凶": str(fortune),
        "权重": round(float(weight), 2),
        "依据": str(basis),
        "计入": bool(counted),
    }
    row.update(extra)
    return row


def _base_doc_bits() -> List[str]:
    return [
        "docs/09 §18.1 九星性情表",
        "docs/09 §18.2 双星组合表",
        "docs/09 §18.3 五黄到宫与叠加",
        "docs/09 §18.4 四盘叠加",
        "docs/09 §18.5 三般卦 / 连珠 / 零正",
        "docs/09 §18.6 评分与档位",
        "docs/09 §10.2 宅盘结构键",
        "docs/09 §12 流派开关",
    ]


def _describe(opts: Mapping[str, Any], result: Optional[Mapping[str, Any]],
              source: str, notes: Sequence[str]) -> Dict[str, Any]:
    """口径回显：每个开关都要能被复现。"""
    inner = {}
    if isinstance(result, Mapping) and isinstance(result.get("口径"), Mapping):
        inner = dict(result["口径"])
    out = {
        "五黄寄宫": opts.get("五黄寄宫"),
        "下卦": opts.get("下卦"),
        "年月日时": opts.get("年月日时"),
        "年干支换年": inner.get("年干支换年", opts.get("年干支换年")),
        "月序": inner.get("月序"),
        "日星起法": inner.get("日星起法"),
        "排盘来源": source,
        "评分模型": "Σ(计入条目的权重) → 四舍五入 → clamp(-100, 100)",
        "档位阈值": ">=50 大吉 | 20..49 吉 | -19..19 平 | -49..-20 凶 | <=-50 大凶",
        "注": [
            "飞星吉凶属形理之争，本模块只做数理层面（峦头不论）。",
            "年月日时四盘属「日家选择」层面，非宅命盘。",
            "⚠️待核实：双星断流派、五黄寄宫、替卦起星、日时盘是否入断。",
        ],
    }
    if notes:
        out["开关提示"] = list(notes)
    return out


def _time_layer_entries(res: Mapping[str, Any], layers: Sequence[str]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """年月日时四层：每年/月/日/时星入中 → 性情权重 × 层权重（**不计入宅盘分**）。"""
    tf = res.get("时间飞星")
    entries: List[Dict[str, Any]] = []
    detail: Dict[str, Any] = {}
    total = 0.0
    if not isinstance(tf, Mapping):
        return entries, {"合计": 0, "档位": "无评估"}
    for name in layers:
        row = tf.get(name)
        if not isinstance(row, Mapping):
            continue
        star = int(row.get("入中", 5))
        temper = STAR_TEMPER[star]
        w = round(float(temper["权重"]) * LAYER_WEIGHTS.get(name, 0.0), 2)
        total += w
        detail[name] = {
            "入中": star,
            "星名": STAR_NAME[star],
            "五黄宫": row.get("五黄宫"),
            "层权重": LAYER_WEIGHTS.get(name, 0.0),
            "性情权重": temper["权重"],
            "得分": w,
        }
        entries.append(_entry(
            "时间层·%s星入中" % name,
            "%s入中（%s；五黄落%s宫）"
            % (STAR_NAME[star], temper["象"], PALACE_GUA[int(row.get("五黄宫", 5))]),
            temper["自评档"], w, "docs/09 §18.4", counted=False,
            层=name, 入中=star,
        ))
    detail["合计"] = clamp(total)
    detail["档位"] = grade_of(total) if layers else "无评估"
    return entries, detail


def evaluate(inst: Any, result: Optional[Mapping[str, Any]] = None,
             options: Optional[Any] = None) -> dict:
    """玄空飞星吉凶评估入口（**绝不抛异常**）。

    :param inst: :class:`wushu.core.Instant`；若给了 ``result`` 可传 None
    :param result: :func:`wushu.fengshui.xuankong` 的返回；缺省时内部调用
    :param options: 开关字典，见 :data:`OPTION_DEFAULTS`

    :return: 见模块 docstring 与文档 §18.6。缺坐向时 ``档位 == "无评估"``。
    """
    opts, notes = normalize_options(options)
    try:
        return _evaluate_impl(inst, result, opts, notes)
    except Exception as exc:  # noqa: BLE001 —— 契约要求绝不抛异常
        return {
            "术": XUAN_KONG_WEIGHT,
            "档位": "无评估",
            "分值": 0,
            "条目": [
                _entry("评估异常", "%s: %s" % (type(exc).__name__, exc),
                       "参考", 0, "docs/09 §18.6", counted=False),
                _entry("免责", DISCLAIMER, "参考", 0, "docs/09 §18", counted=False),
            ],
            "依据": _base_doc_bits(),
            "口径": _describe(opts, result, "异常兜底", notes),
            "说明": DISCLAIMER + " 评估过程出现异常，已整体降级为「无评估」。",
        }


def _no_eval(opts: Mapping[str, Any], notes: Sequence[str],
             reason: str, res: Optional[Mapping[str, Any]] = None,
             source: str = "无排盘") -> dict:
    """无坐向 / 无法排盘时的统一返回：档位「无评估」，分值 0。"""
    entries: List[Dict[str, Any]] = []
    detail: Dict[str, Any] = {"合计": 0, "档位": "无评估"}
    if isinstance(res, Mapping):
        layers = YEAR_MONTH_DAY_HOUR_MODES[str(opts.get("年月日时", "全用"))]
        time_entries, detail = _time_layer_entries(res, layers)
        entries.extend(time_entries)
        yun = (res.get("三元九运") or {}).get("运")
        if yun:
            lz = lingzheng(yun)
            entries.append(_entry(
                "零正方位（参考）",
                lz["说明"], "参考", 0, "docs/09 §18.5", counted=False,
            ))
        san = res.get("方位煞")
        if isinstance(san, Mapping) and isinstance(san.get("三煞"), Mapping):
            entries.append(_entry(
                "三煞方位（参考）",
                "%s（%s）" % (san["三煞"].get("方位"), san["三煞"].get("卦宫")),
                "参考", 0, "docs/09 §9.2", counted=False,
            ))
        if isinstance(san, Mapping) and isinstance(san.get("太岁"), Mapping):
            entries.append(_entry(
                "太岁/岁破方位（参考）",
                "太岁在%s宫、岁破在%s宫"
                % (san["太岁"].get("卦"), (san.get("岁破") or {}).get("卦")),
                "参考", 0, "docs/09 §9.3", counted=False,
            ))
    entries.insert(0, _entry("坐向", reason, "参考", 0, "docs/09 §18", counted=False))
    # 契约要求「条目」≥4 条：资料不足时用通用条目补齐（权重一律 0，不影响分值）
    for item, value in (
        ("免责", DISCLAIMER),
        ("⚠️待核实", "双星断流派、五黄寄宫、替卦起星、日时盘是否入断"),
        ("评分模型", "Σ(计入条目权重) → 四舍五入 → clamp(-100, 100)"),
        ("档位阈值", ">=50 大吉 | 20..49 吉 | -19..19 平 | -49..-20 凶 | <=-50 大凶"),
    ):
        if len(entries) >= 4:
            break
        entries.append(_entry(item, value, "参考", 0, "docs/09 §18.6", counted=False))
    return {
        "术": XUAN_KONG_WEIGHT,
        "档位": "无评估",
        "分值": 0,
        "条目": entries,
        "依据": _base_doc_bits(),
        "口径": _describe(opts, res, source, notes),
        "说明": DISCLAIMER + " 本次未给出档位：%s。" % reason,
        "时间层": detail,
    }


def _evaluate_impl(inst: Any, result: Optional[Mapping[str, Any]],
                   opts: Mapping[str, Any], notes: Sequence[str]) -> dict:
    """真正的评估流程。"""
    # ---- 0. 取盘 ----
    res = result
    source = "外部传入 result"
    if res is None:
        if inst is None:
            return _no_eval(opts, notes, "既未提供 inst 也未提供 result，无法排盘")
        shan = opts.get("坐山")
        xiang = opts.get("向首")
        yun = opts.get("运")
        res = xuankong(
            inst, shan, xiang,
            yun=(int(yun) if yun is not None else None),
            year_divide=opts.get("年干支换年"),
            jianxiang_mode=JIANXIANG_NAMES[str(opts.get("下卦", "下卦"))],
            jigong=JIGONG_NAMES[str(opts.get("五黄寄宫", "艮8"))],
        )
        source = "内部调用 fengshui.xuankong"
    if not isinstance(res, Mapping):
        return _no_eval(opts, notes, "result 不是映射对象，无法读取盘面", None, source)

    zp = res.get("宅盘")
    if not isinstance(zp, Mapping) or not zp:
        return _no_eval(opts, notes, "玄空断吉凶需坐向，未提供", res, source)

    # ---- 1. 拆盘 ----
    st = zp.get("结构") or {}
    pan_yun = zp.get("运盘") or {}
    pan_shan = zp.get("山盘") or {}
    pan_xiang = zp.get("向盘") or {}
    try:
        g_shan = int(st.get("坐山宫"))
        g_xiang = int(st.get("向首宫"))
        yun = int((res.get("三元九运") or {}).get("运"))
        for pan in (pan_yun, pan_shan, pan_xiang):
            if len(pan) != 9:
                return _no_eval(opts, notes, "盘面数据不完整（三盘各需 9 宫）", res, source)
    except (TypeError, ValueError):
        return _no_eval(opts, notes, "宅盘结构键缺失，无法定位坐山宫/向首宫", res, source)

    entries: List[Dict[str, Any]] = []

    # ---- 2. 双星组合（坐山宫 / 向首宫）----
    d_shan = dual_grade(pan_shan[g_shan], pan_xiang[g_shan])
    d_xiang = dual_grade(pan_shan[g_xiang], pan_xiang[g_xiang])
    entries.append(_entry(
        "双星组合（坐山宫）",
        "%s宫 山星%d 向星%d → %s（%s）"
        % (PALACE_GUA[g_shan], d_shan["山星"], d_shan["向星"], d_shan["名目"], d_shan["象"]),
        d_shan["档"], d_shan["权重"] * 1.0, "docs/09 §18.2",
        宫=g_shan, 山星=d_shan["山星"], 向星=d_shan["向星"],
        名目=d_shan["名目"], 系数=1.0, 来源=d_shan["来源"], 确定度=d_shan["确定度"],
    ))
    entries.append(_entry(
        "双星组合（向首宫）",
        "%s宫 山星%d 向星%d → %s（%s）"
        % (PALACE_GUA[g_xiang], d_xiang["山星"], d_xiang["向星"], d_xiang["名目"], d_xiang["象"]),
        d_xiang["档"], round(d_xiang["权重"] * 0.8, 2), "docs/09 §18.2",
        宫=g_xiang, 山星=d_xiang["山星"], 向星=d_xiang["向星"],
        名目=d_xiang["名目"], 系数=0.8, 来源=d_xiang["来源"], 确定度=d_xiang["确定度"],
    ))

    # ---- 3. 九星性情（中宫运星 / 坐山星 / 向首星）----
    t_yun = STAR_TEMPER[yun]
    entries.append(_entry(
        "中宫运星（当运之气）",
        "%s入中（%s）" % (STAR_NAME[yun], t_yun["象"]),
        t_yun["自评档"], round(t_yun["权重"] * LAYER_WEIGHTS["运"], 2),
        "docs/09 §18.1", 星=yun, 系数=LAYER_WEIGHTS["运"],
    ))
    s_dao_shan = int(st.get("山星到山"))
    x_dao_xiang = int(st.get("向星到向"))
    t_ss = STAR_TEMPER[wrap9(s_dao_shan)]
    t_xs = STAR_TEMPER[wrap9(x_dao_xiang)]
    entries.append(_entry(
        "坐山星性情（山星到山）",
        "%s到坐山宫（%s）" % (STAR_NAME[wrap9(s_dao_shan)], t_ss["象"]),
        t_ss["自评档"], round(t_ss["权重"] * 0.5, 2), "docs/09 §18.1",
        星=wrap9(s_dao_shan), 系数=0.5,
    ))
    entries.append(_entry(
        "向首星性情（向星到向）",
        "%s到向首宫（%s）" % (STAR_NAME[wrap9(x_dao_xiang)], t_xs["象"]),
        t_xs["自评档"], round(t_xs["权重"] * 0.5, 2), "docs/09 §18.1",
        星=wrap9(x_dao_xiang), 系数=0.5,
    ))

    # ---- 4. 五黄到宫（三盘取最重）----
    wh = {k: int(v) for k, v in (zp.get("五黄") or {}).items() if k in ("运盘", "山盘", "向盘")}
    roles = {k: wuhuang_role(p, g_shan, g_xiang) for k, p in wh.items()}
    best_role = min((wuhuang_base(r) for r in roles.values()), default=wuhuang_base("其他宫"))
    best_key = [k for k, r in roles.items() if wuhuang_base(r) == best_role]
    entries.append(_entry(
        "五黄到宫（运/山/向三盘取最重）",
        "；".join("%s五黄落%s宫(%s)" % (k, PALACE_GUA[p], roles[k]) for k, p in wh.items()),
        "大凶" if best_role <= -20 else ("凶" if best_role <= -12 else "平"),
        best_role, "docs/09 §18.3",
        各盘=wh, 各盘位置类型=roles, 取重=best_key,
    ))

    # ---- 5. 双五（山向皆五黄同宫）----
    shuangwu = [p for p in range(1, 10) if pan_shan[p] == 5 and pan_xiang[p] == 5]
    entries.append(_entry(
        "双五（山向皆五黄同宫）",
        ("宫 %s 山星向星皆五黄" % shuangwu) if shuangwu else "无",
        "大凶" if shuangwu else "平",
        -10 if shuangwu else 0, "docs/09 §18.3", 宫=shuangwu,
    ))

    # ---- 6. 五黄叠加（年月日时）----
    layers = YEAR_MONTH_DAY_HOUR_MODES[str(opts.get("年月日时", "全用"))]
    time_entries, time_detail = _time_layer_entries(res, layers)
    tf = res.get("时间飞星") or {}
    hit_layers = []
    for name in layers:
        row = tf.get(name) or {}
        pal = row.get("五黄宫")
        if pal is not None and int(pal) in (g_shan, g_xiang):
            hit_layers.append("%s(落%s宫)" % (name, PALACE_GUA[int(pal)]))
    n_layer = len(hit_layers)
    entries.append(_entry(
        "五黄叠加（年月日时四盘）",
        ("%d 层五黄落坐山/向首宫：%s" % (n_layer, "、".join(hit_layers)))
        if n_layer else "年月日时四盘五黄均未落坐山/向首宫",
        "凶" if n_layer else "平",
        wuhuang_layer_penalty(n_layer), "docs/09 §18.3",
        命中层=hit_layers, 层数=n_layer, 每层=WUHUANG_LAYER_STEP,
    ))
    entries.extend(time_entries)

    # ---- 7. 结构项：当运星到山 / 到向 / 双旺 ----
    dao_shan = wrap9(s_dao_shan) == yun
    dao_xiang = wrap9(x_dao_xiang) == yun
    entries.append(_entry(
        "当运星到山",
        ("是（%s到坐山宫）" % STAR_NAME[yun]) if dao_shan else "否", 
        "吉" if dao_shan else "平", 8 if dao_shan else 0, "docs/09 §10.2", 成立=dao_shan,
    ))
    entries.append(_entry(
        "当运星到向",
        ("是（%s到向首宫）" % STAR_NAME[yun]) if dao_xiang else "否",
        "吉" if dao_xiang else "平", 8 if dao_xiang else 0, "docs/09 §10.2", 成立=dao_xiang,
    ))
    entries.append(_entry(
        "双旺结构（到山又到向）",
        "成立（传统名目「旺山旺向」，仅结构代号，不预示具体事件）" if (dao_shan and dao_xiang) else "不成立",
        "大吉" if (dao_shan and dao_xiang) else "平",
        6 if (dao_shan and dao_xiang) else 0, "docs/09 §10.2",
        成立=bool(dao_shan and dao_xiang),
    ))

    # ---- 8. 双星同宫（山向同气）----
    same = list(st.get("双星同宫") or [])
    same_score = 0.0
    for pal in same:
        same_score += STAR_TEMPER[wrap9(int(pan_shan[pal]))]["权重"] * 0.2
    same_score = max(-10.0, min(10.0, same_score))
    entries.append(_entry(
        "双星同宫（山向同气）",
        ("宫 %s 山星=向星" % same) if same else "无",
        "平" if not same else _grade_from_score(int(same_score)), round(same_score, 2),
        "docs/09 §10.2", 宫=same,
    ))

    # ---- 9. 三般卦 / 父母三般卦 / 连珠 / 零正 ----
    sb = sanban(yun, zp.get("山星入中", 5), zp.get("向星入中", 5))
    entries.append(_entry(
        "三般卦", sb["说明"], "吉" if sb["成立"] else "平",
        6 if sb["成立"] else 0, "docs/09 §18.5",
        成立=sb["成立"], 组=sb["组"], 确定度="⚠️待核实",
    ))
    fsb = fumu_sanban(yun, g_shan, g_xiang, pan_yun)
    entries.append(_entry(
        "父母三般卦", fsb["说明"], "吉" if fsb["成立"] else "平",
        6 if fsb["成立"] else 0, "docs/09 §18.5",
        成立=fsb["成立"], 组=fsb["组"], 确定度="⚠️待核实",
    ))
    lz = lianzhu_gong(pan_yun, pan_shan, pan_xiang)
    lz_hit = g_shan in lz or g_xiang in lz
    entries.append(_entry(
        "连珠（同宫三星数序相连）",
        ("宫 %s 连珠" % lz) if lz else "无",
        "吉" if lz_hit else "平", 4 if lz_hit else 0, "docs/09 §18.5",
        宫=lz, 成立=lz_hit, 确定度="⚠️待核实",
    ))
    zl = lingzheng(yun)
    on_zheng = g_shan == zl["正神宫"] or g_xiang == zl["正神宫"]
    on_ling = g_shan == zl["零神宫"] or g_xiang == zl["零神宫"]
    entries.append(_entry(
        "零正",
        "%s；坐山/向首落正神方=%s，落零神方=%s" % (zl["说明"], on_zheng, on_ling),
        "参考", 0, "docs/09 §18.5", counted=False,
        正神宫=zl["正神宫"], 零神宫=zl["零神宫"], 落正神=on_zheng, 落零神=on_ling,
    ))

    # ---- 10. 求分 ----
    total = sum(float(e["权重"]) for e in entries if e.get("计入"))
    score = clamp(total)
    grade = grade_of(score)

    basis = _base_doc_bits() + [
        "docs/09 §13 示例盘（%s山%s向）" % (zp.get("坐山"), zp.get("向首")),
    ]
    return {
        "术": XUAN_KONG_WEIGHT,
        "档位": grade,
        "分值": score,
        "条目": entries,
        "依据": basis,
        "口径": _describe(opts, res, source, notes),
        "说明": (
            DISCLAIMER
            + " 飞星吉凶属形理之争，本模块只做数理层面（峦头不论）；"
            + "「%s山%s向，%s。」年月日时四盘属「日家选择」层面，非宅命盘。"
            % (zp.get("坐山"), zp.get("向首"), grade)
        ),
        "时间层": time_detail,
        "输入": {
            "坐山": zp.get("坐山"), "向首": zp.get("向首"),
            "运": yun, "元": (res.get("三元九运") or {}).get("元"),
            "坐山宫": g_shan, "向首宫": g_xiang,
            "山星入中": zp.get("山星入中"), "向星入中": zp.get("向星入中"),
            "合计权重": round(total, 2),
        },
    }
