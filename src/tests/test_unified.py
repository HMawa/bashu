"""回归测试：把 docs/ 里已经人工核过的示例固化为断言。

运行（在 ``src`` 目录下）::

    python -m unittest discover -s tests -v

设计原则：**每条断言都必须能追溯到 docs 的某一节或某个外部锚点**，
避免"自己实现、自己断言、自己通过"的空转测试。
"""
from __future__ import annotations

import unittest

from wushu.arts import (
    QIMEN_TERMS as QIMEN_TERM_NAMES,
    TIANFU_OFF, ZIWEI_OFF, bazi, liuyao, meihua_numbers, meihua_time, qimen,
    ziwei, ziwei_index,
)
from wushu.core import (
    GUA64, Instant, ZHI, fix, gz_str, jdn, liuqin, lunar_from_jdn, najia_lines,
    shi_ying, ymd_from_jdn,
)

# ------------------------------------------------------------------ L0 历法
class TestCoreCalendar(unittest.TestCase):
    """对应 docs/00-历法与干支基础.md §5–§8 的锚点。"""

    def test_jdn_roundtrip(self):
        for ymd in [(2000, 1, 1), (1949, 10, 1), (2024, 12, 21),
                    (1582, 10, 15), (2026, 11, 1), (1900, 3, 1)]:
            self.assertEqual(ymd_from_jdn(jdn(*ymd)), ymd)

    def test_jdn_value(self):
        self.assertEqual(jdn(2000, 1, 1), 2451545)

    def test_day_pillar_anchors(self):
        """两个互相独立的外部锚点：单锚点无法发现循环位移。"""
        self.assertEqual(gz_str(Instant(2000, 1, 1).day_gz), "戊午")
        self.assertEqual(gz_str(Instant(1949, 10, 1).day_gz), "甲子")
        self.assertEqual(gz_str(Instant(2000, 1, 7).day_gz), "甲子")

    def test_spring_festival_anchors(self):
        for y, m, d in [(2024, 2, 10), (2025, 1, 29), (2026, 2, 17),
                        (2023, 1, 22), (2000, 2, 5)]:
            lun = lunar_from_jdn(jdn(y, m, d))
            self.assertEqual((lun.month, lun.day, lun.is_leap), (1, 1, False),
                             f"{y}-{m}-{d} 应为正月初一，实际 {lun.text}")

    def test_leap_month_2025(self):
        """2025 有闰六月（docs/00 §7）：2025-08-01 应为闰六月初八。"""
        lun = lunar_from_jdn(jdn(2025, 8, 1))
        self.assertTrue(lun.is_leap, f"应为闰月，实际 {lun.text}")
        self.assertEqual(lun.month, 6)

    def test_pillars_2026(self):
        inst = Instant(2026, 11, 1, 16, 27, lon=116.4)
        self.assertEqual(inst.pillars(), {"年柱": "丙午", "月柱": "戊戌",
                                          "日柱": "己卯", "时柱": "壬申"})

    def test_xun_kong_two_conventions(self):
        """日旬空与时旬空是两种口径，必须分别可取。"""
        inst = Instant(2026, 11, 1, 16, 27)
        self.assertEqual(inst.day_xun_kong(), ("申", "酉"))
        self.assertEqual(inst.hour_xun_kong(), ("戌", "亥"))


# ------------------------------------------------------------------ 奇门
class TestQimenDocs(unittest.TestCase):
    """对应 docs/05-奇门遁甲.md §5 五个示例（含一处已修正的抄录错误）。"""

    CASES = [
        # 时刻, 局数, 值符星, 值符宫, 值使门, 值使落宫, 马宫
        ((2025, 5, 10, 16, 0), "阳遁4局", "天辅", 8, "杜门", 3, 8),
        ((2025, 11, 20, 15, 0), "阴遁3局", "天柱", 1, "惊门", 1, 8),
        ((2025, 1, 5, 0, 30), "阳遁4局", "天辅", 4, "杜门", 4, 8),
        ((2025, 10, 15, 20, 0), "阴遁9局", "天禽", 7, "死门", 2, 2),
        ((2002, 4, 7, 8, 0), "阳遁7局", "天任", 9, "生门", 2, 8),
    ]

    def test_examples(self):
        for ymdhm, ju, star, zf_pal, gate, zs_pal, ma in self.CASES:
            with self.subTest(t=ymdhm):
                q = qimen(Instant(*ymdhm))
                self.assertEqual(q["局"], ju)
                self.assertEqual(q["值符星"], star)
                self.assertEqual(q["值符宫"], zf_pal)
                self.assertEqual(q["值使门"], gate)
                self.assertEqual(q["值使落宫"], zs_pal)
                self.assertEqual(q["驿马宫"], ma)

    def test_example5b_forced_ju(self):
        """2002-04-07 08:00 置闰法 = 阳遁 6 局（外部逐宫一致的硬基准）。"""
        q = qimen(Instant(2002, 4, 7, 8, 0), force_ju=6)
        self.assertEqual(q["局"], "阳遁6局")
        self.assertEqual((q["值符星"], q["值符宫"], q["值使门"], q["值使落宫"]),
                         ("天柱", 8, "惊门", 4))
        cells = {c["宫"]: c for c in q["九宫"]}
        self.assertEqual(cells[1]["天盘干"], ("癸", "乙"))   # 坎1 天盘「癸+乙」
        self.assertEqual(cells[8]["八门"], "景门")
        self.assertEqual(cells[4]["八门"], "惊门")

    def test_example4_gods(self):
        """例 4 曾把坤2/乾6 的八神写反；此处固定正确值。"""
        cells = {c["宫"]: c for c in qimen(Instant(2025, 10, 15, 20, 0))["九宫"]}
        self.assertEqual(cells[2]["八神"], "螣蛇")
        self.assertEqual(cells[6]["八神"], "九天")
        self.assertEqual(cells[7]["八神"], "值符")

    def test_reverse_kong_and_ma(self):
        cells = {c["宫"]: c for c in qimen(Instant(2025, 10, 15, 20, 0))["九宫"]}
        self.assertTrue(cells[8]["空"] and cells[3]["空"])   # 甲辰旬空寅卯 → 艮8、震3
        self.assertTrue(cells[2]["马"])                     # 戌时 → 寅午戌马在申 → 坤2


# ------------------------------------------------------------------ 紫微
class TestZiweiDocs(unittest.TestCase):
    """对应 docs/02-紫微斗数排盘.md §5–§6。"""

    ANCHORS = [  # (局数, 日, 紫微宫支)
        (2, 1, "丑"), (3, 1, "辰"), (4, 1, "亥"), (5, 1, "午"), (6, 1, "酉"),
        (3, 27, "戌"), (6, 13, "亥"), (5, 6, "未"),
    ]

    def test_ziwei_anchors(self):
        for ju, day, zhi in self.ANCHORS:
            with self.subTest(ju=ju, day=day):
                self.assertEqual(ZHI[(ziwei_index(ju, day) + 2) % 12], zhi)

    def test_tianfu_mirror(self):
        """天府 = 紫微关于寅申轴的镜像：BR 索引下 4−z，P 索引下 −z（docs/02 §6.3）。"""
        for z_br in range(12):
            z_p = (z_br - 2) % 12                    # BR → P：寅=0
            fu_p = fix(-z_p)                         # P 索引：天府 = −紫微
            fu_br = (fu_p + 2) % 12                  # P → BR
            self.assertEqual(fu_br, fix(4 - z_br),
                             f"紫微在{ZHI[(z_br + 2) % 12]} 时天府口径不一致")

    def test_sihua_bing(self):
        z = ziwei(Instant(2026, 11, 1, 16, 27))
        self.assertEqual(z["四化"], {"化禄": "天同", "化权": "天机",
                                     "化科": "文昌", "化忌": "廉贞"})

    def test_empty_palace_count(self):
        """空宫数只能 0/2/4：紫微在寅申=0、巳亥=4（docs/02 §7，纠正常见误说）。"""
        for ju in range(2, 7):
            for day in range(1, 31):
                z = ziwei_index(ju, day)
                n = _empty_count(z)
                self.assertIn(n, (0, 2, 4), f"紫微在{ZHI[(z + 2) % 12]} 空宫数={n}")

    def test_ziwei_shen_case(self):
        z = ziwei(Instant(2026, 11, 1, 16, 27))
        self.assertEqual((z["命宫"], z["身宫"]), ("寅", "午"))
        self.assertEqual(z["五行局"], "木三局")
        self.assertEqual((z["紫微"], z["天府"]), ("申", "申"))


def _empty_count(z: int) -> int:
    occ = ({fix(z + o) for o in ZIWEI_OFF.values()}
           | {fix(-z + o) for o in TIANFU_OFF.values()})
    return 12 - len(occ)


# ------------------------------------------------------------------ 梅花/六爻
class TestGuaDocs(unittest.TestCase):
    """对应 docs/04-梅花易数.md §4/§8.6 与 docs/01-六爻纳甲.md §2。"""

    def test_meihua_sample(self):
        m = meihua_time(Instant(2026, 11, 1, 16, 27))
        self.assertEqual((m["上卦"], m["下卦"], m["动爻"]), ("艮", "坤", 6))
        self.assertEqual((m["卦名"], m["互卦"], m["变卦"], m["错卦"], m["综卦"]),
                         ("山地剥", "坤为地", "坤为地", "泽天夬", "地雷复"))
        self.assertEqual((m["体卦"], m["用卦"]), ("坤", "艮"))   # 动爻>3 → 体=上卦

    def test_meihua_numbers_mod(self):
        """报数余 0 取 8/6（docs/04 §3.0）。"""
        m = meihua_numbers(Instant(2026, 11, 1, 16, 27), 8, 8)
        self.assertEqual(m["上卦"], "坤")
        self.assertEqual(m["下卦"], "坤")

    def test_najia_basics(self):
        self.assertEqual(najia_lines("乾", "乾"),
                         [("甲", "子"), ("甲", "寅"), ("甲", "辰"),
                          ("壬", "午"), ("壬", "申"), ("壬", "戌")])
        self.assertEqual(najia_lines("艮", "坤"),
                         [("乙", "未"), ("乙", "巳"), ("乙", "卯"),
                          ("丙", "戌"), ("丙", "子"), ("丙", "寅")])

    def test_shi_ying_table(self):
        expect = [(6, 3), (1, 4), (2, 5), (3, 6), (4, 1), (5, 2), (4, 1), (3, 6)]
        self.assertEqual([shi_ying(i) for i in range(8)], expect)

    def test_gua64_complete(self):
        self.assertEqual(len(GUA64), 64)
        self.assertEqual(len({v[0] for v in GUA64.values()}), 64)

    def test_liuyao_sample(self):
        ly = liuyao(Instant(2026, 11, 1, 16, 27))
        self.assertEqual((ly["本卦"], ly["世爻"], ly["应爻"]), ("山地剥", 5, 2))
        self.assertEqual([y["六亲"] for y in ly["六爻"]],
                         ["父母", "官鬼", "妻财", "父母", "子孙", "妻财"])

    def test_liuqin(self):
        self.assertEqual(liuqin("金", "金"), "兄弟")
        self.assertEqual(liuqin("金", "水"), "子孙")
        self.assertEqual(liuqin("金", "木"), "妻财")
        self.assertEqual(liuqin("金", "火"), "官鬼")
        self.assertEqual(liuqin("金", "土"), "父母")


# ------------------------------------------------------------------ 融合层
class TestUnified(unittest.TestCase):
    """对应 docs/06-五术统一内核与融合.md。"""

    @classmethod
    def setUpClass(cls):
        from wushu.unified import Moment, unified
        cls.moment = Moment.parse("2026-11-01 16:27", lon=116.4)
        cls.result = unified(cls.moment)

    def test_five_arts_present(self):
        base = {"八字", "梅花", "六爻", "紫微", "奇门"}
        extra = {"大六壬", "太乙", "玄空飞星"}
        got = set(self.result["五术"])
        self.assertTrue(base <= got, f"缺少基础五术：{base - got}")
        self.assertTrue(got <= base | extra, f"出现未知术：{got - base - extra}")
        # 扩展术若已安装，必须给出可 JSON 化的 dict
        for name in got & extra:
            self.assertIsInstance(self.result["五术"][name], dict)

    def test_no_warning_in_checks(self):
        bad = [c for c in self.result["交叉校验"] if c["状态"] == "告警"]
        self.assertEqual(bad, [], f"跨术一致性告警：{bad}")

    def test_time_pillar_shared(self):
        r = self.result
        self.assertEqual(r["五术"]["八字"]["四柱"]["时柱"], r["五术"]["奇门"]["时干支"])

    def test_gua_shared(self):
        r = self.result
        self.assertEqual(r["五术"]["梅花"]["卦名"], r["五术"]["六爻"]["本卦"])

    def test_resonance(self):
        res = self.result["共振"]
        self.assertIn("山地剥", res["卦"])          # 梅花本卦 == 六爻本卦
        self.assertGreaterEqual(len(res["卦"]["山地剥"]), 2)
        self.assertIn("五行", res)

    def test_timeline(self):
        tl = self.result["时间尺度"]
        self.assertEqual([r["术"] for r in tl], ["奇门", "六爻", "八字", "紫微"])

    def test_json_serializable(self):
        from wushu.unified import to_json
        self.assertIn("五术", to_json(self.result))

    def test_bad_input(self):
        from wushu.unified import Moment
        with self.assertRaises(ValueError):
            Moment.parse("2026-13-01 10:00", lon=120)

    def test_numbers_mode_is_divergence_not_warning(self):
        """梅花改用报数起卦时，与六爻不同卦属口径差异，不能报成内核告警。"""
        from wushu.unified import Moment, unified
        r = unified(Moment.parse("2026-11-01 16:27", lon=116.4), nums=(7, 5))
        bad = [c for c in r["交叉校验"] if c["状态"] == "告警"]
        self.assertEqual(bad, [], f"报数模式不应产生告警：{bad}")
        gua = [c for c in r["交叉校验"] if c["项"] in ("起卦一致", "起卦口径")]
        self.assertEqual(len(gua), 1)
        self.assertEqual(gua[0]["状态"], "差异")
        self.assertIn("报数", gua[0]["说明"])

    def test_wuxing_profile_covers_every_art(self):
        """五行画像必须覆盖实际排出的每一术（含扩展术），否则共振会漏数。"""
        prof = self.result["五行画像"]
        arts = set(self.result["五术"])
        self.assertTrue(arts <= set(prof), f"画像缺术：{arts - set(prof)}")
        for name, row in prof.items():
            self.assertTrue(set(row) <= {"木", "火", "土", "金", "水"}, name)

    def test_render_covers_every_art(self):
        """文本渲染必须把排出的每一术都印出来，否则 CLI/前端会静默丢盘。"""
        from wushu.unified import render
        text = render(self.result)
        for name in self.result["五术"]:
            self.assertIn(f"[{name}]", text, f"渲染缺术：{name}")

    def test_lunar_late_december(self):
        """12 月下旬（冬至之后）属「岁」的下一段，曾因岁锚定写错抛 KeyError。"""
        from wushu.core import jdn, lunar_from_jdn
        cases = {(2016, 12, 29): (2016, 12, 1), (2019, 12, 26): (2019, 12, 1),
                 (2022, 12, 23): (2022, 12, 1), (2030, 12, 27): (2030, 12, 3)}
        for (y, m, d), (ly, lm, ld) in cases.items():
            got = lunar_from_jdn(jdn(y, m, d))
            self.assertEqual((got.year, got.month, got.day), (ly, lm, ld), f"{y}-{m}-{d}")

    def test_lunar_full_year_no_crash(self):
        """全年逐日不得抛异常（农历年边界最易崩）。抽样 3 个含闰月/年末敏感年。"""
        from wushu.core import jdn, lunar_from_jdn
        for y in (2016, 2019, 2023):
            j0 = jdn(y, 1, 1)
            for i in range(0, 366):
                lunar_from_jdn(j0 + i)      # 不抛异常即通过

    def test_dayun_early_january(self):
        """1 月 1–5 日的上一个「节」属上一年，曾导致 max() 空序列崩溃。"""
        from wushu.arts import bazi
        from wushu.core import Instant
        for m, d in ((1, 1), (1, 3), (1, 5)):
            r = bazi(Instant(2024, m, d, 12, 0))
            self.assertIn("大运", r)
            self.assertGreaterEqual(r["大运"]["起运虚岁"], 0)

    def test_option_alias_normalization(self):
        """口径别名必须归一（frozen dataclass 写入要用 object.__setattr__）。"""
        from wushu.core import Instant
        self.assertEqual(Instant(2026, 11, 1, 23, 30, day_divide="midnight").day_divide, "zi00")
        self.assertEqual(Instant(2026, 11, 1, 12, 0, year_divide="zheng").year_divide, "lunar")
        with self.assertRaises(ValueError):
            Instant(2026, 11, 1, 12, 0, day_divide="whatever")


# ------------------------------------------------------------------ 口径包
class TestOptions(unittest.TestCase):
    """对应 docs/10-流派口径差异实验.md：EXP1 四化 / EXP2 斗君 / EXP3 置闰 / EXP4 晚子时。"""

    # ---------------- EXP1：四化三口径 ----------------
    def test_mutagen_tables_differ_only_in_geng(self):
        from wushu.options import MUTAGEN_TABLES
        names = list(MUTAGEN_TABLES)
        self.assertEqual(names, ["quanshu", "tianfu_ke", "tianxiang_ji"])
        diff = []
        for gan in MUTAGEN_TABLES["quanshu"]:
            cols = {tuple(tab[gan]) for tab in MUTAGEN_TABLES.values()}
            if len(cols) > 1:                        # 该干在各表间不同
                for i, field_name in enumerate(["禄", "权", "科", "忌"]):
                    if len({MUTAGEN_TABLES[t][gan][i] for t in names}) > 1:
                        diff.append((gan, field_name))
        self.assertEqual(diff, [("庚", "科"), ("庚", "忌")], "庚干分歧恰为 2 格（科、忌）")
        # 具体星名与 docs/10 §2.3 一致
        self.assertEqual(MUTAGEN_TABLES["quanshu"]["庚"], ("太阳", "武曲", "太阴", "天同"))
        self.assertEqual(MUTAGEN_TABLES["tianfu_ke"]["庚"], ("太阳", "武曲", "天府", "天同"))
        self.assertEqual(MUTAGEN_TABLES["tianxiang_ji"]["庚"], ("太阳", "武曲", "天同", "天相"))

    def test_mutagen_reaches_chart(self):
        """庚年盘：换表必须真的改变化科/化忌的落星（不是只有字段名变）。"""
        from wushu.arts import ziwei
        from wushu.core import Instant
        from wushu.options import Options
        inst = Instant(2020, 9, 15, 10, 0)          # 庚子年
        self.assertEqual(inst.year_gz % 10, 6)      # 庚
        a = ziwei(inst, Options(mutagen_table="quanshu"))["四化"]
        b = ziwei(inst, Options(mutagen_table="tianfu_ke"))["四化"]
        c = ziwei(inst, Options(mutagen_table="tianxiang_ji"))["四化"]
        self.assertEqual((a["化禄"], a["化权"]), (b["化禄"], b["化权"]))
        self.assertEqual(len({a["化科"], b["化科"], c["化科"]}), 3)
        self.assertEqual(len({a["化忌"], b["化忌"], c["化忌"]}), 2)

    def test_mutagen_override(self):
        from wushu.options import Options
        o = Options(mutagen_override={"戊": ("贪狼", "太阴", "太阳", "天机")})   # 戊干太阳化科异说
        self.assertEqual(o.mutagen("戊"), ("贪狼", "太阴", "太阳", "天机"))
        self.assertEqual(o.mutagen("庚"), ("太阳", "武曲", "太阴", "天同"))     # 未覆盖的仍走表
        with self.assertRaises(ValueError):
            Options(mutagen_override={"戊": ("贪狼",)})

    # ---------------- EXP2：斗君闭式 ----------------
    def test_doujun_closed_form(self):
        """``B − A ≡ bri(生时支) (mod 12)``，与流年无关（docs/10 §3.4）。"""
        from wushu.arts import doujun_index
        for hz in ZHI:
            for month in range(1, 13):
                a = doujun_index("午", month - 1, month, hz, "A")
                b = doujun_index("午", month - 1, month, hz, "B")
                self.assertEqual(fix(b - a), ZHI.index(hz), f"时支={hz} 生月={month}")
        # 流年无关性：换 12 个流年支，差值不变
        for ln in ZHI:
            a = doujun_index(ln, 7, 8, "午", "A")
            b = doujun_index(ln, 7, 8, "午", "B")
            self.assertEqual(fix(b - a), 6)

    def test_doujun_only_chou_differs_by_one(self):
        """「两版差 1 宫」只在生时支=丑成立：子差 0、丑差 1、亥差 11。"""
        from wushu.arts import doujun_index
        d = {hz: fix(doujun_index("子", 0, 1, hz, "B") - doujun_index("子", 0, 1, hz, "A"))
             for hz in ZHI}
        self.assertEqual(d["子"], 0)
        self.assertEqual(d["丑"], 1)
        self.assertEqual(d["亥"], 11)
        self.assertEqual(sum(1 for v in d.values() if v == 1), 1)

    def test_doujun_reported_with_selfcheck(self):
        from wushu.arts import ziwei
        from wushu.core import Instant
        for scheme in ("A", "B"):
            from wushu.options import Options
            got = ziwei(Instant(2026, 11, 1, 16, 27), Options(doujun_scheme=scheme))["斗君"]
            self.assertTrue(got["自检"], got)
            self.assertEqual(got["方案"], scheme)
            self.assertEqual(got["采取"], got[scheme])

    # ---------------- EXP3：置闰法 ----------------
    def test_zhirun_anchor_docs05_example5(self):
        """docs/05 §5 例 5：拆补阳 7 局（清明下元）/ 置闰阳 6 局（春分下元，值符艮8 值使巽4）。"""
        from wushu.arts import qimen
        from wushu.core import Instant
        from wushu.options import Options
        inst = Instant(2002, 4, 7, 8, 0, lon=116.4)
        cb = qimen(inst, options=Options(qimen_method="chaibu"))
        zr = qimen(inst, options=Options(qimen_method="zhirun"))
        self.assertEqual((cb["局"], cb["节气"], cb["三元"]), ("阳遁7局", "清明", "下元"))
        self.assertEqual((zr["局"], zr["节气"], zr["三元"]), ("阳遁6局", "春分", "下元"))
        self.assertEqual((zr["值符宫"], zr["值使落宫"]), (8, 4))
        self.assertEqual(zr["驿马宫"], 8)
        self.assertEqual(zr["口径"]["实际节气"], "清明")
        self.assertEqual(zr["口径"]["漂移日"], 6)          # 接气（标签偏晚）
        # 两法 9 宫必须全不同（同阴阳遁下只是局数不同）
        self.assertEqual(sum(1 for a, b in zip(cb["九宫"], zr["九宫"])
                             if a["地盘干"] != b["地盘干"]), 9)

    def test_zhirun_supershen_sign(self):
        """2026-11-01：置闰标签「立冬」，实际「霜降」→ 漂移为负（超神）。"""
        from wushu.arts import qimen, zhirun_label
        from wushu.core import Instant
        from wushu.options import Options
        q = qimen(Instant(2026, 11, 1, 16, 27), options=Options(qimen_method="zhirun"))
        self.assertLess(q["口径"]["漂移日"], 0)
        self.assertEqual(q["口径"]["实际节气"], "霜降")
        ti, is_leap, drift = zhirun_label(Instant(2026, 11, 1).day_jdn, 2446046, 9)
        self.assertEqual(QIMEN_TERM_NAMES[ti], q["节气"])

    def test_zhirun_leap_count_2015_2030(self):
        """docs/10 §4.2：2015–2030 共置闰 6 次（闰元首日比「三元首日」晚 15 天）。"""
        from wushu.arts import zhirun_segments
        segs = zhirun_segments(2446046, jdn(2030, 12, 31), 9)
        leaps = [s for s in segs if s[3] and s[0] >= jdn(2015, 1, 1)]
        self.assertEqual(len(leaps), 6)
        self.assertEqual([ymd_from_jdn(s[0]) for s in leaps],
                         [(2016, 12, 8), (2019, 6, 11), (2021, 12, 12),
                          (2024, 12, 11), (2027, 12, 11), (2030, 12, 10)])

    def test_zhirun_before_epoch_falls_back(self):
        """早于原点（1984-12-11）必须显式回退，而不是静默给出错盘。"""
        from wushu.arts import zhirun_label
        self.assertEqual(zhirun_label(jdn(1980, 1, 1), 2446046, 9)[0], -1)

    # ---------------- EXP4 + 非法值 ----------------
    def test_day_divide_changes_day_pillar(self):
        """晚子时：zi23 与 zi00 的日柱必须不同（23:30 是最小反例）。"""
        from wushu.unified import Moment, unified
        from wushu.options import Options
        m = Moment.parse("2026-11-01 23:30", lon=116.4)
        a = unified(m, options=Options(day_divide="zi23"))
        b = unified(m, options=Options(day_divide="zi00"))
        self.assertNotEqual(a["内核"]["日柱"], b["内核"]["日柱"])
        self.assertEqual(a["口径"]["换日口径"], "zi23")
        self.assertEqual(b["口径"]["换日口径"], "zi00")

    def test_bad_options_rejected(self):
        from wushu.options import Options
        for kw in ({"mutagen_table": "whatever"}, {"doujun_scheme": "C"},
                   {"qimen_method": "random"}, {"day_divide": "noon"},
                   {"zhirun_threshold": 99}, {"zhirun_epoch": "1984-12-11"}):
            with self.assertRaises(ValueError, msg=str(kw)):
                Options(**kw)

    def test_options_echoed_everywhere(self):
        """生效口径必须回显：顶层「口径」+ 各术自带「口径」+ 文本渲染。"""
        from wushu.options import Options
        from wushu.unified import Moment, render, unified
        opts = Options(mutagen_table="tianxiang_ji", doujun_scheme="A",
                       qimen_method="zhirun", day_divide="zi00")
        r = unified(Moment.parse("2002-04-07 08:00", lon=116.4), options=opts)
        self.assertEqual(r["口径"]["四化表"], "tianxiang_ji")
        self.assertEqual(r["口径"]["斗君方案"], "A")
        self.assertEqual(r["口径"]["奇门定局"], "zhirun")
        self.assertEqual(r["口径"]["置闰阈值日"], 9)
        self.assertEqual(r["五术"]["紫微"]["口径"]["四化表"], "tianxiang_ji")
        self.assertEqual(r["五术"]["奇门"]["口径"]["定局法"], "zhirun")
        text = render(r)
        self.assertIn("口径 四化=tianxiang_ji", text)
        self.assertIn("定局 置闰法", text)
        self.assertIn("斗君", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
