#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""黄历（日家）单元测试。

对应文档：``docs/12-黄历与日家吉凶.md``。
每条断言都要能追溯到文档某一节或一个外部锚点（注释里标「锚点：」）。

运行：``python -m unittest src/tests/test_almanac.py``（仓库根目录）
     或 ``cd src && python -m unittest tests.test_almanac``
"""

import unittest

from wushu.core import GAN, ZHI, Instant, gz_str, jdn
from wushu import almanac as A


def _d(y, m, d):
    return A.almanac(Instant(y, m, d, 12, 0))


class TestStructure(unittest.TestCase):
    """§1.2 输出契约：17 个固定键，各键类型固定。"""

    def test_keys_complete(self):
        out = _d(2024, 1, 1)
        expect = {"日期", "农历", "日干支", "月建", "值神", "建除", "二十八宿",
                  "吉神", "凶煞", "宜", "忌", "依据", "冲煞", "彭祖百忌",
                  "吉时", "说明", "口径"}
        self.assertEqual(set(out), expect)

    def test_dict_fields(self):
        out = _d(2024, 1, 1)
        for k in ("月建", "值神", "建除", "二十八宿", "冲煞", "彭祖百忌", "口径"):
            self.assertIsInstance(out[k], dict, k)
        for k in ("吉神", "凶煞", "宜", "忌"):
            self.assertIsInstance(out[k], list, k)

    def test_disclaimer_verbatim(self):
        # 说明必须逐字包含免责原文（契约硬要求，不许改写）
        self.assertEqual(_d(2024, 6, 1)["说明"], A.DISCLAIMER)
        self.assertIn("传统断语，非预测", A.DISCLAIMER)
        self.assertIn("不构成任何专业建议", A.DISCLAIMER)

    def test_jishi_has_twelve(self):
        out = _d(2024, 1, 1)
        self.assertEqual(len(out["吉时"]), 12)
        self.assertEqual([h["时辰"] for h in out["吉时"]], list(ZHI))
        for h in out["吉时"]:
            self.assertEqual(set(h), {"时辰", "干支", "神", "吉凶"})
            self.assertIn(h["吉凶"], ("吉", "凶"))


class TestDayGanZhi(unittest.TestCase):
    """§2.1：日干支必须直接取自内核 ``Instant``，不得自行再算一遍。"""

    def test_matches_core(self):
        for y, m, d in ((2024, 1, 1), (2024, 2, 10), (2023, 3, 22),
                        (2025, 12, 31), (2026, 11, 1)):
            inst = Instant(y, m, d, 12, 0)
            out = A.almanac(inst)
            self.assertEqual(out["日干支"], inst.pillars()["日柱"],
                             "%04d-%02d-%02d" % (y, m, d))
            self.assertEqual(out["日干支"], gz_str(int(inst.day_gz)))

    def test_known_day(self):
        # 锚点：2024-01-01 为甲子日（(jdn+49)%60==0）
        self.assertEqual(jdn(2024, 1, 1) % 60, (0 - 49) % 60)
        self.assertEqual(_d(2024, 1, 1)["日干支"], "甲子")
        self.assertEqual(_d(2024, 2, 10)["日干支"], "甲辰")


class TestJianChu(unittest.TestCase):
    """§3.2 建除十二神：index = (日支 − 月支) % 12，12 日闭合。"""

    def test_twelve_day_closure(self):
        # 同月之内连续 12 天，日支与月支的相对位移走遍 0..11
        seen = set()
        for day_zhi in range(12):
            for month_zhi in range(12):
                idx = A.jianchu_of(month_zhi, day_zhi)["序"]
                self.assertEqual(idx, (day_zhi - month_zhi) % 12)
                seen.add(idx)
        self.assertEqual(seen, set(range(12)))

    def test_cycle_closes_after_twelve_days(self):
        # 同月建下日支连走 12 天，十二神各现一次且首尾相接成环
        seq = [A.jianchu_of(2, dz)["神"] for dz in range(12)]
        self.assertEqual(len(set(seq)), 12)
        self.assertEqual(set(seq), set(A.JIANCHU_NAMES))
        for i in range(12):
            self.assertEqual(A.JIANCHU_NAMES.index(seq[i]),
                             (A.JIANCHU_NAMES.index(seq[(i + 1) % 12]) - 1) % 12)

    def test_real_days(self):
        # 锚点（便民查询万年历 2024-01 逐日）：01-01 建、01-03 满、01-08 破
        self.assertEqual(_d(2024, 1, 1)["建除"]["神"], "建")
        self.assertEqual(_d(2024, 1, 3)["建除"]["神"], "满")
        self.assertEqual(_d(2024, 1, 8)["建除"]["神"], "破")
        self.assertEqual(_d(2024, 2, 10)["建除"]["神"], "满")

    def test_huangdao_split(self):
        # 六黄道：除危定执成开；六黑道：建满平收闭破
        huang = {i for i in range(12) if i in A.JIANCHU_HUANG}
        self.assertEqual({A.JIANCHU_NAMES[i] for i in huang},
                         {"除", "危", "定", "执", "成", "开"})


class TestZhiShen(unittest.TestCase):
    """§3.3 日家黄黑道十二神：god = (日支 − 2×月支 + 4) % 12。"""

    def test_formula_and_anchor(self):
        # 锚点：2024-01-01（子月甲子日）值神＝金匮，两站一致
        self.assertEqual(_d(2024, 1, 1)["值神"]["神"], "金匮")
        self.assertTrue(_d(2024, 1, 1)["值神"]["黄道"])
        # 锚点：2024-02-10（寅月甲辰日）值神＝金匮（d5168 明标「黄道吉日」）
        self.assertEqual(_d(2024, 2, 10)["值神"]["神"], "金匮")
        self.assertEqual(A.zhishen_of(2, 4)["序"], (4 - 2 * 2 + 4) % 12)

    def test_huangdao_set(self):
        self.assertEqual({A.HUANGDAO_NAMES[i] for i in A.HUANGDAO_SET},
                         {"青龙", "明堂", "金匮", "天德", "玉堂", "司命"})

    def test_zheng_yue_ge(self):
        # 正月的黄道日支 = 子丑辰巳未戌（由 (日支−2*月支+4)%12 ∈ 黄道集反解；
        # 正月建寅 → month_zhi 索引 2）
        got = {ZHI[dz] for dz in range(12) if A.zhishen_of(2, dz)["黄道"]}
        self.assertEqual(got, set("子丑辰巳未戌"))


class TestXiu(unittest.TestCase):
    """§3.4 二十八宿值日：28 日闭合 + 锚点链。"""

    def test_28_day_closure(self):
        base = jdn(2024, 2, 1)
        seq = [A.xiu_of(base + i)["序"] for i in range(28)]
        self.assertEqual(set(seq), set(range(28)))
        self.assertEqual(len(set(seq)), 28)
        self.assertEqual(A.xiu_of(base + 28)["序"], seq[0])
        self.assertEqual(A.xiu_of(base + 56)["序"], seq[0])

    def test_anchor_chain(self):
        # 锚点：便民查询 2024-02-01 房、02-02 心、02-03 尾、02-04 箕、02-05 斗、
        #       02-06 牛（连续六日链）；02-10 室（d5168 独立来源）。⚠️待核实：锚点偏移会让全盘错位。
        want = ["房", "心", "尾", "箕", "斗", "牛"]
        got = [A.xiu_of(jdn(2024, 2, 1 + i))["宿"][0] for i in range(6)]
        self.assertEqual(got, want)
        self.assertEqual(A.xiu_of(jdn(2024, 2, 10))["宿"], "室宿")

    def test_full_names_and_wuxing(self):
        out = _d(2024, 2, 10)["二十八宿"]
        self.assertEqual(out["全名"], "室火猪")
        self.assertEqual(out["五行"], "火")
        self.assertEqual(out["动物"], "猪")
        self.assertEqual(out["四象"], "北方玄武")
        self.assertEqual(len(A.XIUXIU_TABLE), 28)
        self.assertEqual({t[0] for t in A.XIUXIU_TABLE}, set(A.XIU28_NAMES))

    def test_anchor_switch_shifts_all(self):
        a = A.almanac(Instant(2024, 2, 1, 12, 0), {"宿锚点": "2024-02-01房"})
        b = A.almanac(Instant(2024, 2, 1, 12, 0), {"宿锚点": "1900-01-01角"})
        self.assertNotEqual(a["二十八宿"]["宿"], b["二十八宿"]["宿"])
        self.assertIn("宿锚点", a["口径"])


class TestChongSha(unittest.TestCase):
    """§3.7 冲煞：冲支 = 日支 + 6；煞方按三合局。"""

    def test_chong_branch(self):
        for dz in range(12):
            self.assertEqual(A.chongsha_of(dz)["冲支"], ZHI[(dz + 6) % 12])

    def test_sha_directions(self):
        self.assertEqual(A.chongsha_of(0)["煞方"], "南")   # 子（申子辰）
        self.assertEqual(A.chongsha_of(1)["煞方"], "东")   # 丑（巳酉丑）
        self.assertEqual(A.chongsha_of(2)["煞方"], "北")   # 寅（寅午戌）
        self.assertEqual(A.chongsha_of(3)["煞方"], "西")   # 卯（亥卯未）
        # 锚点：2024-01-01 冲马煞南；2024-02-10 冲狗煞南
        self.assertEqual(_d(2024, 1, 1)["冲煞"], {"冲": "马", "冲支": "午", "煞方": "南"})
        self.assertEqual(_d(2024, 2, 10)["冲煞"]["冲"], "狗")


class TestJiShi(unittest.TestCase):
    """§3.6 吉时：时家黄黑道 god = (时支 − 日支 + 4) % 12，12 条闭合。"""

    def test_twelve_gods_each_once(self):
        for dz in range(12):
            out = A.jishi_of(dz, 0)
            self.assertEqual(len(out), 12)
            self.assertEqual({h["神"] for h in out}, set(A.SHI_GOD_NAMES))
            self.assertEqual(sum(1 for h in out if h["吉凶"] == "吉"), 6)

    def test_hour_gan_wushu_dun(self):
        # 时干走五鼠遁：子时干 = (日干%5)*2 % 10
        for dg in range(10):
            out = A.jishi_of(0, dg)
            self.assertEqual(out[0]["干支"], GAN[(dg % 5) * 2 % 10] + "子")
            self.assertEqual(out[6]["干支"], GAN[((dg % 5) * 2 + 6) % 10] + "午")

    def test_anchor_jiazi_day(self):
        # 锚点：甲子日的时辰星神（两站一致）子金匮 丑宝光 卯玉堂 巳玄武 未勾陈
        #      申青龙 酉明堂 戌天刑 亥朱雀
        got = {h["时辰"]: h["神"] for h in A.jishi_of(0, 0)}
        self.assertEqual(got["子"], "金匮")
        self.assertEqual(got["丑"], "宝光")
        self.assertEqual(got["卯"], "玉堂")
        self.assertEqual(got["巳"], "玄武")
        self.assertEqual(got["未"], "勾陈")
        self.assertEqual(got["申"], "青龙")
        self.assertEqual(got["酉"], "明堂")
        self.assertEqual(got["戌"], "天刑")
        self.assertEqual(got["亥"], "朱雀")


class TestShenSha(unittest.TestCase):
    """§3.5 吉神凶煞：条数下限与逐日锚点。"""

    def test_coverage_at_least_30(self):
        self.assertGreaterEqual(len(A.JISHEN_YIJI) + len(A.XIONGSHA_YIJI), 30)
        self.assertGreaterEqual(len(A.JISHEN_YIJI), 15)
        self.assertGreaterEqual(len(A.XIONGSHA_YIJI), 15)

    def test_anchors_2024_01_01(self):
        # 锚点：维度网/便民查询 2024-01-01 吉神「天恩 天赦 月恩 四相 官日 敬安 金匮」
        #       → 本实现覆盖其中 天恩/天赦/月恩（金匮体现在值神）
        js = _d(2024, 1, 1)["吉神"]
        self.assertIn("天恩", js)
        self.assertIn("天赦", js)
        self.assertIn("月恩", js)
        self.assertIn("黄道日", js)
        # 凶煞「月建 小时 土府 月厌 地火」→ 本实现覆盖 月建/月厌
        xs = _d(2024, 1, 1)["凶煞"]
        self.assertIn("月建", xs)
        self.assertIn("月厌", xs)

    def test_yanggong_and_shie(self):
        # 锚点：2024-02-22 = 农历正月十三（杨公忌）；2024-02-10 甲辰 为十恶大败
        self.assertIn("杨公忌", _d(2024, 2, 22)["凶煞"])
        self.assertIn("十恶大败", _d(2024, 2, 10)["凶煞"])

    def test_sili_sijue(self):
        # 四离：春分（2024-03-20）前一日；四绝：立春（2024-02-04）前一日
        self.assertIn("四离", _d(2024, 3, 19)["凶煞"])
        self.assertIn("四绝", _d(2024, 2, 3)["凶煞"])


class TestYijiCompose(unittest.TestCase):
    """§4 宜忌合成：非空、≤8、无交集、每条可追溯到源。"""

    def test_nonempty_and_bounded(self):
        for y, m, d in ((2024, 1, 1), (2024, 2, 10), (2024, 2, 22),
                        (2024, 3, 19), (2023, 3, 22)):
            out = _d(y, m, d)
            self.assertTrue(out["宜"], "%04d-%02d-%02d 宜为空" % (y, m, d))
            self.assertTrue(out["忌"], "%04d-%02d-%02d 忌为空" % (y, m, d))
            self.assertLessEqual(len(out["宜"]), 8)
            self.assertLessEqual(len(out["忌"]), 8)

    def test_no_overlap_between_yi_and_ji(self):
        for y, m, d in ((2024, 1, 1), (2024, 2, 10), (2024, 6, 20)):
            out = _d(y, m, d)
            self.assertFalse(set(out["宜"]) & set(out["忌"]))

    def test_every_item_has_basis(self):
        out = _d(2024, 1, 1)
        for item in out["宜"] + out["忌"]:
            self.assertIn(item, out["依据"], item)
            self.assertIn(out["依据"][item]["层"], (0, 1, 2))
            self.assertTrue(out["依据"][item]["源"])

    def test_basis_layers_are_valid(self):
        # 依据里的「源」必须来自实际参与投票的表：值神/建除/宿/吉神/凶煞
        out = _d(2024, 1, 1)
        legit_prefix = ("值神·", "建除·", "宿·")
        for item, basis in out["依据"].items():
            for src in basis["源"]:
                self.assertTrue(
                    src.startswith(legit_prefix)
                    or src in A.JISHEN_YIJI or src in A.XIONGSHA_YIJI, src)


class TestOptions(unittest.TestCase):
    """§6 口径开关：合法值回显、非法值抛 ValueError。"""

    def test_bad_key_raises(self):
        with self.assertRaises(ValueError):
            A.almanac(Instant(2024, 1, 1, 12, 0), {"不存在的开关": "x"})

    def test_bad_value_raises(self):
        with self.assertRaises(ValueError):
            A.almanac(Instant(2024, 1, 1, 12, 0), {"建除流派": "农历日"})
        with self.assertRaises(ValueError):
            A.almanac(Instant(2024, 1, 1, 12, 0), {"宜忌严格度": "中"})
        with self.assertRaises(ValueError):
            A.almanac(Instant(2024, 1, 1, 12, 0), "不是dict")

    def test_defaults_and_echo(self):
        out = A.almanac(Instant(2024, 1, 1, 12, 0))
        self.assertEqual(out["口径"]["建除流派"], "节气月")
        self.assertEqual(out["口径"]["宿锚点"], "2024-02-01房")
        self.assertEqual(out["口径"]["宜忌严格度"], "宽")
        self.assertIn("待核实", out["口径"])

    def test_lunar_month_school(self):
        out = A.almanac(Instant(2024, 1, 1, 12, 0), {"建除流派": "农历月"})
        self.assertEqual(out["口径"]["建除流派"], "农历月")
        self.assertEqual(out["月建"]["口径"], "农历月")
        # 农历十一月 → 月支子（(11+1)%12=0），与节气月同，故当日建除不变
        self.assertEqual(out["建除"]["神"], "建")

    def test_strict_is_subset_of_wide(self):
        for y, m, d in ((2024, 1, 1), (2024, 2, 10), (2024, 6, 20)):
            inst = Instant(y, m, d, 12, 0)
            wide = A.almanac(inst, {"宜忌严格度": "宽"})
            strict = A.almanac(inst, {"宜忌严格度": "严"})
            self.assertTrue(set(strict["宜"]) <= set(wide["宜"]))
            self.assertTrue(set(strict["忌"]) <= set(wide["忌"]))


class TestLunarAndTable(unittest.TestCase):
    """§2 / §3.9：农历文本、闰月、彭祖 22 条。"""

    def test_lunar_text(self):
        out = _d(2024, 1, 1)
        self.assertIn("二〇二三年十一月二十日", out["农历"])
        self.assertIn("癸卯", out["农历"])

    def test_leap_month_marked(self):
        # 2023 有闰二月；2023-03-22 为闰二月初一
        out = _d(2023, 3, 22)
        self.assertIn("闰二月", out["农历"])

    def test_pengzu_tables(self):
        self.assertEqual(len(A.PENGZU_GAN), 10)
        self.assertEqual(len(A.PENGZU_ZHI), 12)
        # 锚点：甲不开仓财物耗散／子不问卜自惹祸殃
        pz = _d(2024, 1, 1)["彭祖百忌"]
        self.assertEqual(pz["干"], "甲不开仓财物耗散")
        self.assertEqual(pz["支"], "子不问卜自惹祸殃")


if __name__ == "__main__":
    unittest.main(verbosity=2)
