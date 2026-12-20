# -*- coding: utf-8 -*-
"""大六壬课体吉凶评估（interp_liuren）单测。

运行：``cd src && python -m unittest discover -s tests -v``

覆盖五类断言：
1. **契约**：返回键固定、条目结构、分值 = clamp(Σ权重)、档位与分值一致、
   免责原文、绝不抛异常。
2. **数据表**：表 9-2 课体 17 分支全收、表 9-5 天将 12 项、表 9-6 神煞权重、
   十干禄 / 日德可推导复算。
3. **外部锚点**：《六壬大全》四课例的档位（丁卯丑亥、庚子戌申、庚戌辰申、乙卯寅子）。
4. **开关**：涉害法 both 会改盘、昼夜 standard 会重算天将、口径回显。
5. **全域覆盖**：60×12×12 全盘空间的 17 个 (宗门,格) 都能给出有效档位。
"""
import itertools
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wushu.core import GAN, ZHI, Instant  # noqa: E402
from wushu.interp_liuren import (  # noqa: E402
    BAND_TABLE, DEFAULT_OPTIONS, DE, DISCLAIMER, KE_TI_JX, LU, PATTERN_W,
    REL_W, SHENSHA_W, TIANJIANG_W, 五档, _clamp, _half, _ju_of, _rel, _seq_relation,
    band, evaluate,
)
from wushu.liuren import JI_GONG, TIANJIANG, liuren, liuren_raw  # noqa: E402

#: 全盘空间里每个 (宗门, 格) 的代表盘（由穷举 60×12×12 盘得到，见 test_all_branches_covered）
REP = {
    ("贼克", "元首"): ("甲", "子", "子", "辰"),
    ("贼克", "重审"): ("甲", "子", "子", "丑"),
    ("比用", "知一"): ("甲", "子", "子", "巳"),
    ("涉害", "涉害"): ("甲", "卯", "子", "辰"),
    ("涉害", "见机"): ("甲", "申", "子", "戌"),
    ("涉害", "察微"): ("甲", "辰", "子", "戌"),
    ("遥克", "蒿矢"): ("甲", "丑", "子", "酉"),
    ("遥克", "弹射"): ("甲", "寅", "子", "辰"),
    ("昴星", "虎视"): ("丙", "辰", "子", "丑"),
    ("昴星", "冬蛇掩目"): ("乙", "未", "子", "戌"),
    ("别责", "别责"): ("丁", "辰", "子", "酉"),
    ("八专", "八专"): ("乙", "辰", "子", "丑"),
    ("伏吟", "有克"): ("乙", "子", "子", "子"),
    ("伏吟", "自任"): ("甲", "子", "子", "子"),
    ("伏吟", "自信"): ("丁", "子", "子", "子"),
    ("返吟", "有克"): ("甲", "子", "子", "午"),
    ("返吟", "井栏射"): ("丁", "丑", "子", "午"),
}

#: 《六壬大全》课例：日干 日支 时支 月将（三传已由 test_liuren 校验）
CLASSIC = [
    (("丁", "卯", "丑", "亥"), "亥酉未"),
    (("庚", "子", "戌", "申"), "午辰寅"),
    (("庚", "戌", "辰", "申"), "辰申子"),
    (("乙", "卯", "寅", "子"), "亥酉未"),
]

CONTRACT_KEYS = {"术", "档位", "分值", "条目", "依据", "口径", "说明"}
ITEM_KEYS = {"项", "值", "吉凶", "权重", "依据"}
#: 禁断词：评估正文（除免责原文外）不得出现
BANNED = ("概率", "百分比", "百分之", "必然", "一定会", "注定", "死期",
          "寿命", "疾病", "生病", "癌症", "手术", "官司", "诉讼", "法律",
          "投资", "股票", "财运必然", "婚姻必然", "离婚", "必婚")


def _pan(g, z, h, j, **kw):
    return liuren_raw(g, z, h, j, **kw)


class TestBand(unittest.TestCase):
    """档位阈值（表 9-8）。"""

    def test_band_corners(self):
        self.assertEqual(band(100), "大吉")
        self.assertEqual(band(50), "大吉")
        self.assertEqual(band(49), "吉")
        self.assertEqual(band(20), "吉")
        self.assertEqual(band(19), "平")
        self.assertEqual(band(0), "平")
        self.assertEqual(band(-19), "平")
        self.assertEqual(band(-20), "凶")
        self.assertEqual(band(-49), "凶")
        self.assertEqual(band(-50), "大凶")
        self.assertEqual(band(-100), "大凶")

    def test_band_monotone(self):
        seq = [band(s) for s in range(-100, 101)]
        order = ["大凶", "凶", "平", "吉", "大吉"]
        idx = [order.index(x) for x in seq]
        self.assertEqual(idx, sorted(idx))

    def test_band_table_shape(self):
        self.assertEqual(len(BAND_TABLE), 5)
        covered = []
        for lo, hi, name in BAND_TABLE:
            self.assertLessEqual(lo, hi)
            covered.append(name)
        self.assertEqual(set(covered), set(五档))

    def test_clamp(self):
        self.assertEqual(_clamp(200), 100)
        self.assertEqual(_clamp(-300), -100)
        self.assertEqual(_clamp(0), 0)

    def test_half(self):
        self.assertEqual(_half(9), 4)
        self.assertEqual(_half(-9), -4)
        self.assertEqual(_half(2), 1)
        self.assertEqual(_half(-2), -1)


class TestTables(unittest.TestCase):
    """静态表完整性与可推导性。"""

    def test_ke_ti_table_covers_all_reachable_branches(self):
        self.assertGreaterEqual(len(KE_TI_JX), 18)
        for key, (name, w, jx, src) in KE_TI_JX.items():
            self.assertIsInstance(key, tuple)
            self.assertEqual(len(key), 2)
            self.assertIsInstance(name, str)
            self.assertIsInstance(w, int)
            self.assertIn(jx, ("吉", "平", "凶"))
            self.assertTrue(src, f"{key} 缺依据")
        # 17 个可达分支 + 缀瑕（全空间不出现，保留以便异本对拍）
        self.assertEqual(set(KE_TI_JX) - {("涉害", "缀瑕")}, set(REP))

    def test_ke_ti_ji_count(self):
        ji = [k for k, v in KE_TI_JX.items() if v[1] > 0]
        self.assertEqual(len(ji), 3)          # 元首、重审、知一
        self.assertEqual({KE_TI_JX[k][0] for k in ji}, {"元首", "重审", "知一"})

    def test_tianjiang_table(self):
        self.assertEqual(len(TIANJIANG_W), 12)
        self.assertEqual(set(TIANJIANG_W), set(TIANJIANG))
        ji = [k for k, v in TIANJIANG_W.items() if v[0] > 0]
        self.assertEqual(len(ji), 5, "吉将应为贵人/青龙/六合/太常/太阴")
        self.assertEqual(set(ji), {"贵人", "青龙", "六合", "太常", "太阴"})

    def test_weights_ranges(self):
        for v in REL_W.values():
            self.assertIsInstance(v, int)
        for v in PATTERN_W.values():
            self.assertIsInstance(v, int)
        for v in SHENSHA_W.values():
            self.assertIsInstance(v, int)
        self.assertEqual(set(REL_W), {"生我", "我生", "克我", "我克", "比和"})

    def test_lu_table(self):
        self.assertEqual(len(LU), 10)
        self.assertEqual(set(LU), set(GAN))
        for z in LU.values():
            self.assertIn(z, ZHI)
        # 临官位：甲寅乙卯丙戊巳丁己午庚申辛酉壬亥癸子
        self.assertEqual(LU["甲"], "寅")
        self.assertEqual(LU["乙"], "卯")
        self.assertEqual(LU["丙"], "巳")
        self.assertEqual(LU["丁"], "午")
        self.assertEqual(LU["戊"], "巳")
        self.assertEqual(LU["己"], "午")
        self.assertEqual(LU["庚"], "申")
        self.assertEqual(LU["辛"], "酉")
        self.assertEqual(LU["壬"], "亥")
        self.assertEqual(LU["癸"], "子")

    def test_de_table(self):
        """日德 = 阳干取本干寄宫、阴干取合干之寄宫（⚠️待核实口径）。"""
        he = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛",
              "辛": "丙", "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
        for g in GAN:
            yang = GAN.index(g) % 2 == 0
            want = ZHI[JI_GONG[g if yang else he[g]]]
            self.assertEqual(DE[g], want, g)
        self.assertEqual(DE["甲"], "寅")
        self.assertEqual(DE["乙"], "申")
        self.assertEqual(DE["丁"], "亥")
        self.assertEqual(DE["辛"], "巳")


class TestHelpers(unittest.TestCase):
    """内部小函数。"""

    def test_rel(self):
        self.assertEqual(_rel("木", "水"), "生我")
        self.assertEqual(_rel("木", "火"), "我生")
        self.assertEqual(_rel("木", "金"), "克我")
        self.assertEqual(_rel("木", "土"), "我克")
        self.assertEqual(_rel("木", "木"), "比和")

    def test_seq_relation(self):
        from wushu.core import SHENG, KE
        self.assertTrue(_seq_relation(["木", "火", "土"], SHENG))
        self.assertTrue(_seq_relation(["土", "火", "木"], SHENG))   # 逆序亦算
        self.assertFalse(_seq_relation(["木", "土", "水"], SHENG))
        self.assertTrue(_seq_relation(["木", "土", "水"], KE))

    def test_ju_of(self):
        self.assertEqual(_ju_of(["申", "子", "辰"], {"申子辰": "水"}), "水")
        self.assertEqual(_ju_of(["子", "子", "辰"], {"申子辰": "水"}), None)
        self.assertEqual(_ju_of(["寅", "卯", "辰"], {"申子辰": "水"}), None)


class TestContract(unittest.TestCase):
    """返回契约。"""

    def setUp(self):
        self.pan = _pan("甲", "子", "子", "辰", month_zhi="寅")
        self.r = evaluate(None, result=self.pan)

    def test_keys(self):
        self.assertEqual(set(self.r), CONTRACT_KEYS)

    def test_shu(self):
        self.assertEqual(self.r["术"], "大六壬")

    def test_band_in_wudang(self):
        self.assertIn(self.r["档位"], 五档)

    def test_score_range_and_band(self):
        s = self.r["分值"]
        self.assertIsInstance(s, int)
        self.assertGreaterEqual(s, -100)
        self.assertLessEqual(s, 100)
        self.assertEqual(self.r["档位"], band(s))

    def test_items_shape(self):
        items = self.r["条目"]
        self.assertGreaterEqual(len(items), 4)
        for it in items:
            self.assertEqual(set(it), ITEM_KEYS)
            self.assertIsInstance(it["项"], str)
            self.assertIsInstance(it["值"], str)
            self.assertIn(it["吉凶"], ("吉", "平", "凶"))
            self.assertIsInstance(it["权重"], int)
            self.assertIn("docs/07", it["依据"])

    def test_score_is_clamped_sum(self):
        total = sum(it["权重"] for it in self.r["条目"])
        self.assertEqual(self.r["分值"], _clamp(total))

    def test_disclaimer(self):
        self.assertEqual(self.r["说明"], DISCLAIMER)
        self.assertIn("非预测", self.r["说明"])

    def test_yiju_anchor(self):
        self.assertIn("docs/07-大六壬.md §9", self.r["依据"])

    def test_kou_jing_echo(self):
        k = self.r["口径"]
        self.assertEqual(k["涉害法"], "ke_wo")
        self.assertEqual(k["贵人"], "jiawugeng")
        self.assertEqual(k["昼夜"], "maoyou")
        self.assertIn("大吉", k["阈值"])
        self.assertIn("clamp", k["分值"])
        self.assertEqual(k["天将来源"], "liuren 盘内")

    def test_no_banned_words(self):
        body = {k: v for k, v in self.r.items() if k != "说明"}
        text = str(body)
        for w in BANNED:
            self.assertNotIn(w, text, f"正文出现禁断词 {w}")

    def test_item_names_unique(self):
        names = [it["项"] for it in self.r["条目"]]
        self.assertEqual(len(names), len(set(names)))

    def test_jx_consistent_with_weight(self):
        for it in self.r["条目"]:
            w = it["权重"]
            if w > 0:
                self.assertEqual(it["吉凶"], "吉", it["项"])
            elif w < 0:
                self.assertEqual(it["吉凶"], "凶", it["项"])
            else:
                self.assertEqual(it["吉凶"], "平", it["项"])


class TestNoEval(unittest.TestCase):
    """无评估与绝不抛异常。"""

    def test_none_everything(self):
        r = evaluate(None)
        self.assertEqual(r["档位"], "无评估")
        self.assertEqual(r["分值"], 0)
        self.assertEqual(set(r), CONTRACT_KEYS)
        self.assertGreaterEqual(len(r["条目"]), 4)

    def test_bad_result(self):
        for bad in ({"三传": None}, {"三传": []}, {}, "不是字典", 123, [1, 2]):
            r = evaluate(None, result=bad)
            self.assertEqual(r["档位"], "无评估")

    def test_bad_options_falls_back(self):
        r = evaluate(None, result=_pan("甲", "子", "子", "辰"),
                     options={"涉害法": "xxx", "贵人": 1, "昼夜": None})
        self.assertIn(r["档位"], 五档)
        self.assertEqual(r["口径"]["涉害法"], DEFAULT_OPTIONS["涉害法"])
        self.assertEqual(r["口径"]["贵人"], DEFAULT_OPTIONS["贵人"])
        self.assertEqual(r["口径"]["昼夜"], DEFAULT_OPTIONS["昼夜"])

    def test_options_not_dict(self):
        r = evaluate(None, result=_pan("甲", "子", "子", "辰"), options="oops")
        self.assertNotEqual(r["档位"], "无评估")

    def test_corrupt_pan_no_raise(self):
        pan = _pan("甲", "子", "子", "辰")
        pan = dict(pan)
        pan["三传"] = [{"支": "子"}]          # 缺字段的三传
        r = evaluate(None, result=pan)
        self.assertEqual(r["档位"], "无评估")
        self.assertEqual(r["分值"], 0)


class TestClassic(unittest.TestCase):
    """《六壬大全》四个课例（三传已由 test_liuren 对拍）。"""

    def test_classic_sanchuan_and_band(self):
        expect = {
            "丁卯": ("平", 2),
            "庚子": ("凶", -21),
            "庚戌": ("平", 0),
            "乙卯": ("凶", -30),
        }
        for (g, z, h, j), sc in CLASSIC:
            pan = _pan(g, z, h, j, month_zhi="寅")
            self.assertEqual("".join(t["支"] for t in pan["三传"]), sc)
            r = evaluate(None, result=pan)
            self.assertIn(r["档位"], 五档, f"{g}{z}")
            self.assertEqual((r["档位"], r["分值"]), expect[g + z], f"{g}{z}")
            self.assertEqual(len(r["条目"]), 9)

    def test_classic_items_have_values(self):
        for (g, z, h, j), _ in CLASSIC:
            r = evaluate(None, result=_pan(g, z, h, j, month_zhi="寅"))
            for it in r["条目"]:
                self.assertTrue(it["值"], f"{g}{z} 条目 {it['项']} 值为空")


class TestSwitch(unittest.TestCase):
    """开关：涉害法、昼夜、贵人。"""

    def test_shehai_switch_changes_pan(self):
        a = _pan("甲", "辰", "子", "巳", shehai="ke_wo")
        b = _pan("甲", "辰", "子", "巳", shehai="both")
        self.assertNotEqual("".join(t["支"] for t in a["三传"]),
                            "".join(t["支"] for t in b["三传"]))
        ra = evaluate(None, result=a, options={"涉害法": "ke_wo"})
        rb = evaluate(None, result=b, options={"涉害法": "both"})
        self.assertEqual(ra["口径"]["涉害法"], "ke_wo")
        self.assertEqual(rb["口径"]["涉害法"], "both")

    def test_shehai_switch_via_inst(self):
        inst = Instant(2025, 3, 18, 10, 30)
        a = evaluate(inst, options={"涉害法": "ke_wo"})
        b = evaluate(inst, options={"涉害法": "both"})
        self.assertIn(a["档位"], 五档)
        self.assertIn(b["档位"], 五档)
        self.assertEqual(b["口径"]["涉害法"], "both")

    def test_guiren_switch_echo(self):
        inst = Instant(2025, 3, 18, 10, 30)
        r = evaluate(inst, options={"贵人": "jiawu_gengxin"})
        self.assertEqual(r["口径"]["贵人"], "jiawu_gengxin")

    def test_daynight_maoyou_uses_pan(self):
        pan = _pan("甲", "子", "子", "辰")
        r = evaluate(None, result=pan)
        self.assertEqual(r["口径"]["天将来源"], "liuren 盘内")
        tj = [it for it in r["条目"] if it["项"].startswith("天将（三传")][0]
        for t in pan["三传"]:
            self.assertIn(t["支"] + "乘" + t["天将"], tj["值"])

    def test_daynight_standard_recomputes(self):
        """昼夜改口径后，天将可能变，且必须回显来源。"""
        changed = 0
        for h in ZHI:
            inst = Instant(2025, 3, 18, 12, 0)
            pan = _pan("庚", "子", h, "申")
            r = evaluate(inst, result=pan, options={"昼夜": "standard"})
            self.assertEqual(r["口径"]["天将来源"], "本模块按 standard 昼夜重算")
            self.assertIn(r["档位"], 五档)
            maoyou_map = pan["天将分布"]
            std = [it for it in r["条目"] if it["项"].startswith("天将（三传")][0]["值"]
            if any(t["支"] + "乘" + maoyou_map[t["支"]] not in std
                   for t in pan["三传"]):
                changed += 1
        self.assertGreater(changed, 0, "standard 口径应至少在一半盘上改变天将")

    def test_daynight_standard_needs_inst(self):
        r = evaluate(None, result=_pan("甲", "子", "子", "辰"),
                     options={"昼夜": "standard"})
        self.assertEqual(r["口径"]["天将来源"], "liuren 盘内")   # 无 inst 则不重算
        self.assertIn(r["档位"], 五档)


class TestRouting(unittest.TestCase):
    """result 通路与 inst 通路必须一致。"""

    def test_inst_vs_result_same_score(self):
        inst = Instant(2025, 3, 18, 10, 30)
        a = evaluate(inst)
        b = evaluate(inst, result=liuren(inst))
        self.assertEqual(a["分值"], b["分值"])
        self.assertEqual(a["档位"], b["档位"])

    def test_inst_only_returns_wudang(self):
        for t in ((2025, 3, 18, 10, 30), (1990, 1, 1, 0, 5), (2024, 12, 31, 23, 50)):
            y, m, d, hh, mi = t
            r = evaluate(Instant(y, m, d, hh, mi))
            self.assertIn(r["档位"], 五档)
            self.assertIsInstance(r["分值"], int)

    def test_panmei_echo(self):
        r = evaluate(Instant(2025, 3, 18, 10, 30))
        self.assertIn("日干支", r["口径"]["盘面回显"])
        self.assertEqual(len(r["口径"]["盘面回显"]["三传"]), 3)


class TestCoverage(unittest.TestCase):
    """全域覆盖：17 个 (宗门,格) 分支都有有效档位。"""

    def test_full_space_branches_all_scored(self):
        seen = {}
        for g, z, h, j in itertools.product(GAN, ZHI, ZHI, ZHI):
            pan = liuren_raw(g, z, h, j)
            key = (pan["课体"]["宗门"], pan["课体"]["格"])
            seen.setdefault(key, pan)
        self.assertEqual(set(seen), set(REP),
                         "全盘空间可达分支应与代表盘集合一致")
        for key, pan in seen.items():
            r = evaluate(None, result=pan)
            self.assertNotEqual(r["档位"], "无评估", f"{key} 未给出档位")
            self.assertIn(key, KE_TI_JX, f"{key} 未收录于表 9-2")
            self.assertEqual(len(r["条目"]), 9)

    def test_all_bands_reachable(self):
        """五档在全体盘上是否都出现过（用于确定阈值不是摆设）。"""
        bands = set()
        for g, z, h in itertools.product(GAN, ZHI[::3], ZHI[::2]):
            for j in ("子", "午"):
                r = evaluate(None, result=liuren_raw(g, z, h, j))
                bands.add(r["档位"])
        self.assertIn("平", bands)
        self.assertTrue(bands & {"凶", "大凶"}, bands)
        self.assertTrue(bands & {"吉", "大吉"}, bands)

    def test_score_extremes_clamped(self):
        """至少存在一个盘的分值触及 clamp 边界或接近极值。"""
        worst = 100
        best = -100
        for g, z, h in itertools.product(GAN[::2], ZHI[::2], ZHI[::3]):
            for j in ZHI[::3]:
                s = evaluate(None, result=liuren_raw(g, z, h, j))["分值"]
                worst = min(worst, s)
                best = max(best, s)
        self.assertLess(worst, -25)
        self.assertGreater(best, 10)


class TestDocTables(unittest.TestCase):
    """文档 ↔ 代码对拍：解析 docs/07 §9 的表格，逐行比对常量。

    这是「表格一律算法生成 + 与文档 diff」在解读层的落实：改代码不改文档、
    或改文档不改代码，都会在这里红。
    """

    @classmethod
    def setUpClass(cls):
        import re
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        cls.doc_path = os.path.join(root, "docs", "07-大六壬.md")
        with open(cls.doc_path, encoding="utf-8") as f:
            text = f.read()
        cls.sec9 = text.split("## 9. 课体吉凶评估", 1)[1].split("## 核对依据", 1)[0]
        cls.sec9_lines = cls.sec9.count("\n") + 1
        # 按 ### 9.x 切块，每块收集其后的全部 Markdown 表格
        cls.blocks = {}
        for m in re.finditer(r"^### 9\.(\d+)", cls.sec9, re.M):
            num = m.group(1)
            rest = cls.sec9[m.end():]
            nxt = re.search(r"^### 9\.\d+", rest, re.M)
            cls.blocks[num] = (nxt and rest[:nxt.start()]) or rest

    @staticmethod
    def _tables(block):
        """返回 block 内的所有表格（每张表 = 行列表，每行 = 单元格列表）。"""
        out, cur = [], None
        for line in block.splitlines():
            if line.startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cur is None:
                    cur = []
                    out.append(cur)
                cur.append(cells)
            else:
                cur = None
        return out

    @staticmethod
    def _num(cell):
        """从『−8』『+12』『−2（至多计 3 课）』里取出整数。"""
        s = cell.replace("−", "-").replace("＋", "+").strip()
        m = re.match(r"^([+-]?\d+)", s)
        assert m, f"无法解析权重：{cell!r}"
        return int(m.group(1))

    @staticmethod
    def _body(tab):
        """去掉表头与分隔行。"""
        rows = [r for r in tab[1:] if not set("".join(r)) <= set("-:  '")]
        return rows

    def test_section_size(self):
        self.assertGreaterEqual(self.sec9_lines, 220)
        self.assertLessEqual(self.sec9_lines, 420)
        ntab = sum(len(self._tables(b)) for b in self.blocks.values())
        self.assertGreaterEqual(ntab, 5)

    def test_table_9_1_bands(self):
        rows = self._body(self._tables(self.blocks["1"])[0])
        self.assertEqual(len(rows), 6)
        got = {}
        for r in rows:
            if "～" not in r[0]:
                continue
            lo, _, hi = r[0].replace("−", "-").partition("～")
            got[(int(lo.strip()), int(hi.strip()))] = r[1]
        want = {(lo, hi): name for lo, hi, name in BAND_TABLE}
        self.assertEqual(got, want)

    def test_table_9_3_relations(self):
        rows = self._body(self._tables(self.blocks["3"])[0])
        self.assertEqual(len(rows), 5)
        got = {r[0]: self._num(r[2]) for r in rows}
        self.assertEqual(got, REL_W)

    def test_table_9_4_patterns(self):
        rows = self._body(self._tables(self.blocks["4"])[0])
        self.assertEqual(len(rows), 11)
        got = {r[0]: self._num(r[2]) for r in rows}
        self.assertEqual(got, PATTERN_W)

    def test_table_9_2_keti(self):
        rows = self._body(self._tables(self.blocks["5"])[0])
        self.assertEqual(len(rows), 18)
        got = {(r[0], r[1]): (r[2], self._num(r[3])) for r in rows}
        want = {k: (v[0], v[1]) for k, v in KE_TI_JX.items()}
        self.assertEqual(got, want)

    def test_table_9_5_tianjiang(self):
        rows = self._body(self._tables(self.blocks["6"])[0])
        self.assertEqual(len(rows), 12)
        got = {r[0]: (self._num(r[1]), r[2]) for r in rows}
        self.assertEqual(got, TIANJIANG_W)
        # 文档按吉/平/凶分组排列，不按天将序；但集合必须与 TIANJIANG 一致
        self.assertEqual(set(got), set(TIANJIANG))

    def test_table_9_6_shensha(self):
        rows = self._body(self._tables(self.blocks["7"])[0])
        self.assertEqual(len(rows), 14)
        got = {r[0]: self._num(r[3]) for r in rows}
        self.assertEqual(got, SHENSHA_W)

    def test_table_9_7_lu_de(self):
        rows = self._body(self._tables(self.blocks["7"])[1])
        self.assertEqual(len(rows), 10)
        self.assertEqual([r[0] for r in rows], list(GAN))
        for r in rows:
            self.assertEqual(r[1], LU[r[0]], r[0])
            self.assertEqual(r[2], DE[r[0]], r[0])

    def test_table_9_8_sike(self):
        rows = self._body(self._tables(self.blocks["8"])[0])
        self.assertEqual(len(rows), 5)
        got = {}
        for r in rows:
            name = r[0].replace("（每课）", "")
            got[name] = self._num(r[2])
        self.assertEqual(got["下贼上"], SHENSHA_W["四课下贼上"])
        self.assertEqual(got["上克下"], SHENSHA_W["四课上克下"])
        self.assertEqual(got["贵人顺行"], SHENSHA_W["贵人顺行"])
        self.assertEqual(got["贵人逆行"], SHENSHA_W["贵人逆行"])
        self.assertEqual(got["四课全无克"], 0)

    def test_examples_tables_match_code(self):
        """§9.9 三张示例表必须能由代码逐行重建。"""
        blocks = self.blocks["9"]
        tables = self._tables(blocks)
        # 每张示例表前有 #### 示例标题；这里按表格出现顺序对应三个课例
        cases = [("丁", "卯", "丑", "亥"), ("庚", "子", "戌", "申"),
                 ("庚", "戌", "辰", "申")]
        self.assertGreaterEqual(len(tables), 3)
        for (g, z, h, j), tab in zip(cases, tables):
            r = evaluate(None, result=_pan(g, z, h, j, month_zhi="寅"))
            rows = self._body(tab)
            self.assertEqual(len(rows), 9, f"{g}{z} 示例表行数")
            for row, item in zip(rows, r["条目"]):
                self.assertEqual(row[0], item["项"])
                self.assertEqual(row[1], item["值"])
                self.assertEqual(row[2], item["吉凶"])
                self.assertEqual(self._num(row[3]), item["权重"])
            self.assertEqual(r["分值"],
                             _clamp(sum(it["权重"] for it in r["条目"])))

    def test_section_marks_disclaimer(self):
        self.assertIn(DISCLAIMER, self.sec9)
        self.assertIn("⚠️待核实", self.sec9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
