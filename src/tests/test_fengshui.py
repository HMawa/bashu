#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星（风水九星）单元测试。

对应文档：``docs/09-玄空飞星.md``。
每条断言都可追溯到文档某一节或外部锚点（标注「锚点：」）。

运行：在 ``src`` 目录下 ``python -m unittest discover -s tests``
"""

import unittest

from wushu.core import PALACE_DIR, PALACE_GUA, ZHI, Instant, gz_index
from wushu import fengshui as F


class TestIndexAndRing(unittest.TestCase):
    """文档 §1 索引与取模：wrap9 / fix 的分工，洛书飞星宫序。"""

    def test_wrap9_never_yields_zero(self):
        # 星号用 wrap9：(9-1)%9+1 = 9，不会变成 0；0 也回绕成 9。
        self.assertEqual(F.wrap9(9), 9)
        self.assertEqual(F.wrap9(0), 9)
        self.assertEqual(F.wrap9(10), 1)
        self.assertEqual(F.wrap9(-1), 8)
        self.assertEqual([F.wrap9(i) for i in range(1, 10)], list(range(1, 10)))

    def test_fix_is_for_ring_subscript_only(self):
        # 下标用 fix：fix(9,9) == 0 是对的（RING 只有 9 个元素）。
        self.assertEqual(F.fix(9, 9), 0)
        self.assertEqual(F.ring_pal(0), 5)
        self.assertEqual(F.ring_pal(9), 5)
        self.assertEqual(F.ring_pal(-1), 4)

    def test_ring_is_luoshu_order(self):
        """锚点：洛书九宫 4 9 2 / 3 5 7 / 8 1 6，五黄入中时九星各归本位。"""
        self.assertEqual(len(F.RING), 9)
        self.assertEqual(sorted(F.RING), list(range(1, 10)))
        self.assertEqual(F.RING, (5, 6, 7, 8, 9, 1, 2, 3, 4))
        # 中宫在首，其后依次为 乾 兑 艮 离 坎 坤 震 巽
        self.assertEqual([PALACE_GUA[p] for p in F.RING],
                         ["中", "乾", "兑", "艮", "离", "坎", "坤", "震", "巽"])

    def test_opposite_is_luoshu_he_shi(self):
        self.assertEqual([F.OPPOSITE[p] for p in range(1, 10)],
                         [9, 8, 7, 6, 5, 4, 3, 2, 1])


class TestSanYuanJiuYun(unittest.TestCase):
    """文档 §2 三元九运：每元三运、每运 20 年、九运起止与运号公式。"""

    def test_table_matches_published_ranges(self):
        """锚点：《三元九运》条所载 1864–1883 … 2024–2043 九运起止表。"""
        expect = {
            1: (1864, 1883), 2: (1884, 1903), 3: (1904, 1923),
            4: (1924, 1943), 5: (1944, 1963), 6: (1964, 1983),
            7: (1984, 2003), 8: (2004, 2023), 9: (2024, 2043),
        }
        for yun, (a, b) in expect.items():
            row = F.SAN_YUAN_TABLE[yun - 1]
            self.assertEqual((row[0], row[2], row[3]), (yun, a, b))
            # 公式与表必须完全一致（起止两端各验一次）
            self.assertEqual(F.yun_of_year(a), yun)
            self.assertEqual(F.yun_of_year(b), yun)
            self.assertEqual(F.yun_years(a), (a, b))
            self.assertEqual(F.yun_years(b), (a, b))

    def test_yuan_assignment(self):
        """上元 1-3 运、中元 4-6 运、下元 7-9 运。"""
        for y in range(1864, 2044):
            self.assertEqual(F.yuan_of_year(y), (F.yun_of_year(y) - 1) // 3)
        self.assertEqual(F.yuan_name(2024), "下元")
        self.assertEqual(F.yuan_name(1864), "上元")
        self.assertEqual(F.yuan_name(1924), "中元")

    def test_formula_extends_outside_the_table(self):
        # 1844–1863 是上一正元的九运（推前 180 年），2044 起为下一正元一运。
        self.assertEqual(F.yun_of_year(1844), 9)
        self.assertEqual(F.yun_of_year(1863), 9)
        self.assertEqual(F.yun_of_year(2044), 1)
        self.assertEqual(F.yun_years(2044), (2044, 2063))

    def test_current_yun_comes_from_date_not_hardcoded(self):
        """当前运必须由日期经 ``jdn``/节气算得，不得硬编码。"""
        r = F.xuankong(Instant(2026, 11, 1, 12, 0))
        self.assertEqual(r["三元九运"]["运"], 9)
        self.assertEqual(r["三元九运"]["元"], "下元")
        self.assertEqual(r["三元九运"]["起止年"], (2024, 2043))
        r8 = F.xuankong(Instant(2010, 6, 1, 12, 0))
        self.assertEqual(r8["三元九运"]["运"], 8)
        # 立春换运：2024-02-03 仍属八运，2024-02-05 已入九运
        self.assertEqual(F.xuankong(Instant(2024, 2, 3, 12, 0))["三元九运"]["运"], 8)
        self.assertEqual(F.xuankong(Instant(2024, 2, 5, 12, 0))["三元九运"]["运"], 9)


class TestShan24(unittest.TestCase):
    """文档 §3 二十四山全表：度数、所属卦、三元龙、阴阳。"""

    def test_degrees(self):
        """锚点：docs/00 §11.1 二十四山（子山正中 0°，每山 15°，顺时针递增）。"""
        self.assertEqual(len(F.SHAN24), 24)
        self.assertEqual(len(set(F.SHAN24)), 24)
        self.assertEqual(F.SHAN_DEG["子"], 0.0)
        self.assertEqual(F.SHAN_DEG["癸"], 15.0)
        self.assertEqual(F.SHAN_DEG["丑"], 30.0)
        self.assertEqual(F.SHAN_DEG["艮"], 45.0)
        self.assertEqual(F.SHAN_DEG["午"], 180.0)
        self.assertEqual(F.SHAN_DEG["乾"], 315.0)
        self.assertEqual(F.SHAN_DEG["壬"], 345.0)
        for i, s in enumerate(F.SHAN24):
            self.assertEqual(F.SHAN_DEG[s], i * 15.0)

    def test_gong_membership(self):
        """每卦三山，山序恒为「地元龙 → 天元龙 → 人元龙」。"""
        expect = {
            1: ("壬", "子", "癸"), 8: ("丑", "艮", "寅"), 3: ("甲", "卯", "乙"),
            4: ("辰", "巽", "巳"), 9: ("丙", "午", "丁"), 2: ("未", "坤", "申"),
            7: ("庚", "酉", "辛"), 6: ("戌", "乾", "亥"),
        }
        self.assertEqual(F.GONG_SHAN, expect)
        for g, shans in expect.items():
            for s in shans:
                self.assertEqual(F.GONG_OF_SHAN[s], g)
                self.assertEqual(F.gong_of_deg(F.SHAN_DEG[s]), g)
                self.assertEqual(F.shan_of_deg(F.SHAN_DEG[s]), s)
        # 中宫无山
        self.assertNotIn(5, F.GONG_SHAN)

    def test_yuan_long_yinyang_table(self):
        """锚点：《三元九运》「二十四山地天人元龙阴阳属性」原文四行表。

        地元龙 阳=甲庚壬丙 阴=辰戌丑未
        天元龙 阳=乾坤艮巽 阴=子午卯酉
        人元龙 阳=寅申巳亥 阴=癸丁乙辛
        """
        table = {
            ("地", "阳"): set("甲庚壬丙"), ("地", "阴"): set("辰戌丑未"),
            ("天", "阳"): set("乾坤艮巽"), ("天", "阴"): set("子午卯酉"),
            ("人", "阳"): set("寅申巳亥"), ("人", "阴"): set("癸丁乙辛"),
        }
        for (yuan, yy), shans in table.items():
            got = {s for s in F.SHAN24
                   if F.YUAN_OF_SHAN[s] == yuan and F.YY_OF_SHAN[s] == yy}
            self.assertEqual(got, shans, "%s元%s" % (yuan, yy))
        self.assertEqual(sum(1 for s in F.SHAN24 if F.YY_OF_SHAN[s] == "阳"), 12)

    def test_derived_rule_cross_check(self):
        """独立判据交叉校验：天元/人元龙「四隅卦则阳」，地元龙恰好相反。"""
        for s in F.SHAN24:
            g = F.GONG_OF_SHAN[s]
            siyu = g in F.SI_ZHU_GUA
            yuan = F.YUAN_OF_SHAN[s]
            expect = "阳" if (siyu != (yuan == "地")) else "阴"
            self.assertEqual(F.YY_OF_SHAN[s], expect, s)

    def test_xiang_is_opposite_and_same_yuan(self):
        for s in F.SHAN24:
            x = F.xiang_of_shan(s)
            self.assertEqual(F.SHAN_DEG[x], (F.SHAN_DEG[s] + 180.0) % 360.0)
            self.assertEqual(F.YUAN_OF_SHAN[x], F.YUAN_OF_SHAN[s])

    def test_jianxiang_and_kongwang(self):
        """每山 15°：中心 9° 下卦、两侧各 3° 兼向；压山界小空亡、压卦界大空亡。"""
        self.assertEqual(F.jian_xiang_of_deg(0.0), "下卦")
        self.assertEqual(F.jian_xiang_of_deg(4.0), "下卦")
        self.assertEqual(F.jian_xiang_of_deg(6.0), "兼向")
        self.assertEqual(F.jian_xiang_of_deg(7.5), "空亡")
        self.assertIsNone(F.kong_wang_of_deg(0.0))
        self.assertEqual(F.kong_wang_of_deg(7.5), "小空亡")
        self.assertEqual(F.kong_wang_of_deg(22.5), "大空亡")
        self.assertEqual(F.kong_wang_of_deg(67.5), "大空亡")

    def test_tigua_table_covers_all_24(self):
        """锚点：兼向挨星替卦诀，替星只出 1/2/6/7/9。"""
        self.assertEqual(sorted(F.TI_GUA), sorted(F.SHAN24))
        self.assertEqual(set(F.TI_GUA.values()), {1, 2, 6, 7, 9})
        groups = {}
        for s, v in F.TI_GUA.items():
            groups.setdefault(v, set()).add(s)
        self.assertEqual(groups[1], set("子癸甲申"))
        self.assertEqual(groups[2], set("坤壬乙卯未"))
        self.assertEqual(groups[6], set("戌乾亥辰巽巳"))
        self.assertEqual(groups[7], set("丙艮辛酉丑"))
        self.assertEqual(groups[9], set("寅午庚丁"))


class TestFei(unittest.TestCase):
    """文档 §4 飞星核心：入中 + 顺逆飞 + 置换互逆。"""

    def test_five_in_center_is_luoshu_identity(self):
        """五黄入中 → 各宫星号即本宫洛书数（九星各归本位）。"""
        pan = F.fei(5, True)
        self.assertEqual(pan, {p: p for p in range(1, 10)})

    def test_feipos_inverts_fei(self):
        for c in range(1, 10):
            for fwd in (True, False):
                pan = F.fei(c, fwd)          # {宫: 星}
                for pal, star in pan.items():
                    self.assertEqual(F.fei_pos(c, fwd, star), pal)

    def test_shun_ni_are_mirror(self):
        for c in range(1, 10):
            a = F.fei(c, True)
            b = F.fei(c, False)
            # 逆飞把顺飞的星号镜像：同宫两星之和恒为 wrap9(2c)
            for p in range(1, 10):
                self.assertEqual(F.wrap9(a[p] + b[p]), F.wrap9(2 * c))

    def test_yun_pan_ba_yun(self):
        """八运运盘（当运星八白入中顺飞）——锚点：通行八运盘。"""
        pan = F.yun_pan(8)
        self.assertEqual(F.format_pan(pan), "7 3 5\n6 8 1\n2 4 9")
        self.assertEqual(pan[5], 8)
        self.assertEqual(pan[6], 9)

    def test_yun_pan_jiu_yun(self):
        pan = F.yun_pan(9)
        self.assertEqual(F.format_pan(pan), "8 4 6\n7 9 2\n3 5 1")
        self.assertEqual(pan[5], 9)


class TestShanXiangPan(unittest.TestCase):
    """文档 §5 山盘 / 向盘：入中取法与元龙阴阳定顺逆。"""

    def test_ba_yun_qian_shan_xun_xiang(self):
        """八运乾山巽向：山星九紫入中逆飞、向星七赤入中逆飞，双八到山到向。"""
        spr = F.shan_xiang_pan(8, "乾", "巽")
        self.assertEqual((spr["山星入中"], spr["山星顺逆"]), (9, "逆"))
        self.assertEqual((spr["向星入中"], spr["向星顺逆"]), (7, "逆"))
        self.assertEqual(F.format_pan(spr["山盘"]), "1 5 3\n2 9 7\n6 4 8")
        self.assertEqual(F.format_pan(spr["向盘"]), "8 3 1\n9 7 5\n4 2 6")
        self.assertEqual(spr["山盘"][6], 8)   # 山星八白到乾（坐山）
        self.assertEqual(spr["向盘"][4], 8)   # 向星八白到巽（向首）

    def test_ba_yun_zi_shan_wu_xiang(self):
        """八运子山午向：子/午皆天元龙属阴；山星四绿顺、向星三碧逆。"""
        spr = F.shan_xiang_pan(8, "子", "午")
        self.assertEqual((spr["山星入中"], spr["山星顺逆"]), (4, "顺"))
        self.assertEqual((spr["向星入中"], spr["向星顺逆"]), (3, "逆"))
        self.assertEqual(F.format_pan(spr["山盘"]), "3 8 1\n2 4 6\n7 9 5")
        self.assertEqual(F.format_pan(spr["向盘"]), "4 8 6\n5 3 1\n9 7 2")

    def test_ba_yun_chou_shan_wei_xiang_wu_huang_jigong(self):
        """八运丑山未向：向星五黄入中，须寄坤/艮判阴阳；两种寄宫结果恒等。"""
        spr8 = F.shan_xiang_pan(8, "丑", "未", jigong=8)
        spr2 = F.shan_xiang_pan(8, "丑", "未", jigong=2)
        self.assertEqual(spr8["向星入中"], 5)
        self.assertEqual(spr8["向盘"], spr2["向盘"])   # 寄坤寄艮顺逆恒等
        self.assertEqual(spr8["山盘"], spr2["山盘"])
        self.assertEqual(F.format_pan(spr8["山盘"]), "3 7 5\n4 2 9\n8 6 1")
        self.assertEqual(F.format_pan(spr8["向盘"]), "6 1 8\n7 5 3\n2 9 4")

    def test_ji_gong_invariant(self):
        """坤宫与艮宫同元龙之山阴阳相同 —— 寄宫选择的真正理由。"""
        for yuan in F.YUAN3:
            self.assertEqual(F.YY_OF_SHAN[F.GONG_SHAN_BY_YUAN[2][yuan]],
                             F.YY_OF_SHAN[F.GONG_SHAN_BY_YUAN[8][yuan]], yuan)

    def test_shan_xiang_pan_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            F.shan_xiang_pan(8, "甲甲", "午")
        with self.assertRaises(ValueError):
            F.shan_xiang_pan(8, "子", "午午")

    def test_tigua_mode_differs_only_when_ti_star_differs(self):
        # 八运乾山巽向：乾替 6、巽替 6，与运星 9/7 均不同 → 盘不同
        a = F.shan_xiang_pan(8, "乾", "巽", mode="xiagua")
        b = F.shan_xiang_pan(8, "乾", "巽", mode="tigua")
        self.assertEqual((b["山星入中"], b["向星入中"]), (6, 6))
        self.assertNotEqual(a["山盘"], b["山盘"])


class TestNianYue(unittest.TestCase):
    """文档 §6 年星 / 月星：起例原文与闭式公式。"""

    def test_nian_star_anchors(self):
        """锚点：《五要奇書·年家白星起例》「上元甲子起一白，中元四綠，下元七赤，逆尋年分」。"""
        self.assertEqual(F.nian_star(1864), 1)   # 上元甲子
        self.assertEqual(F.nian_star(1924), 4)   # 中元甲子
        self.assertEqual(F.nian_star(1984), 7)   # 下元甲子
        self.assertEqual(F.nian_star(2044), 1)   # 下一正元上元甲子
        self.assertEqual(F.nian_star(2000), 9)
        self.assertEqual(F.nian_star(2024), 3)
        self.assertEqual(F.nian_star(2025), 2)
        self.assertEqual(F.nian_star(2026), 1)
        # 逐年逆退一位
        for y in range(1984, 2024):
            self.assertEqual(F.nian_star(y + 1), F.wrap9(F.nian_star(y) - 1))

    def test_nian_pan_2024(self):
        """2024 甲辰年三碧入中，五黄落兑（西）。"""
        pan = F.nian_pan(2024)
        self.assertEqual(pan[5], 3)
        self.assertEqual(F.wu_huang_gong(pan), 7)
        self.assertEqual(F.format_pan(pan), "2 7 9\n1 3 5\n6 8 4")

    def test_yue_star_zheng_yue_anchors(self):
        """锚点：《五要奇書·月家白星起例》「子午卯酉年正月起八白，辰戌丑未年正月起
        五黃，寅申巳亥年正月起二黑」。"""
        zhi_idx = {z: i for i, z in enumerate(ZHI)}
        self.assertEqual(F.yue_star(zhi_idx["子"], 1), 8)
        self.assertEqual(F.yue_star(zhi_idx["午"], 1), 8)
        self.assertEqual(F.yue_star(zhi_idx["卯"], 1), 8)
        self.assertEqual(F.yue_star(zhi_idx["酉"], 1), 8)
        self.assertEqual(F.yue_star(zhi_idx["辰"], 1), 5)
        self.assertEqual(F.yue_star(zhi_idx["戌"], 1), 5)
        self.assertEqual(F.yue_star(zhi_idx["丑"], 1), 5)
        self.assertEqual(F.yue_star(zhi_idx["未"], 1), 5)
        self.assertEqual(F.yue_star(zhi_idx["寅"], 1), 2)
        self.assertEqual(F.yue_star(zhi_idx["申"], 1), 2)
        self.assertEqual(F.yue_star(zhi_idx["巳"], 1), 2)
        self.assertEqual(F.yue_star(zhi_idx["亥"], 1), 2)

    def test_yue_star_kou_jue_si_meng(self):
        """锚点：《月家白星起例》「四孟巽宫四仲兑」「每月過一宮」：
        寅申巳亥年 正月一白在巽、二黑在中、三碧在乾；二月一白在中；三月一白在乾。
        """
        yin = ZHI.index("寅")
        p1 = F.yue_pan(yin, 1)
        self.assertEqual((p1[4], p1[5], p1[6]), (1, 2, 3))
        self.assertEqual(F.yue_pan(yin, 2)[5], 1)
        self.assertEqual(F.yue_pan(yin, 3)[6], 1)
        # 四仲之年（子午卯酉）正月一白在兑
        self.assertEqual(F.yue_pan(ZHI.index("子"), 1)[7], 1)

    def test_yue_star_monthly_backstep(self):
        for z in range(12):
            for m in range(1, 12):
                self.assertEqual(F.yue_star(z, m + 1), F.wrap9(F.yue_star(z, m) - 1))


class TestRiShi(unittest.TestCase):
    """文档 §7 日星 / 时星：六节气分三元与二至分局。"""

    def test_ri_star_segments(self):
        """锚点：《五要奇書·日家白星起例》六节气分上中下元，
        冬至/雨水/谷雨甲子起 1/7/4（顺），夏至/处暑/霜降甲子起 9/3/6（逆）。"""
        cases = [
            (271.0, 1, "顺"),   # 冬至后
            (335.0, 7, "顺"),   # 雨水后
            (45.0, 4, "顺"),    # 谷雨后
            (100.0, 9, "逆"),   # 夏至后
            (160.0, 3, "逆"),   # 处暑后
            (215.0, 6, "逆"),   # 霜降后
        ]
        for lon, start, fwd in cases:
            st = F.ri_star(0, lon)
            self.assertEqual(st["起星"], start, lon)
            self.assertEqual(st["顺逆"], fwd, lon)
            self.assertEqual(st["入中"], start, lon)  # 甲子日为段内第 0 日

    def test_ri_star_advances_one_per_day(self):
        # 段内逐日：顺则 +1、逆则 −1（甲子→乙丑）
        self.assertEqual(F.ri_star(1, 271.0)["入中"], 2)
        self.assertEqual(F.ri_star(1, 100.0)["入中"], 8)

    def test_ri_star_single_mode(self):
        """单一起点流派：冬至后甲子起一白顺、夏至后甲子起九紫逆。"""
        self.assertEqual(F.ri_star(0, 300.0, "single")["入中"], 1)
        self.assertEqual(F.ri_star(0, 30.0, "single")["入中"], 1)
        self.assertEqual(F.ri_star(0, 120.0, "single")["入中"], 9)
        self.assertEqual(F.ri_star(0, 240.0, "single")["入中"], 9)

    def test_shi_star_dongzhi_groups(self):
        """锚点：《五要奇書·時家白星起例》冬至后三组日支各起 1/7/4，子时起、顺行。"""
        z = {g: i for i, g in enumerate(ZHI)}
        for day_zhi, start in (("子", 1), ("卯", 1), ("酉", 1),
                               ("辰", 7), ("戌", 7), ("丑", 7), ("未", 7),
                               ("寅", 4), ("申", 4), ("巳", 4), ("亥", 4)):
            st = F.shi_star(z[day_zhi], z["子"], 300.0)   # 冬至后（阳局）
            self.assertEqual(st["起星"], start, day_zhi)
            self.assertEqual(st["顺逆"], "顺", day_zhi)
            self.assertEqual(st["入中"], start, day_zhi)
            # 丑时 = 顺行一位
            self.assertEqual(F.shi_star(z[day_zhi], z["丑"], 300.0)["入中"],
                             F.wrap9(start + 1), day_zhi)

    def test_shi_star_xiazhi_groups(self):
        """夏至后三组日支各起 9/3/6，子时起、逆行。"""
        z = {g: i for i, g in enumerate(ZHI)}
        for day_zhi, start in (("子", 9), ("卯", 9), ("酉", 9),
                               ("辰", 3), ("戌", 3), ("丑", 3), ("未", 3),
                               ("寅", 6), ("申", 6), ("巳", 6), ("亥", 6)):
            st = F.shi_star(z[day_zhi], z["子"], 120.0)   # 夏至后（阴局）
            self.assertEqual(st["起星"], start, day_zhi)
            self.assertEqual(st["顺逆"], "逆", day_zhi)
            self.assertEqual(F.shi_star(z[day_zhi], z["丑"], 120.0)["入中"],
                             F.wrap9(start - 1), day_zhi)

    def test_shi_star_erzhi_boundary(self):
        # 黄经 270°(冬至) 起为阳局，90°(夏至) 起为阴局
        self.assertIn("冬至", F.shi_star(0, 0, 270.0)["局"])
        self.assertIn("夏至", F.shi_star(0, 0, 90.0)["局"])
        self.assertIn("冬至", F.shi_star(0, 0, 359.0)["局"])
        self.assertIn("夏至", F.shi_star(0, 0, 180.0)["局"])


class TestDirectionSha(unittest.TestCase):
    """文档 §8 五黄 / 三煞 / 太岁 / 岁破：只给方位算法。"""

    def test_san_sha_four_groups(self):
        """锚点：三合局冲会方——申子辰煞南、巳酉丑煞东、寅午戌煞北、亥卯未煞西。"""
        expect = {
            "申": ("南（巳午未）", ("巳", "午", "未")),
            "子": ("南（巳午未）", ("巳", "午", "未")),
            "辰": ("南（巳午未）", ("巳", "午", "未")),
            "巳": ("东（寅卯辰）", ("寅", "卯", "辰")),
            "酉": ("东（寅卯辰）", ("寅", "卯", "辰")),
            "丑": ("东（寅卯辰）", ("寅", "卯", "辰")),
            "寅": ("北（亥子丑）", ("亥", "子", "丑")),
            "午": ("北（亥子丑）", ("亥", "子", "丑")),
            "戌": ("北（亥子丑）", ("亥", "子", "丑")),
            "亥": ("西（申酉戌）", ("申", "酉", "戌")),
            "卯": ("西（申酉戌）", ("申", "酉", "戌")),
            "未": ("西（申酉戌）", ("申", "酉", "戌")),
        }
        for zhi, (direc, shans) in expect.items():
            got = F.san_sha(ZHI.index(zhi))
            self.assertEqual(got["方位"], direc, zhi)
            self.assertEqual(got["三山"], shans, zhi)

    def test_tai_sui_and_sui_po(self):
        """太岁在年支方，岁破在对宫（洛书合十对宫）。"""
        for i, zhi in enumerate(ZHI):
            ts = F.tai_sui(i)
            self.assertEqual(ts["太岁"]["支"], zhi)
            self.assertEqual(ts["太岁"]["中心度"], i * 30.0)
            self.assertEqual(ts["岁破"]["宫"], F.OPPOSITE[ts["太岁"]["宫"]])
            self.assertEqual(ts["岁破"]["支"], ZHI[(i + 6) % 12])
        # 子年：太岁坎、岁破离；午年反之
        self.assertEqual(F.tai_sui(ZHI.index("子"))["太岁"]["卦"], "坎")
        self.assertEqual(F.tai_sui(ZHI.index("子"))["岁破"]["卦"], "离")
        self.assertEqual(F.tai_sui(ZHI.index("午"))["太岁"]["卦"], "离")
        self.assertEqual(F.tai_sui(ZHI.index("午"))["岁破"]["卦"], "坎")

    def test_wu_huang_gong(self):
        for c in range(1, 10):
            self.assertEqual(F.fei(c, True)[F.wu_huang_gong(F.fei(c, True))], 5)


class TestXuankongEntry(unittest.TestCase):
    """文档 §9 完整演算示例：入口 ``xuankong`` 的输出与口径开关。"""

    def test_example1_ba_yun_qian_xun(self):
        r = F.xuankong(Instant(2026, 11, 1, 17, 48), "乾", "巽", yun=8)
        z = r["宅盘"]
        self.assertEqual((z["坐山"], z["向首"]), ("乾", "巽"))
        self.assertEqual((z["坐山元龙"], z["坐山阴阳"]), ("天元龙", "阳"))
        self.assertEqual(F.format_pan(z["运盘"]), "7 3 5\n6 8 1\n2 4 9")
        self.assertEqual(F.format_pan(z["山盘"]), "1 5 3\n2 9 7\n6 4 8")
        self.assertEqual(F.format_pan(z["向盘"]), "8 3 1\n9 7 5\n4 2 6")
        self.assertEqual((z["结构"]["山星到山"], z["结构"]["向星到向"]), (8, 8))
        # 九宫表三盘俱全
        self.assertEqual(len(z["九宫"]), 9)
        self.assertEqual([row["宫"] for row in z["九宫"]], list(range(1, 10)))
        for row in z["九宫"]:
            self.assertEqual((row["卦"], row["方位"]),
                             (PALACE_GUA[row["宫"]], PALACE_DIR[row["宫"]]))

    def test_example2_ba_yun_zi_wu(self):
        r = F.xuankong(Instant(2026, 11, 1, 17, 48), "子", "午", yun=8)
        z = r["宅盘"]
        self.assertEqual(z["山星入中"], 4)
        self.assertEqual(z["向星入中"], 3)
        self.assertTrue(z["结构"]["山星=向星于向宫"])   # 双八到向
        self.assertEqual(z["九宫"][8]["山星"], 8)       # 离宫（向首）山星

    def test_example3_ba_yun_chou_wei(self):
        r = F.xuankong(Instant(2026, 11, 1, 17, 48), "丑", "未", yun=8)
        z = r["宅盘"]
        self.assertEqual(z["向星入中"], 5)
        self.assertEqual((z["结构"]["山星到山"], z["结构"]["向星到向"]), (8, 8))
        self.assertTrue(z["结构"]["五黄于向宫"])

    def test_example4_jiu_yun_qian_xun(self):
        r = F.xuankong(Instant(2026, 11, 1, 17, 48), "乾", "巽", yun=9)
        z = r["宅盘"]
        self.assertEqual(F.format_pan(z["运盘"]), "8 4 6\n7 9 2\n3 5 1")
        self.assertEqual(F.format_pan(z["山盘"]), "2 6 4\n3 1 8\n7 5 9")
        self.assertEqual(F.format_pan(z["向盘"]), "7 3 5\n6 8 1\n2 4 9")
        self.assertTrue(z["结构"]["山星=向星于山宫"])   # 双九到山

    def test_example5_time_chart(self):
        r = F.xuankong(Instant(2026, 11, 1, 17, 48))
        self.assertNotIn("宅盘", r)
        self.assertEqual(r["年干支"], "丙午")
        self.assertEqual(r["月干支"], "戊戌")
        self.assertEqual(r["日干支"], "己卯")
        self.assertEqual(r["时干支"], "癸酉")
        tf = r["时间飞星"]
        self.assertEqual(tf["年"]["入中"], 1)
        self.assertEqual(tf["月"]["月序"], 9)
        self.assertEqual(tf["月"]["入中"], 9)
        self.assertEqual(tf["日"]["入中"], 9)
        self.assertEqual(tf["时"]["入中"], 9)
        self.assertEqual(r["方位煞"]["三煞"]["方位"], "北（亥子丑）")  # 午年寅午戌
        self.assertEqual(r["方位煞"]["太岁"]["卦"], "离")
        self.assertEqual(r["方位煞"]["岁破"]["卦"], "坎")

    def test_example6_time_chart(self):
        r = F.xuankong(Instant(2024, 2, 10, 9, 30))
        self.assertEqual(r["年干支"], "甲辰")
        tf = r["时间飞星"]
        self.assertEqual(tf["年"]["入中"], 3)
        self.assertEqual(tf["月"]["月序"], 1)     # 农历正月初一，亦寅月
        self.assertEqual(tf["月"]["入中"], 5)
        self.assertEqual(tf["日"]["入中"], 5)
        self.assertEqual(tf["时"]["入中"], 3)
        self.assertEqual(r["方位煞"]["三煞"]["方位"], "南（巳午未）")  # 辰年申子辰

    def test_year_divide_switch(self):
        """流派：年星换年用立春 or 正月初一。2024-02-06 立于两口径之间。"""
        lichun = F.xuankong(Instant(2024, 2, 6, 12, 0), year_divide="lichun")
        lunar = F.xuankong(Instant(2024, 2, 6, 12, 0), year_divide="lunar")
        self.assertEqual(lichun["年干支"], "甲辰")
        self.assertEqual(lunar["年干支"], "癸卯")
        self.assertEqual(lichun["时间飞星"]["年"]["入中"], 3)
        self.assertEqual(lunar["时间飞星"]["年"]["入中"], 4)

    def test_month_mode_switch(self):
        """流派：月星月序按节气月 or 农历月。2024-02-06 立春已过但未到正月初一。"""
        jie = F.xuankong(Instant(2024, 2, 6, 12, 0), month_mode="jie")
        lun = F.xuankong(Instant(2024, 2, 6, 12, 0), month_mode="lunar")
        self.assertEqual(jie["时间飞星"]["月"]["月序"], 1)
        self.assertEqual(lun["时间飞星"]["月"]["月序"], 12)

    def test_day_mode_switch(self):
        r_a = F.xuankong(Instant(2026, 11, 1, 17, 48), day_mode="sanyuan")
        r_b = F.xuankong(Instant(2026, 11, 1, 17, 48), day_mode="single")
        self.assertTrue(r_a["时间飞星"]["日"]["段"].startswith("霜降"))
        self.assertEqual(r_b["时间飞星"]["日"]["段"], "夏至–冬至")

    def test_shan_by_degree(self):
        """坐向也可用罗盘度数给出；缺省向首由坐山 +180° 导出。"""
        a = F.xuankong(Instant(2026, 11, 1, 12, 0), 315.0, yun=8)
        b = F.xuankong(Instant(2026, 11, 1, 12, 0), "乾", "巽", yun=8)
        self.assertEqual(a["宅盘"]["坐山"], "乾")
        self.assertEqual(a["宅盘"]["向首"], "巽")
        self.assertEqual(a["宅盘"]["山盘"], b["宅盘"]["山盘"])
        self.assertEqual(a["宅盘"]["向盘"], b["宅盘"]["向盘"])

    def test_yun_out_of_range(self):
        with self.assertRaises(ValueError):
            F.xuankong(Instant(2026, 11, 1, 12, 0), yun=0)
        with self.assertRaises(ValueError):
            F.xuankong(Instant(2026, 11, 1, 12, 0), yun=10)

    def test_no_judgement_keys(self):
        """铁律：输出中不得出现吉凶断语式的键名/值。"""
        r = F.xuankong(Instant(2026, 11, 1, 17, 48), "乾", "巽", yun=8)
        text = repr(r)
        for bad in ("旺丁", "旺财", "大凶", "吉宅", "发福", "破财"):
            self.assertNotIn(bad, text)

    def test_gz_of_year_matches_anchor(self):
        # 锚点：docs/00 §5.3 年柱 (y-4)%60；2024 甲辰、2026 丙午
        self.assertEqual(gz_index("甲", "辰"), (2024 - 4) % 60)
        r = F.xuankong(Instant(2026, 11, 1, 12, 0))
        self.assertEqual(r["年干支"], "丙午")
        self.assertEqual(r["年支"], "午")


if __name__ == "__main__":
    unittest.main(verbosity=2)
