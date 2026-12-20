# -*- coding: utf-8 -*-
"""``wushu.interp_taiyi``（太乙吉凶评估层）的单元测试。

运行方式（任选其一）::

    cd src && python -m unittest tests.test_interp_taiyi -v
    python -m unittest src/tests/test_interp_taiyi.py -v
    cd src && python -m unittest discover -s tests

每条断言都能追溯到 ``docs/08-太乙神数.md §9`` 的某一小节，或《武備志》卷169
「太乙廟算」的原文演算。五组「锚点案例」即 ``verify/check_taiyi.py`` 里的

    例1 隆慶庚午岁计   taiyi(Instant(1570, 6, 1), epoch_year=10155487)
    例2 隆慶辛未岁计   taiyi(Instant(1571, 6, 1), epoch_year=10155488)
    例3 庚午十一月十六丁丑时计
                      taiyi(Instant(1570, 11, 16, 1, 0), scope="hour", hour_ji=194)
    例4 景祐元年甲戌   taiyi(Instant(1034, 6, 1))
    例5 弘治十七年甲子 taiyi(Instant(1504, 6, 1))

本模块只做「结构 → 传统档位」的翻译，不含任何概率、事件或必然性判断。
"""

import os
import sys
import unittest

# 允许从仓库根直接 python -m unittest src/tests/test_interp_taiyi.py
_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.dirname(_HERE)
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from wushu.core import Instant                      # noqa: E402
from wushu.taiyi import taiyi                       # noqa: E402
from wushu.interp_taiyi import (                    # noqa: E402
    DISCLAIMER,
    GATE_JX,
    LEVELS,
    THRESHOLDS,
    WEIGHTS,
    _clamp,
    evaluate,
    level_of,
)

#: 五组锚点案例：(名, Instant, taiyi 关键字参数, 期望档位, 期望分值)
CASES = [
    ("例1 隆慶庚午岁计", Instant(1570, 6, 1), dict(epoch_year=10155487), "吉", 23),
    ("例2 隆慶辛未岁计", Instant(1571, 6, 1), dict(epoch_year=10155488), "吉", 21),
    ("例3 庚午十一月十六丁丑时计", Instant(1570, 11, 16, 1, 0),
     dict(scope="hour", hour_ji=194), "无评估", 0),
    ("例4 景祐元年甲戌", Instant(1034, 6, 1), {}, "大凶", -55),
    ("例5 弘治十七年甲子", Instant(1504, 6, 1), {}, "平", -9),
]

#: 输出里不允许出现的事件/概率/必然性词（§9.1 纪律）
FORBIDDEN = [
    "必然", "一定", "概率", "必定", "必胜", "必败",
    "战争", "兵戈", "旱涝", "水旱", "瘟疫", "灾祸",
    "寿命", "疾病", "投资", "婚配", "升迁", "诉讼",
]


def _board(inst, kw):
    return taiyi(inst, **kw)


class Test评估契约(unittest.TestCase):
    """docs/08 §9.1：返回结构与免责声明。"""

    def setUp(self):
        self.inst = Instant(1570, 6, 1)
        self.res = _board(self.inst, dict(epoch_year=10155487))
        self.ev = evaluate(self.inst, self.res)

    def test_顶层七键齐备(self):
        self.assertEqual(
            sorted(self.ev.keys()),
            ["依据", "分值", "口径", "术", "条目", "档位", "说明"],
            msg="返回键必须是契约指定的七项：%s" % sorted(self.ev.keys()))

    def test_术名为太乙(self):
        self.assertEqual(self.ev["术"], "太乙")

    def test_档位在枚举内(self):
        self.assertIn(self.ev["档位"], LEVELS,
                      msg="档位 %r 不在 %s 内" % (self.ev["档位"], LEVELS))

    def test_分值在闭区间(self):
        v = self.ev["分值"]
        self.assertIsInstance(v, int, msg="分值应为 int，实为 %r" % type(v))
        self.assertTrue(-100 <= v <= 100, msg="分值 %d 越界" % v)

    def test_条目不少于四条(self):
        self.assertGreaterEqual(len(self.ev["条目"]), 4,
                                msg="条目仅 %d 条" % len(self.ev["条目"]))

    def test_每条条目五要素齐备(self):
        need = {"项", "值", "吉凶", "权重", "依据"}
        for it in self.ev["条目"]:
            self.assertTrue(need <= set(it), msg="条目缺键：%r" % it)
            self.assertIsInstance(it["权重"], int, msg="权重非整数：%r" % it)

    def test_依据带文档锚点(self):
        self.assertTrue(self.ev["依据"], msg="依据为空")
        self.assertTrue(all(str(a).startswith("docs/08") for a in self.ev["依据"]),
                        msg="依据未全部指向 docs/08：%s" % self.ev["依据"])
        self.assertTrue(any("§9" in str(a) for a in self.ev["依据"]),
                        msg="依据未含本章 §9 锚点")

    def test_口径回显四开关(self):
        self.assertEqual(set(self.ev["口径"].keys()),
                         {"积年", "算奇偶", "位置关系", "立场"})

    def test_说明含免责原文(self):
        self.assertIn(DISCLAIMER, self.ev["说明"],
                      msg="说明缺少免责原文")
        self.assertIn("个人使用属比附", self.ev["说明"],
                      msg="说明未写明个人使用属比附")

    def test_可json序列化(self):
        import json
        s = json.dumps(self.ev, ensure_ascii=False)
        self.assertGreater(len(s), 500, msg="序列化结果过短：%d" % len(s))


class Test档位阈值(unittest.TestCase):
    """docs/08 §9.1：≥50 大吉 / 20~49 吉 / -19~19 平 / -49~-20 凶 / ≤-50 大凶。"""

    def test_阈值表(self):
        for lower, name in THRESHOLDS:
            self.assertIsInstance(lower, int, msg="阈值下界应为 int")
            self.assertIn(name, LEVELS, msg="档位名不在枚举内：%r" % name)

    def test_上界边界(self):
        for score, want in ((100, "大吉"), (50, "大吉"), (49, "吉"),
                            (20, "吉"), (19, "平")):
            self.assertEqual(level_of(score), want,
                             msg="level_of(%d) 应为 %s，实为 %s"
                                 % (score, want, level_of(score)))

    def test_下界边界(self):
        for score, want in ((-19, "平"), (-20, "凶"), (-49, "凶"),
                            (-50, "大凶"), (-100, "大凶")):
            self.assertEqual(level_of(score), want,
                             msg="level_of(%d) 应为 %s，实为 %s"
                                 % (score, want, level_of(score)))

    def test_分值clamp(self):
        self.assertEqual(_clamp(9999), 100)
        self.assertEqual(_clamp(-9999), -100)
        self.assertEqual(_clamp(37), 37)


class Test五组锚点案例(unittest.TestCase):
    """五组案例即《武備志》卷169 与《景祐太乙福應經》明载的年份，档位须可复现。"""

    def test_五组档位与分值(self):
        for name, inst, kw, want_lv, want_score in CASES:
            ev = evaluate(inst, _board(inst, kw))
            self.assertEqual(ev["档位"], want_lv,
                             msg="%s 档位应为 %s，实为 %s（分值 %d）"
                                 % (name, want_lv, ev["档位"], ev["分值"]))
            self.assertEqual(ev["分值"], want_score,
                             msg="%s 分值应为 %d，实为 %d"
                                 % (name, want_score, ev["分值"]))

    def test_五组分值均不越界(self):
        for name, inst, kw, _, _ in CASES:
            ev = evaluate(inst, _board(inst, kw))
            self.assertTrue(-100 <= ev["分值"] <= 100,
                            msg="%s 分值 %d 越界" % (name, ev["分值"]))

    def test_时计明确返回无评估(self):
        name, inst, kw, _, _ = CASES[2]
        ev = evaluate(inst, _board(inst, kw))
        self.assertEqual(ev["档位"], "无评估")
        self.assertEqual(ev["分值"], 0, msg="无评估时分值必须归零")
        joined = " ".join(str(i["值"]) for i in ev["条目"])
        self.assertIn("只评岁计", joined,
                      msg="无评估理由未写明只评岁计：%s" % joined)
        self.assertIn("岁计", ev["说明"], msg="说明未交代只评岁计")

    def test_岁计案例条目多于无评估案例(self):
        ev_year = evaluate(CASES[0][1], _board(CASES[0][1], CASES[0][2]))
        ev_hour = evaluate(CASES[2][1], _board(CASES[2][1], CASES[2][2]))
        self.assertGreater(len(ev_year["条目"]), len(ev_hour["条目"]),
                           msg="岁计条目应多于无评估条目")


class Test绝不抛异常(unittest.TestCase):
    """模块红线：任何输入都不得外抛。"""

    def test_空调用(self):
        ev = evaluate(None)
        self.assertEqual(ev["档位"], "无评估")
        self.assertEqual(sorted(ev.keys()),
                         ["依据", "分值", "口径", "术", "条目", "档位", "说明"])

    def test_缺盘面且缺时刻(self):
        self.assertEqual(evaluate(None, None)["档位"], "无评估")

    def test_垃圾options(self):
        ev = evaluate(None, None, {"积年": "乱写", "算奇偶": 123,
                                   "位置关系": object(), "立场": None})
        self.assertEqual(ev["口径"]["积年"], "算外", msg="非法积年应退回默认")
        self.assertEqual(ev["口径"]["算奇偶"], "奇吉", msg="非法算奇偶应退回默认")
        self.assertEqual(ev["口径"]["位置关系"], "strict", msg="非法位置关系应退回默认")
        self.assertEqual(ev["口径"]["立场"], "主", msg="非法立场应退回默认")

    def test_options非dict(self):
        for bad in ("算外", 3, [1, 2], object()):
            ev = evaluate(None, None, bad)
            self.assertEqual(ev["档位"], "无评估",
                             msg="options=%r 时不应抛异常" % (bad,))

    def test_result非dict(self):
        for bad in ("盘面", 42, [1], object()):
            ev = evaluate(Instant(1570, 6, 1), bad)
            self.assertEqual(ev["档位"], "无评估",
                             msg="result=%r 时不应抛异常" % (bad,))

    def test_result缺关键键(self):
        for bad in ({}, {"主算": {}}, {"太乙": 1}, {"主算": None, "客算": None}):
            ev = evaluate(Instant(1570, 6, 1), bad)
            self.assertEqual(ev["档位"], "无评估",
                             msg="result=%r 时不应抛异常" % (bad,))

    def test_inst是垃圾对象(self):
        for bad in (object(), 0, "2024-06-01", [2024, 6, 1]):
            ev = evaluate(bad)
            self.assertEqual(ev["档位"], "无评估",
                             msg="inst=%r 时不应抛异常" % (bad,))


class Test口径开关(unittest.TestCase):
    """docs/08 §9.7：四个开关与回显。"""

    def setUp(self):
        self.inst = Instant(1570, 6, 1)
        self.res = _board(self.inst, dict(epoch_year=10155487))

    def test_默认口径(self):
        ev = evaluate(self.inst, self.res)
        self.assertEqual(ev["口径"],
                         {"积年": "算外", "算奇偶": "奇吉",
                          "位置关系": "strict", "立场": "主"})

    def test_算奇偶回显并改变分值(self):
        a = evaluate(self.inst, self.res, {"算奇偶": "奇吉"})
        b = evaluate(self.inst, self.res, {"算奇偶": "奇凶"})
        self.assertEqual(b["口径"]["算奇偶"], "奇凶", msg="口径未回显")
        self.assertNotEqual(a["分值"], b["分值"],
                            msg="换「算奇凶」后分值应变化，实为 %d==%d"
                                % (a["分值"], b["分值"]))

    def test_算奇偶条目注明两说并存(self):
        b = evaluate(self.inst, self.res, {"算奇偶": "奇凶"})
        item = next(i for i in b["条目"] if i["项"] == "主算奇偶")
        self.assertIn("待核实", item, msg="奇凶一派应标 ⚠️待核实：%r" % item)
        self.assertIn("待核实", item["待核实"])

    def test_位置关系loose不高于strict(self):
        """loose 只会追加「相近」判据，故分值不得高于 strict。"""
        for name, inst, kw, _, _ in CASES:
            res = _board(inst, kw)
            s = evaluate(inst, res, {"位置关系": "strict"})["分值"]
            l = evaluate(inst, res, {"位置关系": "loose"})["分值"]
            self.assertLessEqual(l, s,
                                 msg="%s：loose 分值 %d 高于 strict %d"
                                     % (name, l, s))

    def test_位置关系loose确实加码(self):
        name, inst, kw, _, _ = CASES[3]      # 例4：始击距太乙一位
        res = _board(inst, kw)
        s = evaluate(inst, res, {"位置关系": "strict"})["分值"]
        l = evaluate(inst, res, {"位置关系": "loose"})["分值"]
        self.assertLess(l, s,
                        msg="%s：loose 应比 strict 更低，实为 %d vs %d"
                            % (name, l, s))
        self.assertTrue(-100 <= l <= 100, msg="loose 分值越界：%d" % l)

    def test_立场客取反(self):
        z = evaluate(self.inst, self.res, {"立场": "主"})
        k = evaluate(self.inst, self.res, {"立场": "客"})
        self.assertEqual(k["分值"], -z["分值"],
                         msg="客立场应取反：%d vs %d" % (k["分值"], z["分值"]))
        self.assertEqual(k["档位"], level_of(-z["分值"]),
                         msg="客立场档位应按取反后分值")
        self.assertEqual(k["口径"]["立场"], "客")

    def test_积年算内算外回显(self):
        a = evaluate(self.inst, None, {"积年": "算外"})
        b = evaluate(self.inst, None, {"积年": "算内"})
        self.assertEqual(a["口径"]["积年"], "算外")
        self.assertEqual(b["口径"]["积年"], "算内")
        self.assertTrue(-100 <= b["分值"] <= 100, msg="算内分值越界")


class Test条目内容(unittest.TestCase):
    """docs/08 §9.2–§9.6：六项必实现内容的条目形态。"""

    def setUp(self):
        self.inst = Instant(1570, 6, 1)
        self.res = _board(self.inst, dict(epoch_year=10155487))
        self.ev = evaluate(self.inst, self.res)
        self.items = {i["项"]: i for i in self.ev["条目"]}

    def test_主客算胜负条目为最高权重(self):
        it = self.items.get("主客算胜负（算多寡）")
        self.assertIsNotNone(it, msg="缺少主客算胜负条目")
        self.assertEqual(it["权重"], WEIGHTS["主胜"],
                         msg="例1 主胜，权重应为 %d" % WEIGHTS["主胜"])
        self.assertEqual(it["吉凶"], "吉")
        self.assertIn("33", it["值"], msg="值未写明主算：%s" % it["值"])
        self.assertIn("10", it["值"], msg="值未写明客算：%s" % it["值"])

    def test_和数条目(self):
        主 = self.items.get("主数是否「和」")
        self.assertIsNotNone(主, msg="缺少主数和数条目")
        self.assertEqual(主["权重"], WEIGHTS["主数和"], msg="主算 33≥16 应为和数")
        self.assertIn("16", 主["值"])

    def test_数不和两套口径并列(self):
        a = self.items.get("数不和 · 太乙宫阴阳 × 算奇偶")
        b = self.items.get("数不和 · 二目位阴阳 × 算奇偶")
        self.assertIsNotNone(a, msg="缺少口径A条目")
        self.assertIsNotNone(b, msg="缺少口径B条目")
        self.assertEqual(a["权重"], WEIGHTS["口径A_不和"], msg="口径A 应判不和")
        self.assertIn("待核实", b, msg="口径B 必须标 ⚠️待核实（张良说漏巽）")

    def test_位置关系条目与合计(self):
        hits = [k for k in self.items if k.startswith("位置关系 · ")]
        self.assertTrue(hits, msg="例1 命中囚/关，应有位置关系条目")
        self.assertIn("位置关系合计（下限补正）", self.items,
                      msg="缺少位置关系合计条目")
        total = sum(i["权重"] for i in self.ev["条目"])
        self.assertEqual(total, self.ev["分值"],
                         msg="条目权重之和 %d 应等于分值 %d"
                             % (total, self.ev["分值"]))

    def test_二目关系条目(self):
        self.assertIn("二目分离", self.items, msg="例1 二目异位，应有二目分离条目")
        self.assertEqual(self.items["二目分离"]["权重"], WEIGHTS["二目异位"])

    def test_八门条目(self):
        zhi = self.items.get("直使门（值事门）")
        self.assertIsNotNone(zhi, msg="缺少直使门条目")
        self.assertIn("杜门", zhi["值"], msg="例1 直使应为杜门：%s" % zhi["值"])
        self.assertEqual(zhi["吉凶"], GATE_JX["杜门"],
                         msg="杜门应为中门，实为 %s" % zhi["吉凶"])
        self.assertIn("太乙所临宫之门", self.items, msg="缺少太乙临宫门条目")

    def test_理数条目必标待核实(self):
        it = self.items.get("行宫理数 × 阴阳遁")
        self.assertIsNotNone(it, msg="缺少行宫理数条目")
        self.assertIn("待核实", it, msg="理×遁匹配无原文依据，必须标 ⚠️待核实")
        self.assertIn("自设判据", it["依据"],
                      msg="理×遁判据须声明为本库自设：%s" % it["依据"])

    def test_八门吉凶表(self):
        self.assertEqual(GATE_JX["开门"], "吉")
        self.assertEqual(GATE_JX["休门"], "吉")
        self.assertEqual(GATE_JX["生门"], "吉")
        self.assertEqual(GATE_JX["死门"], "凶")
        self.assertEqual(GATE_JX["伤门"], "凶")
        self.assertEqual(GATE_JX["惊门"], "凶")
        self.assertEqual(GATE_JX["杜门"], "中")
        self.assertEqual(GATE_JX["景门"], "中")
        self.assertEqual(len(GATE_JX), 8, msg="八门应恰为 8 个")


class Test纪律扫描(unittest.TestCase):
    """§9.1 纪律：不写概率、具体事件、必然性断语。"""

    def setUp(self):
        self.evs = [evaluate(inst, _board(inst, kw)) for _, inst, kw, _, _ in CASES]

    def test_值中无事件与必然性词(self):
        for ev in self.evs:
            for it in ev["条目"]:
                text = str(it["值"])
                for w in FORBIDDEN:
                    self.assertNotIn(w, text,
                                     msg="条目「%s」出现禁用词「%s」：%s"
                                         % (it["项"], w, text))

    def test_说明含免责且无禁用词(self):
        for ev in self.evs:
            self.assertIn(DISCLAIMER, ev["说明"])
            body = ev["说明"].replace(DISCLAIMER, "")
            # 说明里允许出现"疾病/寿命/投资/婚配"（免责原文已剔除），其余禁用
            for w in ("必然", "一定", "概率", "必定", "必胜", "必败"):
                self.assertNotIn(w, body,
                                 msg="说明出现禁用词「%s」：%s" % (w, body[:80]))

    def test_每个案例条目数不少于四条(self):
        for ev in self.evs:
            self.assertGreaterEqual(len(ev["条目"]), 4)

    def test_条目依据均带锚点(self):
        for ev in self.evs:
            for it in ev["条目"]:
                self.assertTrue(str(it["依据"]).startswith("docs/08"),
                                msg="条目依据未带 docs/08 锚点：%r" % it)


if __name__ == "__main__":
    unittest.main(verbosity=2)
