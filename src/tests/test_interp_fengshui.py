#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星「星组合吉凶评估」单元测试。

对应文档：``docs/09-玄空飞星.md`` **§18 星组合吉凶评估（传统断语）**。
每条断言都可追溯到文档某一节或外部锚点（标注「锚点：」）。

运行：
  * ``cd src && python -m unittest tests.test_interp_fengshui``
  * ``cd src && python -m unittest discover -s tests``
  * 仓库根目录 ``python -m unittest src/tests/test_interp_fengshui.py``（本文件自带 sys.path 引导）
"""

import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.dirname(_HERE)
if _SRC not in sys.path:  # 允许从仓库根目录直接跑单文件
    sys.path.insert(0, _SRC)

from wushu.core import PALACE_GUA, Instant  # noqa: E402
from wushu import interp_fengshui as I  # noqa: E402
from wushu.fengshui import STAR_NAME, STAR_WX, xuankong  # noqa: E402

#: 统一时刻：2026-11-01 17:48（丙午年 戊戌月 己卯日 癸酉时，下元九运）
INST = Instant(2026, 11, 1, 17, 48)

#: 文档 §18.8 实测的六组坐向（运号强制，故 8 运盘不受日期影响）
CASES = (
    (8, "乾", "巽", "大吉", 75),
    (8, "子", "午", "平", -1),
    (8, "丑", "未", "吉", 33),
    (9, "乾", "巽", "吉", 21),
    (7, "午", "子", "平", -15),
    (8, "卯", "酉", "吉", 46),
)


def _eval(yun, shan, xiang, options=None):
    """按运号强制排宅盘再评估。"""
    return I.evaluate(INST, xuankong(INST, shan, xiang, yun=yun), options)


def _items(out):
    return {e["项"]: e for e in out["条目"]}


class TestContract(unittest.TestCase):
    """文档 §18.6：返回契约（键、类型、取值范围、条目结构、依据锚点、免责原文）。"""

    def test_top_level_keys(self):
        out = _eval(8, "乾", "巽")
        for key in ("术", "档位", "分值", "条目", "依据", "口径", "说明"):
            self.assertIn(key, out)
        self.assertEqual(out["术"], "玄空飞星")

    def test_grade_in_enum(self):
        for yun, shan, xiang, _g, _s in CASES:
            self.assertIn(_eval(yun, shan, xiang)["档位"], I.GRADES)

    def test_score_is_int_in_range(self):
        for yun, shan, xiang, _g, _s in CASES:
            s = _eval(yun, shan, xiang)["分值"]
            self.assertIsInstance(s, int)
            self.assertTrue(-100 <= s <= 100, "分值越界：%r" % (s,))

    def test_entries_at_least_four(self):
        # 契约：条目 >= 4 条（无坐向、无参数也必须满足）
        self.assertGreaterEqual(len(_eval(8, "乾", "巽")["条目"]), 4)
        self.assertGreaterEqual(len(I.evaluate(INST)["条目"]), 4)
        self.assertGreaterEqual(len(I.evaluate(None)["条目"]), 4)

    def test_entry_fields(self):
        out = _eval(8, "乾", "巽")
        for e in out["条目"]:
            for key in I.ENTRY_KEYS:
                self.assertIn(key, e)
            self.assertIsInstance(e["权重"], float)
            self.assertIsInstance(e["计入"], bool)

    def test_basis_anchors(self):
        # 锚点：依据里必须是 docs/09 的节号锚点
        for ref in _eval(8, "乾", "巽")["依据"]:
            self.assertTrue(ref.startswith("docs/09 §"), ref)
        joined = " ".join(_eval(8, "乾", "巽")["依据"])
        for sec in ("§18.1", "§18.2", "§18.3", "§18.4", "§18.5", "§18.6"):
            self.assertIn(sec, joined)

    def test_disclaimer_verbatim(self):
        # 契约：免责原文逐字固定
        self.assertEqual(I.DISCLAIMER,
                         "传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。")
        for out in (_eval(8, "乾", "巽"), I.evaluate(INST), I.evaluate(None)):
            self.assertIn(I.DISCLAIMER, out["说明"])

    def test_score_equals_sum_of_counted_weights(self):
        # 文档 §18.6：分值 = clamp(round(Σ 计入条目权重))
        for yun, shan, xiang, _g, _s in CASES:
            out = _eval(yun, shan, xiang)
            total = sum(e["权重"] for e in out["条目"] if e["计入"])
            self.assertEqual(out["分值"], I.clamp(total), out["输入"])

    def test_no_probability_wording(self):
        # 纪律：禁概率、禁必然性推断（免责串本身除外）
        text = repr(_eval(8, "乾", "巽")).replace(I.DISCLAIMER, "")
        for bad in ("概率", "百分之", "一定会", "必定会", "保证"):
            self.assertNotIn(bad, text)


class TestNoShanXiang(unittest.TestCase):
    """文档 §18.6：缺坐向必须「无评估」，且说明原因（不许拿运盘硬编一个）。"""

    def test_missing_xiang_returns_no_eval(self):
        out = I.evaluate(INST, xuankong(INST))  # 只排时间盘，无宅盘
        self.assertEqual(out["档位"], "无评估")
        self.assertEqual(out["分值"], 0)
        self.assertIn("玄空断吉凶需坐向，未提供", out["说明"])

    def test_reason_entry_present(self):
        out = I.evaluate(INST)
        items = _items(out)
        self.assertIn("坐向", items)
        self.assertIn("未提供", items["坐向"]["值"])

    def test_none_inst_none_result(self):
        out = I.evaluate(None)
        self.assertEqual(out["档位"], "无评估")
        self.assertEqual(out["分值"], 0)

    def test_invalid_inst_degrades(self):
        # 契约：绝不抛异常（inst 非法 → 异常兜底成无评估）
        out = I.evaluate("不是 Instant")
        self.assertEqual(out["档位"], "无评估")

    def test_empty_result_mapping(self):
        for bad in ({}, {"宅盘": {}}, {"宅盘": None}):
            self.assertEqual(I.evaluate(INST, bad)["档位"], "无评估")


class TestStarTemper(unittest.TestCase):
    """文档 §18.1：九星性情表（9 行，名/五行与排盘模块一致，权重符号与属性一致）。"""

    def test_nine_rows(self):
        self.assertEqual(sorted(I.STAR_TEMPER), list(range(1, 10)))

    def test_fields(self):
        for star, row in I.STAR_TEMPER.items():
            for key in ("名", "别名", "五行", "色", "象", "属性", "权重",
                        "宜", "忌", "自评档", "确定度", "备注"):
                self.assertIn(key, row, "%d 缺 %s" % (star, key))

    def test_names_and_wuxing_match_fengshui(self):
        # 锚点：与 fengshui.STAR_NAME / STAR_WX 一致（同一套九星）
        for star, row in I.STAR_TEMPER.items():
            self.assertEqual(row["名"], STAR_NAME[star])
            self.assertEqual(row["五行"], STAR_WX[star])

    def test_weight_sign_matches_attribute(self):
        for star, row in I.STAR_TEMPER.items():
            if row["属性"] == "吉":
                self.assertGreater(row["权重"], 0, star)
            else:
                self.assertLess(row["权重"], 0, star)
        self.assertEqual(I.STAR_TEMPER[5]["属性"], "大凶")

    def test_star_temper_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            I.star_temper(0)
        with self.assertRaises(ValueError):
            I.star_temper(10)


class TestDualTable(unittest.TestCase):
    """文档 §18.2：双星组合表（≥20 组）+ 五行生克兜底。"""

    def test_at_least_twenty_rows(self):
        self.assertGreaterEqual(len(I.DUAL_TABLE), 20)

    def test_every_row_looked_up(self):
        for row in I.DUAL_TABLE:
            hit = I.DUAL_LOOKUP[(row["a"], row["b"])]
            self.assertIs(hit, row)
            self.assertIn(row["档"], I.GRADES)
            self.assertTrue(row["确定度"] in ("确证", "⚠️待核实"), row["名目"])

    def test_symmetry(self):
        # 对称项：(a,b) 与 (b,a) 同一条
        for row in I.DUAL_TABLE:
            if row.get("对称", True) and row["a"] != row["b"]:
                self.assertEqual(I.dual_grade(row["a"], row["b"])["名目"],
                                 I.dual_grade(row["b"], row["a"])["名目"])

    def test_known_combinations(self):
        # 锚点：通达名目 —— 二五病符 / 六八富贵 / 一四文昌 / 三七劫盗 / 九七回禄 / 六七交剑
        self.assertEqual(I.dual_grade(2, 5)["档"], "大凶")
        self.assertEqual(I.dual_grade(5, 2)["档"], "大凶")
        self.assertEqual(I.dual_grade(6, 8)["档"], "大吉")
        self.assertEqual(I.dual_grade(1, 4)["档"], "吉")
        self.assertEqual(I.dual_grade(3, 7)["档"], "凶")
        self.assertEqual(I.dual_grade(7, 9)["档"], "凶")
        self.assertEqual(I.dual_grade(6, 7)["档"], "凶")
        self.assertEqual(I.dual_grade(6, 8)["权重"], 30)
        self.assertEqual(I.dual_grade(2, 5)["权重"], -30)

    def test_twenty_groups_recomputable(self):
        # 「双星 20 组可复算」：逐条比对表内权重
        for row in I.DUAL_TABLE[:20]:
            got = I.dual_grade(row["a"], row["b"])
            self.assertEqual(got["档"], row["档"], row["名目"])
            self.assertEqual(got["权重"], row["权重"], row["名目"])
            self.assertEqual(got["来源"], "双星表")

    def test_fallback_used_for_unlisted(self):
        for pair in ((2, 4), (1, 7), (2, 8)):
            self.assertNotIn(pair, I.DUAL_LOOKUP)
            self.assertEqual(I.dual_grade(*pair)["来源"], "五行兜底")
            self.assertEqual(I.dual_grade(*pair)["确定度"], "⚠️待核实")

    def test_fallback_wuxing_scores(self):
        # 兜底：相生 +8 / 比和 0 / 相克 -10
        self.assertEqual(I.wx_relation(1, 7)[1], 8)      # 金生水
        self.assertEqual(I.wx_relation(2, 8)[1], 0)      # 土土比和
        self.assertEqual(I.wx_relation(2, 4)[1], -10)    # 木克土
        self.assertEqual(I.wx_relation(4, 2)[0], "相克")
        self.assertEqual(I.dual_grade(1, 7)["权重"], 8)
        self.assertEqual(I.dual_grade(2, 8)["权重"], 0)
        self.assertEqual(I.dual_grade(2, 4)["权重"], -10)

    def test_fallback_grade_mapping(self):
        self.assertEqual(I.dual_grade(1, 7)["档"], "吉")
        self.assertEqual(I.dual_grade(2, 8)["档"], "平")
        self.assertEqual(I.dual_grade(2, 4)["档"], "平")


class TestWuhuang(unittest.TestCase):
    """文档 §18.3：五黄到宫（位置类型分级）与年月日时叠加（权重单调）。"""

    def test_role_classification(self):
        self.assertEqual(I.wuhuang_role(6, 6, 4), "坐山宫")
        self.assertEqual(I.wuhuang_role(4, 6, 4), "向首宫")
        self.assertEqual(I.wuhuang_role(5, 6, 4), "中宫")
        self.assertEqual(I.wuhuang_role(1, 6, 4), "其他宫")

    def test_base_values(self):
        self.assertEqual(I.wuhuang_base("坐山宫"), -20)
        self.assertEqual(I.wuhuang_base("向首宫"), -20)
        self.assertEqual(I.wuhuang_base("中宫"), -12)
        self.assertEqual(I.wuhuang_base("其他宫"), -4)
        self.assertEqual(I.wuhuang_base("未知"), -4)

    def test_layer_penalty_is_monotone(self):
        # 「五黄叠加权重单调」：层数越多越负，且严格
        vals = [I.wuhuang_layer_penalty(n) for n in range(0, 6)]
        self.assertEqual(vals, [0, -6, -12, -18, -24, -30])
        for a, b in zip(vals, vals[1:]):
            self.assertLess(b, a)
        self.assertEqual(I.wuhuang_layer_penalty(-1), 0)

    def test_three_pans_take_heaviest(self):
        # 八运丑山未向：运盘/山盘五黄皆落坤宫（向首宫）→ 取 -20
        out = _eval(8, "丑", "未")
        e = _items(out)["五黄到宫（运/山/向三盘取最重）"]
        self.assertEqual(e["权重"], -20)
        self.assertEqual(e["吉凶"], "大凶")
        self.assertIn("运盘", e["取重"])
        self.assertIn("山盘", e["取重"])

    def test_more_layers_lower_score(self):
        # 叠加层数增加 → 总分严格下降（子山午向：年落向宫、月/日/时落山宫）
        full = _eval(8, "子", "午", {"年月日时": "全用"})
        part = _eval(8, "子", "午", {"年月日时": "仅年月"})
        self.assertEqual(_items(full)["五黄叠加（年月日时四盘）"]["层数"], 4)
        self.assertEqual(_items(part)["五黄叠加（年月日时四盘）"]["层数"], 2)
        self.assertLess(full["分值"], part["分值"])

    def test_shuangwu_entry_absent(self):
        # 山向皆五黄同宫极少见；表中给出 -10 的规则，此处验证「无」时不减分
        e = _items(_eval(8, "乾", "巽"))["双五（山向皆五黄同宫）"]
        self.assertEqual(e["权重"], 0)


class TestLayersAndOptions(unittest.TestCase):
    """文档 §18.4 / §18.6：四盘叠加权重、开关回显。"""

    def test_layer_weight_order(self):
        w = I.LAYER_WEIGHTS
        self.assertEqual(sorted(w), sorted(["运", "年", "月", "日", "时"]))
        self.assertGreater(w["运"], w["年"])
        self.assertGreater(w["年"], w["月"])
        self.assertGreater(w["月"], w["日"])
        self.assertGreater(w["日"], w["时"])

    def test_years_months_mode(self):
        full = _eval(8, "乾", "巽", {"年月日时": "全用"})
        lean = _eval(8, "乾", "巽", {"年月日时": "仅年月"})
        n_full = len([e for e in full["条目"] if e["项"].startswith("时间层·")])
        n_lean = len([e for e in lean["条目"] if e["项"].startswith("时间层·")])
        self.assertEqual(n_full, 4)
        self.assertEqual(n_lean, 2)
        self.assertEqual(lean["口径"]["年月日时"], "仅年月")

    def test_option_echo(self):
        out = _eval(8, "乾", "巽", {"五黄寄宫": "坤2", "下卦": "替卦", "年月日时": "仅年月"})
        self.assertEqual(out["口径"]["五黄寄宫"], "坤2")
        self.assertEqual(out["口径"]["下卦"], "替卦")
        self.assertEqual(out["口径"]["年月日时"], "仅年月")

    def test_defaults_echoed(self):
        out = _eval(8, "乾", "巽")
        for key, val in I.OPTION_DEFAULTS.items():
            self.assertEqual(out["口径"][key], val)

    def test_illegal_option_falls_back(self):
        out = _eval(8, "乾", "巽", {"五黄寄宫": "中5", "下卦": "兼向", "年月日时": "全"})
        self.assertEqual(out["口径"]["五黄寄宫"], I.OPTION_DEFAULTS["五黄寄宫"])
        self.assertEqual(out["口径"]["下卦"], I.OPTION_DEFAULTS["下卦"])
        self.assertEqual(out["口径"]["年月日时"], I.OPTION_DEFAULTS["年月日时"])
        self.assertTrue(any("非法" in s for s in out["口径"]["开关提示"]))

    def test_unknown_option_reported(self):
        out = _eval(8, "乾", "巽", {"峦头": "不论"})
        self.assertTrue(any("未识别" in s for s in out["口径"]["开关提示"]))

    def test_jigong_switch_does_not_change_result(self):
        # 锚点：坤2 / 艮8 两元龙山的阴阳恒等 → 寄生宫只影响名义，不影响盘面
        a = _eval(8, "丑", "未", {"五黄寄宫": "坤2"})
        b = _eval(8, "丑", "未", {"五黄寄宫": "艮8"})
        self.assertEqual(a["分值"], b["分值"])

    def test_tigua_switch_changes_pan(self):
        # 乾山兼向 → 替卦取六白入中（下卦取运星九紫），两者盘面不同
        xiagua = I.evaluate(INST, None, {"坐山": "乾", "向首": "巽", "运": 8, "下卦": "下卦"})
        tigua = I.evaluate(INST, None, {"坐山": "乾", "向首": "巽", "运": 8, "下卦": "替卦"})
        self.assertNotEqual(xiagua["输入"]["山星入中"], tigua["输入"]["山星入中"])

    def test_only_inst_needs_options_for_house(self):
        # 同时给 inst 与 options 里的坐山 → 内部排盘，可有档位
        out = I.evaluate(INST, None, {"坐山": "乾", "向首": "巽", "运": 8})
        self.assertEqual(out["档位"], "大吉")
        self.assertEqual(out["分值"], 75)
        self.assertEqual(out["口径"]["排盘来源"], "内部调用 fengshui.xuankong")


class TestGradeAndClamp(unittest.TestCase):
    """文档 §18.6：阈值与 clamp。"""

    def test_grade_thresholds(self):
        table = ((50, "大吉"), (49, "吉"), (20, "吉"), (19, "平"),
                 (-19, "平"), (-20, "凶"), (-49, "凶"), (-50, "大凶"))
        for score, grade in table:
            self.assertEqual(I.grade_of(score), grade, score)

    def test_grade_extremes(self):
        self.assertEqual(I.grade_of(999), "大吉")
        self.assertEqual(I.grade_of(-999), "大凶")

    def test_clamp(self):
        self.assertEqual(I.clamp(300), 100)
        self.assertEqual(I.clamp(-300), -100)
        self.assertEqual(I.clamp(12.4), 12)
        self.assertEqual(I.clamp(12.6), 13)
        self.assertEqual(I.clamp("不是数"), 0)


class TestSanbanLianzhuLingzheng(unittest.TestCase):
    """文档 §18.5：三般卦 / 父母三般卦 / 连珠 / 零正。"""

    def test_sanban_gong_groups(self):
        self.assertEqual([I.sanban_gong(s) for s in (1, 4, 7)], [0, 0, 0])
        self.assertEqual([I.sanban_gong(s) for s in (2, 5, 8)], [1, 1, 1])
        self.assertEqual([I.sanban_gong(s) for s in (3, 6, 9)], [2, 2, 2])

    def test_sanban_true_case(self):
        # 八运丑山未向：运星 8、山星 2、向星 5 同属 258
        sb = I.sanban(8, 2, 5)
        self.assertTrue(sb["成立"])
        self.assertEqual(sb["组"], "258")

    def test_sanban_false_case(self):
        self.assertFalse(I.sanban(9, 1, 8)["成立"])
        self.assertIsNone(I.sanban(9, 1, 8)["组"])

    def test_fumu_sanban_true_case(self):
        # 八运盘：坐山宫(艮8)运星 2、中宫 8、向首宫(坤2)运星 5 → 258
        pan = xuankong(INST, "丑", "未", yun=8)["宅盘"]["运盘"]
        ok = I.fumu_sanban(8, 8, 2, pan)
        self.assertTrue(ok["成立"])
        self.assertEqual(ok["组"], "258")

    def test_lianzhu_three_in_row(self):
        self.assertTrue(I._three_in_row((3, 4, 5)))
        self.assertTrue(I._three_in_row((8, 9, 1)))   # 模 9 回绕
        self.assertFalse(I._three_in_row((1, 5, 9)))
        self.assertTrue(I._three_in_row((1, 1, 2)) is False)

    def test_lianzhu_gong_on_real_pan(self):
        zp = xuankong(INST, "乾", "巽", yun=8)["宅盘"]
        lz = I.lianzhu_gong(zp["运盘"], zp["山盘"], zp["向盘"])
        self.assertIsInstance(lz, list)
        self.assertTrue(all(1 <= p <= 9 for p in lz))

    def test_lingzheng_anchors(self):
        # 锚点：正神 = 当运星本位宫，零神 = 对宫 → 八运正神艮8 / 零神坤2；九运离9 / 坎1
        for yun, zg, lg in ((8, 8, 2), (9, 9, 1), (1, 1, 9), (5, 5, 5)):
            lz = I.lingzheng(yun)
            self.assertEqual(lz["正神宫"], zg, yun)
            self.assertEqual(lz["零神宫"], lg, yun)
        self.assertEqual(I.lingzheng(8)["正神卦"], PALACE_GUA[8])


class TestRealCases(unittest.TestCase):
    """文档 §18.8：六组坐向实测（档位与分值逐一对拍）。"""

    def test_six_cases(self):
        for yun, shan, xiang, grade, score in CASES:
            out = _eval(yun, shan, xiang)
            self.assertEqual(out["档位"], grade, "%d运%s山%s向" % (yun, shan, xiang))
            self.assertEqual(out["分值"], score, "%d运%s山%s向" % (yun, shan, xiang))

    def test_case1_dual_stars(self):
        # 八运乾山巽向：坐山宫 乾6 山星8 向星6 → 六八为足（大吉，+30）
        e = _items(_eval(8, "乾", "巽"))["双星组合（坐山宫）"]
        self.assertEqual((e["宫"], e["山星"], e["向星"]), (6, 8, 6))
        self.assertEqual(e["名目"], "六八为足（富贵）")
        self.assertEqual(e["权重"], 30)

    def test_case2_dual_stars(self):
        # 八运子山午向：坐山宫 坎1 山星9 向星7 → 九七合辙（回禄，凶）
        e = _items(_eval(8, "子", "午"))["双星组合（坐山宫）"]
        self.assertEqual((e["宫"], e["山星"], e["向星"]), (1, 9, 7))
        self.assertEqual(e["吉凶"], "凶")
        self.assertEqual(e["权重"], -22)

    def test_case3_dual_stars(self):
        # 八运丑山未向：向首宫 坤2 山星5 向星8 → 五八（五黄在场，平）
        e = _items(_eval(8, "丑", "未"))["双星组合（向首宫）"]
        self.assertEqual((e["宫"], e["山星"], e["向星"]), (2, 5, 8))
        self.assertEqual(e["权重"], -4.8)

    def test_double_wang_structure(self):
        # 八运乾山巽向：山星与向星皆为八白到山到向 → 双旺结构成立
        items = _items(_eval(8, "乾", "巽"))
        self.assertTrue(items["当运星到山"]["成立"])
        self.assertTrue(items["当运星到向"]["成立"])
        self.assertTrue(items["双旺结构（到山又到向）"]["成立"])

    def test_time_layer_present(self):
        out = _eval(8, "乾", "巽")
        self.assertEqual(sorted(out["时间层"]), sorted(["合计", "年", "月", "日", "时", "档位"]))
        self.assertEqual(out["时间层"]["年"]["入中"], 1)
        self.assertEqual(out["时间层"]["档位"], I.grade_of(out["时间层"]["合计"]))

    def test_input_block(self):
        out = _eval(8, "丑", "未")
        self.assertEqual(out["输入"]["坐山"], "丑")
        self.assertEqual(out["输入"]["向首"], "未")
        self.assertEqual(out["输入"]["坐山宫"], 8)
        self.assertEqual(out["输入"]["向首宫"], 2)
        self.assertEqual(out["输入"]["运"], 8)


class TestRobustness(unittest.TestCase):
    """契约：绝不抛异常；畸形输入降级为「无评估」。"""

    def test_garbage_result(self):
        for bad in ({"宅盘": {"结构": None}}, {"宅盘": {"结构": {}, "运盘": {}}},
                    {"宅盘": {"结构": {"坐山宫": "x", "向首宫": 2}}}, [1, 2, 3], 42):
            out = I.evaluate(INST, bad)
            self.assertEqual(out["档位"], "无评估")
            self.assertIsInstance(out["条目"], list)
            self.assertGreaterEqual(len(out["条目"]), 4)

    def test_garbage_options(self):
        for bad in ("全用", 42, [1, 2], {"五黄寄宫": None}):
            out = _eval(8, "乾", "巽", bad)
            self.assertIn("档位", out)
            self.assertIn(out["口径"]["五黄寄宫"], ("坤2", "艮8"))

    def test_partial_time_layer_result(self):
        # 时间飞星缺项也不许崩
        out = I.evaluate(INST, {"时间飞星": {"年": {"入中": 3, "五黄宫": 7}}})
        self.assertEqual(out["档位"], "无评估")


if __name__ == "__main__":
    unittest.main(verbosity=2)
