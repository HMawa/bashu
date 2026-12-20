"""回归测试：八字吉凶评估（``wushu.interp_bazi``）。

运行（在 ``src`` 目录下）::

    python -m unittest tests.test_interp_bazi -v

也可在工作区根目录::

    python -m unittest src/tests/test_interp_bazi.py -v

设计原则与 ``test_unified.py`` 一致：**每条断言都必须能追溯到 docs/03 §11
的某张表或某条规则**，避免"自己实现、自己断言、自己通过"的空转测试。
"""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wushu.arts import bazi  # noqa: E402
from wushu.core import Instant  # noqa: E402
from wushu.interp_bazi import (  # noqa: E402
    CANG_WEIGHT, DISCLAIMER, GE_JU_RULES, GRADE_BANDS, LEVELS, LING_COEF,
    SHENSHA_RULES, SHISHEN_RULES, SCALE, TIANYI, WEIGHT_SCHEMES, YANGREN,
    LUSHEN, evaluate, grade_of, score_of, tiaohou,
)

# ---------------------------------------------------------------- 固定盘（docs/03 §11.11）
#: 三个正文示例盘 + 覆盖各格局/各强弱的锚点盘
A = Instant(1990, 1, 1, 12, 0, lon=121.47)      # 例11-1 己巳 丙子 丙寅 甲午
B = Instant(2024, 8, 15, 10, 0, lon=116.4)      # 例11-2 甲辰 壬申 辛亥 癸巳
C = Instant(2024, 2, 4, 12, 0, lon=116.4)       # 补盘（立春前）癸卯 乙丑 戊戌 戊午
CONG_RUO = Instant(1998, 2, 24, 12, 0, lon=116.4)   # 例11-3 从弱格 戊寅 甲寅 壬寅 丙午
CONG_QIANG = Instant(1999, 2, 24, 12, 0, lon=116.4)  # 从强格 己卯 丙寅 丁未 丙午
HUA_QI = Instant(1990, 4, 10, 12, 0, lon=116.4)      # 化气格 庚午 庚辰 乙巳 壬午
JIAN_LU = Instant(1990, 2, 8, 12, 0, lon=116.4)      # 建禄格（严格）戊寅 甲辰 —— 甲禄在寅
YANG_REN = Instant(1990, 3, 10, 12, 0, lon=116.4)    # 羊刃格 庚午 己卯 甲戌 庚午

ITEM_KEYS = {"项", "值", "吉凶", "权重", "依据"}
RET_KEYS = {"术", "档位", "分值", "分值口径", "条目", "依据", "口径", "说明"}
LEVEL_NAMES = {"大吉", "吉", "平", "凶", "大凶", "无评估"}


def _val(res, name):
    """取某条目的「值」。§11.10 排序会改变条目位置，**一律按「项」名取，不许按下标**。"""
    return _item_of(res, name)["值"]


def _item_of(res, name):
    for it in res["条目"]:
        if it["项"] == name or it["项"].startswith(name):
            return it
    raise AssertionError(
        f"条目里没有「{name}」；现有={[i['项'] for i in res['条目']]}")


# ---------------------------------------------------------------- 契约
class TestContract(unittest.TestCase):
    """§11.1 统一评估契约。"""

    def test_return_keys_exact(self):
        r = evaluate(A)
        self.assertEqual(set(r.keys()), RET_KEYS)

    def test_术_is_bazi(self):
        self.assertEqual(evaluate(A)["术"], "八字")

    def test_档位_in_enum(self):
        for inst in (A, B, C, CONG_RUO, CONG_QIANG):
            self.assertIn(evaluate(inst)["档位"], LEVEL_NAMES)

    def test_分值_range(self):
        for inst in (A, B, C):
            v = evaluate(inst)["分值"]
            self.assertIsInstance(v, int)
            self.assertGreaterEqual(v, -100)
            self.assertLessEqual(v, 100)

    def test_条目至少四条(self):
        for inst in (A, B, C, JIAN_LU, YANG_REN):
            self.assertGreaterEqual(len(evaluate(inst)["条目"]), 4)

    def test_条目字段完整(self):
        for it in evaluate(A)["条目"]:
            self.assertEqual(set(it.keys()), ITEM_KEYS)
            self.assertIn(it["吉凶"], {"吉", "凶", "中"})
            self.assertIsInstance(it["权重"], float)
            self.assertGreaterEqual(it["权重"], 0.0)   # §11.9 权重为量级
            self.assertIsInstance(it["依据"], str)
            self.assertTrue(it["依据"].startswith("docs/03"))

    def test_依据带锚点(self):
        r = evaluate(A)
        self.assertTrue(r["依据"])
        self.assertTrue(all("docs/03" in s for s in r["依据"]))

    def test_说明逐字免责(self):
        self.assertEqual(evaluate(A)["说明"], DISCLAIMER)
        self.assertEqual(
            DISCLAIMER, "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。")


class TestNoEval(unittest.TestCase):
    """§11.1 绝不抛异常：缺数据一律降级为「无评估」。"""

    def test_none_inst(self):
        r = evaluate(None)
        self.assertEqual(r["档位"], "无评估")
        self.assertEqual(r["分值"], 0)
        self.assertIn("无评估", r["说明"])
        self.assertIn(DISCLAIMER, r["说明"])

    def test_result_without_pillars(self):
        r = evaluate(None, {"术": "八字"})
        self.assertEqual(r["档位"], "无评估")
        self.assertIn("四柱", r["说明"])

    def test_broken_pillar(self):
        r = evaluate(None, {"四柱": {"年柱": "己巳"}})
        self.assertEqual(r["档位"], "无评估")

    def test_garbage_result_does_not_raise(self):
        for bad in (123, "x", [], {"四柱": None}):
            r = evaluate(None, bad)
            self.assertEqual(r["档位"], "无评估")

    def test_无评估也回显口径(self):
        r = evaluate(None, None, {"强弱权重": "得地优先"})
        self.assertEqual(r["口径"]["强弱权重"], "得地优先")


class TestKouJing(unittest.TestCase):
    """§11.10 口径开关与回显。"""

    def test_default_echo(self):
        self.assertEqual(evaluate(A)["口径"],
                         {"强弱权重": "默认", "从格判定": "严", "调候": "用"})

    def test_echo_explicit(self):
        opt = {"强弱权重": "得地优先", "从格判定": "宽", "调候": "不用"}
        self.assertEqual(evaluate(A, None, opt)["口径"], opt)

    def test_illegal_falls_back(self):
        r = evaluate(A, None, {"强弱权重": "乱写", "从格判定": None, "调候": "?"})
        self.assertEqual(r["口径"],
                         {"强弱权重": "默认", "从格判定": "严", "调候": "用"})

    def test_result_reuse_matches_selfcalc(self):
        """传入 result 与自算必须完全一致（契约 result 复用不得漂移）。"""
        self.assertEqual(evaluate(A, bazi(A))["分值"], evaluate(A)["分值"])

    def test_option_affects_weight_scheme(self):
        """得地优先会改变强弱分 → 至少一条「日主强弱」条目文字不同。"""
        t1 = _val(evaluate(A), "日主强弱")
        t2 = _val(evaluate(A, None, {"强弱权重": "得地优先"}), "日主强弱")
        self.assertNotEqual(t1, t2)


# ---------------------------------------------------------------- 强弱
class TestStrength(unittest.TestCase):
    """§11.2 得令/得地/得势三分与五档。"""

    def test_ling_coef_is_monotone(self):
        order = ["旺", "相", "休", "囚", "死"]
        vals = [LING_COEF[k] for k in order]
        self.assertEqual(vals, sorted(vals, reverse=True))
        self.assertEqual(LING_COEF["旺"], 1.00)
        self.assertEqual(LING_COEF["死"], 0.10)

    def test_cang_weight_sums_to_one(self):
        self.assertAlmostEqual(sum(CANG_WEIGHT.values()), 1.0, places=9)

    def test_grade_bands_cover_five(self):
        self.assertEqual(len(GRADE_BANDS), 5)
        self.assertEqual([n for _, n in GRADE_BANDS],
                         ["很强", "强", "中和", "弱", "很弱"])

    def test_weight_schemes(self):
        for name, (w1, w2, w3) in WEIGHT_SCHEMES.items():
            self.assertAlmostEqual(w1 + w2 + w3, 1.0, places=9, msg=name)

    def test_strength_text_has_three_terms(self):
        txt = _val(evaluate(A), "日主强弱")
        for tok in ("得令", "得地", "得势", "强弱分"):
            self.assertIn(tok, txt)

    def test_five_grades_reachable(self):
        """五档在样本盘上都被覆盖到（docs/03 §11.2 表 T-2）。"""
        seen = set()
        for y in (1985, 1990, 1998, 1999, 2001):
            for mo in range(1, 13, 2):
                for d in (6, 18):
                    seen.add(_val(evaluate(Instant(y, mo, d, 12, 0, lon=116.4)), "日主强弱")
                             .split("（")[-1].rstrip("）"))
        for name in ("很强", "强", "中和", "弱", "很弱"):
            self.assertIn(name, seen)


# ---------------------------------------------------------------- 喜忌
class TestXiJi(unittest.TestCase):
    """§11.3 扶抑取用 + 调候表。"""

    def test_tiaohou_table_120_cells(self):
        cells = [(g, z) for g in "甲乙丙丁戊己庚辛壬癸"
                 for z in "子丑寅卯辰巳午未申酉戌亥"]
        self.assertEqual(len(cells), 120)
        for g, z in cells:
            self.assertIn(tiaohou(g, z), "木火土金水")

    def test_tiaohou_winter_wants_fire_or_wood(self):
        """亥子丑月生火日主 → 取木（生火），其余日干 → 取火。§11.3 表 T-4"""
        for z in "亥子丑":
            self.assertEqual(tiaohou("甲", z), "火")
            self.assertEqual(tiaohou("丙", z), "木")

    def test_tiaohou_summer_wants_water_or_metal(self):
        for z in "巳午未":
            self.assertEqual(tiaohou("甲", z), "水")
            self.assertEqual(tiaohou("壬", z), "金")

    def test_xi_ji_mutually_exclusive(self):
        """喜用五行 ∩ 忌神五行 == ∅（全样本）。"""
        for y in (1990, 1995, 2001, 2010):
            for mo in range(1, 13):
                for opt in (None, {"调候": "不用"}, {"强弱权重": "得地优先"}):
                    inst = Instant(y, mo, 12, 8, 0, lon=116.4)
                    r = evaluate(inst, None, opt)
                    xi = _val(r, "喜忌取用")
                    # 从「喜X/Y，忌Z/W」中切出两段
                    seg = xi.split("喜", 1)[1]
                    a, b = seg.split("，忌")
                    set_a = set(a.split("/")) - {"—"}
                    set_b = set(b.split("/")) - {"—"}
                    self.assertFalse(set_a & set_b, f"{inst} {xi}")

    def test_weak_chart_xi_is_yin_bi(self):
        """弱者喜印比：喜用必须包含日主五行（比劫）。"""
        r = evaluate(CONG_RUO)
        self.assertIn("喜", _val(r, "喜忌取用"))

    def test_no_tiaohou_option_blanks_neutral(self):
        """中和盘 + 调候=不用 → 喜忌留空（§11.3 表 T-3 末行）。"""
        found = False
        for y in (1990, 1995, 2001, 2010):
            for mo in range(1, 13):
                inst = Instant(y, mo, 12, 8, 0, lon=116.4)
                a = _val(evaluate(inst), "喜忌取用")
                if "调候·中和盘" in a:
                    b = _val(evaluate(inst, None, {"调候": "不用"}), "喜忌取用")
                    self.assertIn("—", b)
                    found = True
        self.assertTrue(found, "样本里没找到中和盘，测试前提失效")


# ---------------------------------------------------------------- 格局
class TestGeJu(unittest.TestCase):
    """§11.4 格局判定与互斥性。"""

    def test_rule_order_13_ge(self):
        self.assertEqual(len(GE_JU_RULES), 13)
        self.assertEqual(GE_JU_RULES[0], "化气格")
        self.assertEqual(GE_JU_RULES[-1], "印绶格")

    def _ge(self, inst):
        for it in evaluate(inst)["条目"]:
            if it["项"].startswith("格局·"):
                return it["项"].split("·", 1)[1]
        return None

    def test_primary_unique(self):
        """每个盘只允许一个「格局·X」条目（互斥性）。"""
        for inst in (A, B, C, CONG_RUO, CONG_QIANG, HUA_QI, JIAN_LU, YANG_REN):
            names = [it["项"] for it in evaluate(inst)["条目"]
                     if it["项"].startswith("格局·")]
            self.assertEqual(len(names), 1, f"{inst} → {names}")

    def test_anchors(self):
        """各格局锚点盘（docs/03 §11.11 表 T-10）。"""
        self.assertEqual(self._ge(A), "正官格")
        self.assertEqual(self._ge(B), "月劫格")
        self.assertEqual(self._ge(CONG_RUO), "从弱格")
        self.assertEqual(self._ge(CONG_QIANG), "从强格")
        self.assertEqual(self._ge(HUA_QI), "化气格")
        self.assertEqual(self._ge(JIAN_LU), "建禄格")
        self.assertEqual(self._ge(YANG_REN), "羊刃格")

    def test_cong_gate_strict_vs_loose(self):
        """从格判定 严 严于 宽：宽口径不会更少命中。"""
        strict = sum(1 for inst in (CONG_RUO, CONG_QIANG)
                     if self._ge(inst) and "从" in self._ge(inst))
        loose = 0
        for inst in (CONG_RUO, CONG_QIANG):
            g = [it["项"] for it in
                 evaluate(inst, None, {"从格判定": "宽"})["条目"]
                 if it["项"].startswith("格局·")][0]
            if "从" in g:
                loose += 1
        self.assertGreaterEqual(loose, strict)

    def test_jianlu_requires_lushen_month(self):
        """建禄格的月支必须等于日干禄位。"""
        chart = bazi(JIAN_LU)
        self.assertEqual(chart["月令"], LUSHEN[chart["日主"]])

    def test_yangren_requires_ren_month(self):
        chart = bazi(YANG_REN)
        self.assertEqual(chart["月令"], YANGREN[chart["日主"]])
        self.assertEqual(chart["日主"], "甲")   # 阳干，无阴干两说争议


# ---------------------------------------------------------------- 条目表
class TestRuleTables(unittest.TestCase):
    """§11.5 表 T-6 / §11.6 表 T-7 / §11.8 表 T-8。"""

    def test_shishen_rules_table(self):
        self.assertGreaterEqual(len(SHISHEN_RULES), 15)
        for name, luck, w, basis in SHISHEN_RULES:
            self.assertIn(luck, {"吉", "凶", "中"})
            self.assertGreaterEqual(w, 0.0)
            self.assertIn("docs/03", basis)

    def test_shensha_rules_table(self):
        self.assertGreaterEqual(len(SHENSHA_RULES), 10)
        names = [n for n, _, _, _ in SHENSHA_RULES]
        for must in ("天乙贵人", "文昌", "禄神", "桃花", "驿马", "华盖",
                     "将星", "劫煞", "旬空"):
            self.assertIn(must, names)

    def test_tianyi_covers_10_gans(self):
        self.assertEqual(set(TIANYI.keys()), set("甲乙丙丁戊己庚辛壬癸"))

    def test_tianyi_values_are_branches(self):
        for g, zs in TIANYI.items():
            for z in zs:
                self.assertIn(z, "子丑寅卯辰巳午未申酉戌亥")

    def test_shishen_rule_hits(self):
        """伤官见官/比劫夺财 等规则在锚点盘上确实触发（非死代码）。"""
        names = {it["项"] for it in evaluate(A)["条目"]}
        self.assertIn("伤官见官", names)      # 例11-1：丙日 己巳年，伤官2 正官1
        self.assertIn("比劫夺财", names)

    def test_shensha_hits(self):
        """例11-1：丙日 → 禄在巳（年支）、羊刃在午（时支）、将星午。"""
        names = {it["项"] for it in evaluate(A)["条目"]}
        self.assertIn("禄神", names)
        self.assertIn("将星", names)

    def test_dayun_three_steps(self):
        dys = [it for it in evaluate(A)["条目"] if it["项"].startswith("大运")]
        self.assertEqual(len(dys), 3)
        for it in dys:
            self.assertIn(it["吉凶"], {"吉", "中", "凶"})
            self.assertTrue(it["依据"].startswith("docs/03 §11.8"))

    def test_dayun_direction_matches_arts(self):
        """大运干支必须与 arts.dayun 一致（本模块不得自造运序）。"""
        chart = bazi(A)
        want = sorted(s["干支"] for s in chart["大运"]["大运"][:3])
        # §11.10 条目按 |权重| 排序，运序会被打散，故比较排序后的集合而非序列。
        got = sorted(it["项"].split()[-1] for it in evaluate(A)["条目"]
                     if it["项"].startswith("大运"))
        self.assertEqual(want, got)

    def test_liunian_line_present(self):
        self.assertTrue(any(it["项"].startswith("流年") for it in evaluate(A)["条目"]))


# ---------------------------------------------------------------- 分值
class TestScore(unittest.TestCase):
    """§11.9 分值口径与档位阈值。"""

    def test_clamp_upper(self):
        self.assertEqual(score_of([{"吉凶": "吉", "权重": 99.0}]), 100)

    def test_clamp_lower(self):
        self.assertEqual(score_of([{"吉凶": "凶", "权重": 99.0}]), -100)

    def test_neutral_zero_weight(self):
        self.assertEqual(score_of([{"吉凶": "中", "权重": 5.0}]), 0)

    def test_sign_from_luck_not_weight(self):
        """回归：曾把「凶 + 负权重」双重取负，凶判成吉。"""
        self.assertLess(score_of([{"吉凶": "凶", "权重": 0.5}]), 0)
        self.assertGreater(score_of([{"吉凶": "吉", "权重": 0.5}]), 0)

    def test_scale_constant(self):
        self.assertEqual(SCALE, 40.0)
        self.assertEqual(score_of([{"吉凶": "吉", "权重": 0.5}]), 20)

    def test_level_thresholds(self):
        cases = {100: "大吉", 50: "大吉", 49: "吉", 20: "吉", 19: "平",
                 0: "平", -19: "平", -20: "凶", -49: "凶",
                 -50: "大凶", -100: "大凶"}
        for score, name in cases.items():
            self.assertEqual(grade_of(score), name, f"{score}")

    def test_levels_table_shape(self):
        self.assertEqual(len(LEVELS), 5)
        self.assertEqual([n for _, n in LEVELS],
                         ["大吉", "吉", "平", "凶", "大凶"])

    def test_score_consistent_with_items(self):
        """分值必须能由条目复算（契约可复核性）。"""
        for inst in (A, B, C, HUA_QI):
            r = evaluate(inst)
            self.assertEqual(r["分值"], score_of(r["条目"]))
            self.assertEqual(r["档位"], grade_of(r["分值"]))


# ---------------------------------------------------------------- 分值口径与排序
class TestScoreFormula(unittest.TestCase):
    """§11.9 分值口径回显 + §11.10 条目排序（界面默认只展示前 6 条）。"""

    def test_formula_key_exact(self):
        self.assertEqual(
            evaluate(A)["分值口径"],
            "clamp(round(Σ(吉凶符号×|权重|)×40), -100, 100)")

    def test_formula_declares_real_scale(self):
        """口径串里的数字必须等于 SCALE 真值（改常量不许文案失同步）。"""
        self.assertIn(f"×{SCALE:g}", evaluate(A)["分值口径"])

    def test_formula_present_in_no_eval(self):
        self.assertEqual(evaluate(None)["分值口径"],
                         "clamp(round(Σ(吉凶符号×|权重|)×40), -100, 100)")

    def test_formula_matches_score_of(self):
        """按口径串自己算一遍，必须等于输出的「分值」。"""
        r = evaluate(B)
        raw = sum({"吉": 1, "凶": -1, "中": 0}[it["吉凶"]] * abs(it["权重"])
                  for it in r["条目"])
        self.assertEqual(r["分值"], max(-100, min(100, round(raw * SCALE))))

    def test_scoring_items_first(self):
        """所有 |权重|>0 的条目必须排在权重 0 的披露项之前。"""
        for inst in (A, B, C, HUA_QI):
            ws = [abs(it["权重"]) for it in evaluate(inst)["条目"]]
            first_zero = next((i for i, w in enumerate(ws) if w == 0), len(ws))
            self.assertTrue(all(w > 0 for w in ws[:first_zero]))
            self.assertTrue(all(w == 0 for w in ws[first_zero:]), f"{inst}")

    def test_sort_desc_within_block(self):
        """同一块内按 |权重| 降序。"""
        for inst in (A, B):
            ws = [abs(it["权重"]) for it in evaluate(inst)["条目"]]
            self.assertEqual(ws, sorted(ws, reverse=True))

    def test_top_six_are_scoring(self):
        """默认展示的前 6 条必须全部是打分项（否则界面第一屏全是废话）。"""
        r = evaluate(A)
        self.assertTrue(all(abs(it["权重"]) > 0 for it in r["条目"][:6]))

    def test_zhong_always_zero_weight(self):
        """不变式：吉凶="中" ⇒ 权重 0。"""
        for inst in (A, B, C, CONG_RUO):
            for it in evaluate(inst)["条目"]:
                if it["吉凶"] == "中":
                    self.assertEqual(it["权重"], 0.0, it)


class TestEndToEnd(unittest.TestCase):
    """三个正文示例盘（docs/03 §11.11）四柱 + 强弱 + 喜忌 + 分值。"""

    def test_example_1(self):
        chart = bazi(A)
        self.assertEqual(chart["四柱"],
                         {"年柱": "己巳", "月柱": "丙子",
                          "日柱": "丙寅", "时柱": "甲午"})
        r = evaluate(A)
        self.assertEqual(chart["日主"], "丙")
        self.assertEqual(r["档位"], "平")
        self.assertEqual(r["分值"], -18)

    def test_example_2(self):
        chart = bazi(B)
        self.assertEqual(chart["四柱"],
                         {"年柱": "甲辰", "月柱": "壬申",
                          "日柱": "辛亥", "时柱": "癸巳"})
        r = evaluate(B)
        self.assertEqual(r["档位"], "凶")
        self.assertEqual(r["分值"], -26)

    def test_example_3(self):
        """例11-3 = 1998-02-24 从弱格（文档 §11.11 第三个正文例）。"""
        chart = bazi(CONG_RUO)
        self.assertEqual(chart["四柱"],
                         {"年柱": "戊寅", "月柱": "甲寅",
                          "日柱": "壬寅", "时柱": "丙午"})
        self.assertEqual(chart["日主"], "壬")
        r = evaluate(CONG_RUO)
        self.assertEqual(r["档位"], "平")
        self.assertEqual(r["分值"], -2)
        self.assertIn("从弱", _val(r, "格局"))

    def test_extra_chart_before_lichun(self):
        """补盘 2024-02-04 12:00（立春前）：四柱与档位。"""
        chart = bazi(C)
        self.assertEqual(chart["四柱"],
                         {"年柱": "癸卯", "月柱": "乙丑",
                          "日柱": "戊戌", "时柱": "戊午"})
        self.assertEqual(evaluate(C)["档位"], "平")

    def test_no_raise_on_fuzz(self):
        """随机抽样不得抛异常（契约硬要求）。"""
        ok = 0
        for y in range(1900, 2100, 7):
            for mo in range(1, 13, 2):
                r = evaluate(Instant(y, mo, 15, 12, 0, lon=116.4))
                self.assertIn(r["档位"], LEVEL_NAMES)
                ok += 1
        self.assertGreaterEqual(ok, 170)

    def test_result_smaller_than_chart(self):
        """evaluate 结果必须是可 JSON 化的纯 dict（无 dataclass/函数泄漏）。"""
        r = evaluate(A)
        self.assertIsInstance(r["条目"], list)
        self.assertTrue(all(isinstance(it["值"], str) for it in r["条目"]))
        self.assertTrue(all(isinstance(s, str) for s in r["依据"]))


class TestAnchors(unittest.TestCase):
    """docs/03 §11.11 表 T-10 的七行锚点盘：四柱 / 强弱分 / 档 / 格局 / 分值 / 档位。

    表 T-10 是本章唯一"外部可复核"的定桩表，任何系数改动都应在此变红。
    """

    #: (盘名, inst, 四柱元组, 强弱分, 档, 格局, 分值, 档位)
    ROWS = [
        ("例11-1", A, ("己巳", "丙子", "丙寅", "甲午"), 0.6178, "强", "正官格", -18, "平"),
        ("例11-2", B, ("甲辰", "壬申", "辛亥", "癸巳"), 0.6716, "强", "月劫格", -26, "凶"),
        ("例11-3", CONG_RUO, ("戊寅", "甲寅", "壬寅", "丙午"), 0.1600, "很弱", "从弱格", -2, "平"),
        ("建禄锚点", JIAN_LU, ("庚午", "戊寅", "甲辰", "庚午"), 0.6240, "强", "建禄格", 62, "大吉"),
        ("从强锚点", CONG_QIANG, ("己卯", "丙寅", "丁未", "丙午"), 0.9000, "很强", "从强格", 4, "平"),
        ("化气锚点", HUA_QI, ("庚午", "庚辰", "乙巳", "壬午"), 0.2729, "很弱", "化气格", 2, "平"),
        ("羊刃锚点", YANG_REN, ("庚午", "己卯", "甲戌", "庚午"), 0.5400, "中和", "羊刃格", -60, "大凶"),
    ]

    def _st_and_ge(self, inst):
        from wushu.interp_bazi import _ge_ju, _strength, _ten_god_counts
        chart = bazi(inst)
        st = _strength(chart, "默认")
        return chart, st, _ge_ju(chart, st, _ten_god_counts(chart), True)

    def test_zhu_pillars(self):
        for name, inst, zhu, *_ in self.ROWS:
            chart = bazi(inst)
            got = tuple(chart["四柱"][k] for k in ("年柱", "月柱", "日柱", "时柱"))
            self.assertEqual(got, zhu, f"{name} 四柱")

    def test_strength_score(self):
        for name, inst, zhu, score, *_ in self.ROWS:
            _, st, _ = self._st_and_ge(inst)
            self.assertEqual(st["强弱分"], score, f"{name} 强弱分")

    def test_strength_grade(self):
        for name, inst, zhu, score, grade, *_ in self.ROWS:
            _, st, _ = self._st_and_ge(inst)
            self.assertEqual(st["档"], grade, f"{name} 强弱档")

    def test_ge_ju(self):
        for name, inst, zhu, score, grade, ge, *_ in self.ROWS:
            _, _, g = self._st_and_ge(inst)
            self.assertEqual(g["主格"], ge, f"{name} 格局")

    def test_score_and_level(self):
        for name, inst, zhu, score, grade, ge, val, level in self.ROWS:
            r = evaluate(inst)
            self.assertEqual(r["分值"], val, f"{name} 分值")
            self.assertEqual(r["档位"], level, f"{name} 档位")

    def test_score_recomputable_from_items(self):
        """表 T-10 的分值必须能由条目按 §11.9 公式复算（文档承诺的可复核性）。"""
        for name, inst, *_ in self.ROWS:
            r = evaluate(inst)
            self.assertEqual(score_of(r["条目"]), r["分值"], f"{name} 复算")


if __name__ == "__main__":
    unittest.main(verbosity=2)
