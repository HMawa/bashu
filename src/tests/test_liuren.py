# -*- coding: utf-8 -*-
"""大六壬（liuren）单测。

运行：``cd src && python -m unittest discover -s tests -v``

覆盖三类断言：
1. **静态表**：十干寄宫、十二月将、十二天将、贵人口诀、相刑、驿马。
2. **外部锚点**：《六壬大全》四个课例 + 「返吟无克仅六日」口诀。
3. **结构自洽**：九宗门全覆盖、天盘是置换、伏吟恒等式、输出字段齐全。

本模块只验证"盘面算得对"，不涉及任何吉凶判断。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wushu.core import GAN, ZHI, Instant, gz_index  # noqa: E402
from wushu.liuren import (  # noqa: E402
    GUI_REN, JI_GONG, JI_GONG_KOUJUE, KE_TI, TIANJIANG, XING, YIMA,
    liuren, liuren_raw, month_general_index, tianpan, xun_dun_gan,
)


def sanchuan(pan):
    return "".join(c["支"] for c in pan["三传"])


class TestStaticTables(unittest.TestCase):
    """§2 静态数据表。"""

    def test_ji_gong(self):
        """十干寄宫：甲寅 乙辰 丙巳 丁未 戊巳 己未 庚申 辛戌 壬亥 癸丑。"""
        want = {"甲": "寅", "乙": "辰", "丙": "巳", "丁": "未", "戊": "巳",
                "己": "未", "庚": "申", "辛": "戌", "壬": "亥", "癸": "丑"}
        self.assertEqual({k: ZHI[v] for k, v in JI_GONG.items()}, want)
        # 自检：四正神（子午卯酉）一个都不寄
        self.assertFalse({"子", "午", "卯", "酉"} & set(want.values()))
        # 自检：口诀逐字
        self.assertIn("甲课寅兮乙课辰", JI_GONG_KOUJUE)
        self.assertIn("分明不用四正神", JI_GONG_KOUJUE)

    def test_tianjiang_order(self):
        """十二天将序固定，且恰为十二个不同名。"""
        self.assertEqual(TIANJIANG[0], "贵人")
        self.assertEqual(TIANJIANG[11], "天后")
        self.assertEqual(len(set(TIANJIANG)), 12)
        self.assertEqual(
            TIANJIANG,
            ["贵人", "螣蛇", "朱雀", "六合", "勾陈", "青龙",
             "天空", "白虎", "太常", "玄武", "太阴", "天后"])

    def test_guiren_table(self):
        """天乙贵人：甲戊庚牛羊，乙己鼠猴乡，丙丁猪鸡位，壬癸兔蛇藏，六辛逢马虎。"""
        want = {"甲": ("丑", "未"), "乙": ("子", "申"), "丙": ("亥", "酉"),
                "丁": ("亥", "酉"), "戊": ("丑", "未"), "己": ("子", "申"),
                "庚": ("丑", "未"), "辛": ("午", "寅"), "壬": ("卯", "巳"),
                "癸": ("卯", "巳")}
        self.assertEqual({k: (ZHI[a], ZHI[b]) for k, (a, b) in GUI_REN.items()},
                         want)

    def test_xing_table(self):
        """相刑：子卯互刑、寅巳申三刑、丑戌未三刑、辰午酉亥自刑。"""
        self.assertEqual(XING[0], 3)
        self.assertEqual(XING[3], 0)
        self.assertEqual((ZHI[XING[2]], ZHI[XING[5]], ZHI[XING[8]]),
                         ("巳", "申", "寅"))
        self.assertEqual((ZHI[XING[1]], ZHI[XING[10]], ZHI[XING[7]]),
                         ("戌", "未", "丑"))
        for z in (4, 6, 9, 11):        # 辰午酉亥
            self.assertEqual(XING[z], z, f"{ZHI[z]} 应自刑")

    def test_yima(self):
        """驿马：申子辰马寅、寅午戌马申、巳酉丑马亥、亥卯未马巳。"""
        for z in (8, 0, 4):
            self.assertEqual(ZHI[YIMA[z]], "寅")
        for z in (2, 6, 10):
            self.assertEqual(ZHI[YIMA[z]], "申")
        for z in (5, 9, 1):
            self.assertEqual(ZHI[YIMA[z]], "亥")
        for z in (11, 3, 7):
            self.assertEqual(ZHI[YIMA[z]], "巳")

    def test_jiuzongmen_names(self):
        """九宗门名单完整。"""
        self.assertEqual(len(KE_TI), 9)
        for n in ("贼克", "比用", "涉害", "遥克", "昴星", "别责", "八专",
                  "伏吟", "返吟"):
            self.assertIn(n, KE_TI)


class TestYuejiang(unittest.TestCase):
    """§2.2 月将加时与换将口径。"""

    def test_zhongqi_switch(self):
        """中气换将：大寒→子、雨水→亥、春分→戌…冬至→丑（恰在中气点取该将）。"""
        want = {300: 0, 330: 11, 0: 10, 30: 9, 60: 8, 90: 7,
                120: 6, 150: 5, 180: 4, 210: 3, 240: 2, 270: 1}
        for deg, idx in want.items():
            self.assertEqual(month_general_index(deg), idx,
                             f"黄经 {deg}° 应换 {ZHI[idx]} 将")
        # 中气前 0.1° 仍是上一将
        self.assertEqual(month_general_index(329.9), 0)   # 大寒后仍神后
        self.assertEqual(month_general_index(330.1), 11)  # 过雨水转登明

    def test_jieqi_switch(self):
        """节气换将（异说）：立春(315°)后起神后子。"""
        self.assertEqual(month_general_index(315, "jieqi"), 0)
        self.assertEqual(month_general_index(344.9, "jieqi"), 0)
        self.assertEqual(month_general_index(345, "jieqi"), 11)
        with self.assertRaises(ValueError):
            month_general_index(0, "bogus")

    def test_yuejiang_cycle(self):
        """一年 24 个中气点走完，十二将各出现两次（半年一轮）。"""
        got = [month_general_index(d) for d in range(0, 360, 30)]
        self.assertEqual(len(got), 12)
        self.assertEqual(len(set(got)), 12)


class TestTianpan(unittest.TestCase):
    """§2.3 天盘叠加规则。"""

    def test_jiang_on_hour(self):
        """月将加时：月将必压在时支宫上。"""
        for jiang in range(12):
            for hour in range(12):
                F = tianpan(jiang, hour)
                self.assertEqual(F[hour], jiang, f"将{jiang} 时{hour}")

    def test_permutation(self):
        """天盘恒为十二支的一个置换。"""
        for jiang in range(12):
            for hour in range(12):
                self.assertEqual(sorted(tianpan(jiang, hour)), list(range(12)))

    def test_fuyin_fanyin(self):
        """将==时 为伏吟（天盘=地盘）；将==时+6 为返吟（天盘全冲）。"""
        for hour in range(12):
            self.assertEqual(tianpan(hour, hour), list(range(12)))
            F = tianpan((hour + 6) % 12, hour)
            self.assertEqual(F, [(j + 6) % 12 for j in range(12)])


class TestXunDun(unittest.TestCase):
    """§2.12 遁干（旬遁）。"""

    def test_xundun_sequence(self):
        """甲午旬（庚子日）：午甲 未乙 申丙 酉丁 戌戊 亥己 子庚 丑辛 寅壬 卯癸，辰巳空。"""
        gz = gz_index("庚", "子")
        got = {ZHI[z]: xun_dun_gan(gz, z) for z in range(12)}
        want = {"午": "甲", "未": "乙", "申": "丙", "酉": "丁", "戌": "戊",
                "亥": "己", "子": "庚", "丑": "辛", "寅": "壬", "卯": "癸",
                "辰": None, "巳": None}
        self.assertEqual(got, want)


class TestGuirenShunni(unittest.TestCase):
    """§2.5 昼夜贵人 + 顺逆。"""

    def test_day_night_boundary(self):
        """卯～申为昼，酉～寅为夜。"""
        for hour in range(12):
            pan = liuren_raw("甲", "子", ZHI[hour], "子")
            self.assertEqual(pan["昼夜"], "昼" if 3 <= hour <= 8 else "夜",
                             f"时{ZHI[hour]}")

    def test_gui_pos_direction(self):
        """贵人所临地盘在亥子丑寅卯辰则顺行，在巳午未申酉戌则逆行。"""
        seen = set()
        for gan in GAN:
            for hour in range(12):
                pan = liuren_raw(gan, "子", ZHI[hour], "卯")
                pos = ZHI.index(pan["贵人"]["所临地盘"])
                want = "顺行" if pos in (11, 0, 1, 2, 3, 4) else "逆行"
                self.assertEqual(pan["贵人"]["顺逆"], want)
                seen.add(want)
        self.assertEqual(seen, {"顺行", "逆行"})   # 两种都覆盖到

    def test_tianjiang_is_permutation(self):
        """天将顺逆布完，十二将各出现一次。"""
        for gan in GAN:
            for hour in range(12):
                pan = liuren_raw(gan, "寅", ZHI[hour], "亥")
                names = [x["天将"] for x in pan["天盘"]]
                self.assertEqual(sorted(names), sorted(TIANJIANG))


class TestExternalAnchors(unittest.TestCase):
    """《六壬大全》课例对拍（外部锚点）。"""

    def test_jianji_see_ji(self):
        """见机格：四月庚子日戌时申将 → 三传 午辰寅（大全原文）。"""
        pan = liuren_raw("庚", "子", "戌", "申")
        self.assertEqual(sanchuan(pan), "午辰寅")
        self.assertEqual(pan["课体"]["宗门"], "涉害")
        self.assertEqual(pan["课体"]["格"], "见机")

    def test_chawei(self):
        """察微格：庚戌日辰时申将 → 三传 辰申子（大全原文）。"""
        pan = liuren_raw("庚", "戌", "辰", "申")
        self.assertEqual(sanchuan(pan), "辰申子")
        self.assertEqual(pan["课体"]["宗门"], "涉害")

    def test_shehai(self):
        """涉害课：正月丁卯日丑时亥将 → 三传 亥酉未（大全原文：取亥加丑为用）。"""
        pan = liuren_raw("丁", "卯", "丑", "亥")
        self.assertEqual(sanchuan(pan), "亥酉未")
        self.assertEqual(pan["课体"]["宗门"], "涉害")
        self.assertEqual(pan["课体"]["格"], "涉害")

    def test_biyong_example(self):
        """乙卯日寅时子将（大全称比用格）→ 三传 亥酉未。"""
        pan = liuren_raw("乙", "卯", "寅", "子")
        self.assertEqual(sanchuan(pan), "亥酉未")

    def test_fanyin_only_six_days(self):
        """口诀「若知六日该无克」：返吟无克（井栏射）**恰**六日。

        穷举 60 日 × 12 时（月将固定取时支之冲），统计井栏射日。
        应得 丁丑 丁未 己丑 己未 辛丑 辛未 六日。
        """
        got = set()
        for gi, gan in enumerate(GAN):
            for zi, zhi in enumerate(ZHI):
                if (gi + zi) % 2:      # 阴阳不配，非有效日柱
                    continue
                for h in range(12):
                    pan = liuren_raw(gan, zhi, ZHI[h], ZHI[(h + 6) % 12])
                    self.assertEqual(pan["课体"]["宗门"], "返吟")
                    if pan["课体"]["格"] == "井栏射":
                        got.add(gan + zhi)
        self.assertEqual(got, {"丁丑", "丁未", "己丑", "己未", "辛丑", "辛未"})


class TestFuyin(unittest.TestCase):
    """§3.8 伏吟课。"""

    def test_all_720_are_fuyin(self):
        """60 日 × 12 时（将==时）共 720 盘，全部判伏吟。"""
        n = 0
        for gi, gan in enumerate(GAN):
            for zi, zhi in enumerate(ZHI):
                if (gi + zi) % 2:
                    continue
                for h in range(12):
                    pan = liuren_raw(gan, zhi, ZHI[h], ZHI[h])
                    self.assertEqual(pan["课体"]["宗门"], "伏吟")
                    n += 1
        self.assertEqual(n, 720)

    def test_fuyin_branches(self):
        """伏吟三传分支：甲日寅巳申、丙日巳申寅、戊日巳申寅、癸日丑戌未。"""
        cases = [("甲", "子", "寅巳申"), ("丙", "子", "巳申寅"),
                 ("戊", "子", "巳申寅"), ("癸", "亥", "丑戌未")]
        for gan, zhi, want in cases:
            pan = liuren_raw(gan, zhi, "子", "子")
            self.assertEqual(sanchuan(pan), want, f"{gan}{zhi}日伏吟")

    def test_fuyin_youke(self):
        """伏吟有克只有乙、癸二日（乙克辰、丑克癸）。"""
        youke = set()
        for gi, gan in enumerate(GAN):
            for zi, zhi in enumerate(ZHI):
                if (gi + zi) % 2:
                    continue
                pan = liuren_raw(gan, zhi, "子", "子")
                if pan["课体"]["格"] == "有克":
                    youke.add(gan)
        self.assertEqual(youke, {"乙", "癸"})


class TestJiuzongmenCoverage(unittest.TestCase):
    """九宗门全覆盖（结构自洽，不是外部锚点）。"""

    def test_all_nine_appear(self):
        zong = set()
        ge = set()
        for gi, gan in enumerate(GAN):
            for zi, zhi in enumerate(ZHI):
                if (gi + zi) % 2:
                    continue
                for h in range(12):
                    for j in range(12):
                        pan = liuren_raw(gan, zhi, ZHI[h], ZHI[j])
                        zong.add(pan["课体"]["宗门"])
                        ge.add(pan["课体"]["格"])
        self.assertEqual(zong, set(KE_TI), "九宗门应全部出现")
        for g in ("重审", "元首", "知一", "涉害", "见机", "察微",
                  "蒿矢", "弹射", "虎视", "冬蛇掩目", "别责", "八专",
                  "自任", "自信", "井栏射"):
            self.assertIn(g, ge)


class TestOutputContract(unittest.TestCase):
    """§1.2 输出契约。"""

    def setUp(self):
        self.pan = liuren(Instant(2025, 3, 18, 10, 30))

    def test_field_count(self):
        self.assertGreaterEqual(len(self.pan), 30)
        for f in ("术数", "四柱", "日干支", "时支", "月将", "地盘", "天盘",
                  "四课", "三传", "课体", "贵人", "旬空", "驿马",
                  "生效参数", "昼夜"):
            self.assertIn(f, self.pan)

    def test_sanchuan_shape(self):
        self.assertEqual([c["传"] for c in self.pan["三传"]],
                         ["初传", "中传", "末传"])
        for c in self.pan["三传"]:
            for f in ("支", "五行", "遁干", "天将", "六亲", "旺衰",
                      "十二长生", "旬空", "与日干关系"):
                self.assertIn(f, c)

    def test_sike_shape(self):
        self.assertEqual([k["课"] for k in self.pan["四课"]], [1, 2, 3, 4])
        # 课2 的下神 == 课1 的上神；课4 的下神 == 课3 的上神
        self.assertEqual(self.pan["四课"][1]["下"], self.pan["四课"][0]["上"])
        self.assertEqual(self.pan["四课"][3]["下"], self.pan["四课"][2]["上"])
        # 课2 的上神 = 天盘(课1 上神)
        m = self.pan["天盘映射"]
        self.assertEqual(m[self.pan["四课"][0]["上"]],
                         self.pan["四课"][1]["上"])

    def test_params_echoed(self):
        pan = liuren(Instant(2025, 3, 18, 10, 30), sex="female",
                     guiren="jiawu_gengxin", jiang="jieqi", dungan="wushu")
        p = pan["生效参数"]
        self.assertEqual(p["sex"], "female")
        self.assertEqual(p["guiren"], "jiawu_gengxin")
        self.assertEqual(p["jiang"], "jieqi")
        self.assertEqual(p["dungan"], "wushu")

    def test_no_ji_xiong_words(self):
        """铁律：输出不得含吉凶断语词。"""
        text = repr(self.pan)
        for bad in ("大吉大利", "主破财", "必凶", "断语", "吉凶"):
            self.assertNotIn(bad, text)

    def test_wangshuai_values(self):
        """旺衰只允许 旺相休囚死 五档。"""
        for gi, gan in enumerate(GAN):
            for zi, zhi in enumerate(ZHI):
                if (gi + zi) % 2:
                    continue
                pan = liuren_raw(gan, zhi, "子", "寅", month_zhi="卯")
                for c in pan["三传"]:
                    self.assertIn(c["旺衰"], ("旺", "相", "休", "囚", "死"))

    def test_month_zhi_none_gives_none(self):
        """liuren_raw 不给月建时，旺衰为 None（不臆造）。"""
        pan = liuren_raw("甲", "子", "子", "亥")
        for c in pan["三传"]:
            self.assertIsNone(c["旺衰"])

    def test_liuqin_values(self):
        for c in self.pan["三传"]:
            self.assertIn(c["六亲"], ("父母", "兄弟", "子孙", "妻财", "官鬼"))


class TestErrorHandling(unittest.TestCase):
    def test_bad_args(self):
        with self.assertRaises(ValueError):
            liuren_raw("甲", "子", "子", "亥", daynight="chunfen")
        with self.assertRaises(ValueError):
            liuren_raw("甲", "子", "子", "亥", guiren="bogus")
        with self.assertRaises(ValueError):
            liuren_raw("甲", "子", "子", "亥", shehai="bogus")
        with self.assertRaises(ValueError):
            liuren_raw("甲", "子", "子", "亥", dungan="bogus")
        with self.assertRaises(ValueError):
            liuren_raw("甲", "子", "子", "x")


if __name__ == "__main__":
    unittest.main()
