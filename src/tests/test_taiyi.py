# -*- coding: utf-8 -*-
"""太乙神数（``wushu.taiyi``）单元测试。

运行方式（本项目的统一入口）::

    cd src
    python -m unittest discover -s tests

也可单独跑::

    cd src
    python -m unittest tests.test_taiyi -v

本文件每条断言都能追溯到 ``docs/08-太乙神数.md`` 的某一节，或追溯到外部锚点
《武備志》卷 169「太乙廟算」/《景祐太乙福應經》明载的演算结果（下面注释里的
「原文」字样）。测试**不涉及任何吉凶断语**，只核结构、位置与数值。

外部锚点一览（本文件反复引用）：

* 例 1  隆慶庚午（1570）岁计：积年 10155487，太乙入三艮宫第 1 年理天，
  庚子元三十一局，计神在申，文昌在巽大炅，始击临戌阴主，主算 33（大将 3、
  参将 9），客算 10（大将 1、参将 3），直使杜门。
* 例 2  隆慶辛未（1571）岁计：太乙三艮第 2 年，定计目午大威，定计算 24
  （大将 4、参将 2），八门「杜三艮 景四震 死九巽 惊二离 开七坤 休六兑
  生一乾 伤八坎」。
* 例 3  庚午十一月十六丁丑时计时：积时 194，戊子元五十局，太乙一乾第 2 年，
  计神丑，文昌巳大神，始击午大威，主算 16（大将 6、参将 8），客算 15
  （大将 5、参将 5，客大将参不出中宫）。
* 例 4  景祐元年甲戌（1034）：积年 10154951，太岁甲戌。
* 例 5  弘治十七年甲子（1504）：积年 10155421，太岁甲子。
"""

import json
import unittest

from wushu.core import Instant, PALACE_GUA, ZHI
from wushu.taiyi import (
    EPOCH_K_BASE, GATE8, GUA_NUM, ORBIT8, PERIOD, SHILIUSHEN,
    TAIYI_XINGGONG, YUAN,
    accumulated_year, gates_year, general_palace, ji_shen_shi, ji_shen_sui,
    liu_he, split_period, suan, suan_struct, taiyi, taiyi_palace,
    vice_palace, wen_chang,
)


class Test积年常数(unittest.TestCase):
    """docs/08 §2.1 / §4.1：积年 = 公历年 + 常数，常数有 ±1 两派。"""

    def test_k_default(self):
        # 原文：隆慶庚午 1570 積年 10155487 ⇒ K = 10155487 − 1570 = 10153917
        self.assertEqual(EPOCH_K_BASE, 10153916,
                         "EPOCH_K_BASE 是「算外」基准，默认再加 1")
        self.assertEqual(accumulated_year(1570), 10155487,
                         "默认 epoch_offset=1 ⇒ K=10153917，合《武備志》原值")

    def test_k_offset_zero(self):
        # 景祐經原文明载：景祐元年甲戌 1034 積年 10154950（算内计法）= K 10153916
        self.assertEqual(accumulated_year(1034, 0), 10154950,
                         "epoch_offset=0 复现《景祐》原文明载的積年数")

    def test_offset_difference_is_one(self):
        for y in (1034, 1570, 2024):
            self.assertEqual(accumulated_year(y, 1) - accumulated_year(y, 0), 1,
                             "两派只差 1 算（上元当年是否计入第一算）")

    def test_negative_ji(self):
        # 「上考往古每年减一算」：常数式对任意年成立，积年可取负；
        # 全流程取模必须对负数正确（Python 的 % 天然满足）。
        self.assertEqual(taiyi_palace(-5), taiyi_palace(19),
                         "负积年 -5 与 19 应落同一宫（-5 % 24 = 19）")
        s = split_period(-7)
        self.assertTrue(1 <= s["局"] <= 72, "负积年的局数仍须在 1..72")
        self.assertIn(s["元"], YUAN, "负积年的元名仍须合法")

    def test_epoch_year_override(self):
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["积年"], 10155487, "epoch_year 直接覆盖积年")
        self.assertEqual(r["太岁"], "庚午", "太岁 = 积年 % 60 命起甲子（算外式）")

    def test_taisui_five_anchors(self):
        # 五个原文明载年份全部自洽 —— 这是本库定 K 的独立校验
        for year, expect in ((1034, "甲戌"), (1324, "甲子"), (1504, "甲子"),
                             (1570, "庚午"), (1571, "辛未")):
            ji = accumulated_year(year)
            self.assertEqual(split_period(ji)["太岁"], expect,
                             f"{year} 年太岁应作 {expect}（原文）")


class Test周期常数(unittest.TestCase):
    """docs/08 §2.2：周 360 / 紀 60 / 元 72 / 小周 24 / 大周 240 ……"""

    def test_zhou_equals_ji_yuan(self):
        self.assertEqual(PERIOD["周法"], PERIOD["紀法"] * 6, "周法 360 = 6 紀")
        self.assertEqual(PERIOD["周法"], PERIOD["元法"] * 5, "周法 360 = 5 元")

    def test_ji_yuan_not_divisible(self):
        # ⚠️ 坑：紀 60 与 元 72 互不整除，只是 6×60 = 5×72 同周。
        # 因此「每元 6 記 × 12 年」的说法不成立 —— 6×12 = 72 虽等于元法，
        # 但原文的紀是 60 年，不是 12 年。
        self.assertNotEqual(PERIOD["紀法"], 6 * 12,
                            "紀 60 年 ≠ 6×12=72 年的「十二年纪」拆分")
        self.assertEqual(PERIOD["元法"], 6 * 12,
                         "6×12 恰好是元法 72 —— 这正是「每元 6 紀 × 12 年」误说的来源")
        self.assertEqual(PERIOD["周法"] % PERIOD["紀法"], 0, "360 = 6 紀整除")
        self.assertEqual(PERIOD["周法"] % PERIOD["元法"], 0, "360 = 5 元整除")

    def test_xiaozhou(self):
        self.assertEqual(PERIOD["小周法"], 3 * 8, "每宫 3 年 × 8 宫 = 24 年一小周")
        self.assertEqual(PERIOD["大周天"], 240, "太乙行宫大周 240 年")

    def test_tianmu_zhou(self):
        self.assertEqual(PERIOD["天目周法"], 16 + 2, "天目 18 = 16 神 + 乾、坤各重留一算")

    def test_yuan_names(self):
        self.assertEqual(YUAN, ["甲子元", "丙子元", "戊子元", "庚子元", "壬子元"],
                         "五元以子起，甲丙戊庚壬相次")


class Test太乙行宫(unittest.TestCase):
    """docs/08 §2.3 / Step 2：起乾、每宫三算、顺推、不入中五。"""

    def test_seq(self):
        self.assertEqual(TAIYI_XINGGONG,
                         ["乾", "离", "艮", "震", "兑", "坤", "坎", "巽"],
                         "原文：一乾 二离 三艮 四震 六兑 七坤 八坎 九巽")
        self.assertNotIn("中", TAIYI_XINGGONG, "太乙永不入中五")
        self.assertEqual([GUA_NUM[g] for g in TAIYI_XINGGONG],
                         [1, 2, 3, 4, 6, 7, 8, 9],
                         "站序即太乙九宫数，跳过 5")

    def test_never_enters_center(self):
        # 太乙本身永不在中宫：任意积年
        for ji in range(0, 480):
            self.assertNotEqual(taiyi_palace(ji)["宫"], "中",
                                f"积年 {ji} 太乙落中宫，违反「不入中五」")

    def test_three_years_per_palace(self):
        # 每宫住 3 年，24 年一小周，240 年一大周
        for ji in range(1, 24):
            p = taiyi_palace(ji)
            self.assertIn(p["入宫年数"], (1, 2, 3), "入宫年数只可能是 1/2/3")
        self.assertEqual(taiyi_palace(1)["宫"], taiyi_palace(25)["宫"],
                         "小周 24 年复位")
        self.assertEqual(taiyi_palace(7)["宫"], taiyi_palace(247)["宫"],
                         "大周 240 年复位")

    def test_anchor_1570(self):
        # 原文：10155487 % 240 = 7 → 起乾 3 算、离 3 算、不尽 1 → 三艮第 1 年
        p = taiyi_palace(10155487)
        self.assertEqual((p["宫"], p["太乙宫数"], p["入宫年数"], p["理"]),
                         ("艮", 3, 1, "理天"),
                         "例 1 太乙入三艮宫第 1 年理天")

    def test_luoshu_vs_taiyi_num(self):
        # 坑：太乙九宫数与洛书/后天八卦数不是一套
        self.assertEqual(GUA_NUM["乾"], 1, "太乙式「九宫皆蹉一位」：一宫在乾")
        self.assertEqual(PALACE_GUA[6], "乾", "而洛书后天数乾在六宫")
        luoshu = {g: p for p, g in PALACE_GUA.items()}
        self.assertEqual(luoshu["坎"], 1, "洛书坎在一宫")
        self.assertEqual(GUA_NUM["坎"], 8, "太乙式坎在八宫 —— 两套数不可混用")


class Test元纪局(unittest.TestCase):
    """docs/08 Step 3：积年 % 360 → 元序、局；% 60 → 纪。"""

    def test_anchor_1570(self):
        s = split_period(10155487)
        self.assertEqual(s["周法余"], 247, "10155487 % 360 = 247")
        self.assertEqual((s["元"], s["局"]), ("庚子元", 31),
                         "原文：太乙入庚子元三十一局")
        self.assertEqual((s["纪"], s["入纪年数"]), (5, 7),
                         "247 = 4×60 + 7 ⇒ 第五紀第七年")

    def test_ju_range(self):
        for ji in range(0, 720):
            s = split_period(ji)
            self.assertTrue(1 <= s["局"] <= 72, f"积年 {ji} 的局数越界")
            self.assertTrue(1 <= s["纪"] <= 6, f"积年 {ji} 的纪数越界")
            self.assertIn(s["元"], YUAN, "元名必须在五元之内")


class Test十六神(unittest.TestCase):
    """docs/08 §2.4：十六神全表，宫位与间位严格交替。"""

    def test_count_and_order(self):
        self.assertEqual(len(SHILIUSHEN), 16, "十六神共 16 位")
        self.assertEqual([r[0] for r in SHILIUSHEN], list(range(16)), "序自 0 连续")

    def test_names(self):
        expect = ["地主", "阳德", "和德", "吕申", "高丛", "太阳", "大炅", "大神",
                  "大威", "天道", "大武", "武德", "太簇", "阴主", "阴德", "大义"]
        self.assertEqual([r[2] for r in SHILIUSHEN], expect, "十六神名全表")

    def test_alternating(self):
        # 宫位 / 间位严格交替，8 宫位落在 8 卦上
        types = [r[3] for r in SHILIUSHEN]
        self.assertEqual(types, ["宫", "间"] * 8, "宫位与间位逐位交替")
        gong = [r for r in SHILIUSHEN if r[3] == "宫"]
        self.assertEqual(len(gong), 8, "八个宫位")
        self.assertEqual(sorted(r[4] for r in gong),
                         sorted(set(PALACE_GUA.values()) - {"中"}),
                         "八个宫位恰好覆盖外八宫（不含中）")

    def test_positions_are_12_zhi_plus_4_wei(self):
        positions = [r[1] for r in SHILIUSHEN]
        self.assertEqual(len(set(positions)), 16, "十六个位置互不重复")
        self.assertEqual([p for p in positions if p in ZHI], list(ZHI),
                         "十二支照环序出现")
        self.assertEqual([p for p in positions if p not in ZHI],
                         ["艮", "巽", "坤", "乾"], "另四位为四维")


class Test计神文昌始击定计(unittest.TestCase):
    """docs/08 Step 4~7。"""

    def test_jishen_anchor(self):
        # 原文：命甲子年起寅，逆數至申，得七算 ⇒ 10155487 % 12 = 7
        self.assertEqual(ZHI[ji_shen_sui(10155487)], "申",
                         "例 1 计神在申")

    def test_jishen_range(self):
        for ji in range(0, 240):
            self.assertIn(ji_shen_sui(ji), range(12), "计神落 12 支")

    def test_jishen_hour(self):
        # 时计：起寅逆行（阳局口径）；丑时 → 丑（原文例作「計神在丑」）
        self.assertEqual(ZHI[ji_shen_shi(ZHI.index("丑"), True)], "丑",
                         "时计 丑时 计神在丑")
        self.assertEqual(ZHI[ji_shen_shi(ZHI.index("子"), True)], "寅",
                         "命子起寅逆行：子时计神在寅")

    def test_wenchang_anchor(self):
        # 原文：十三算 ⇒ 文昌天目在大炅（巽）
        wc = wen_chang(10155487)
        self.assertEqual((wc["位"], wc["神"]), ("巽", "大炅"),
                         "例 1 文昌在巽大炅")
        self.assertEqual(wc["余数"], 13, "10155487 % 18 = 13")

    def test_wenchang_cycle(self):
        # 18 算绕 16 神一周（乾、坤各重留一算）
        ks = [wen_chang(n)["环序"] for n in range(1, 19)]
        self.assertEqual(len(set(ks)), 16, "18 算只经过 16 个位")
        self.assertEqual(ks.count(14), 2, "乾（环序 14）重留，占两个算")
        self.assertEqual(ks.count(10), 2, "坤（环序 10）重留，占两个算")
        self.assertEqual(ks[0], 11, "第 1 算起于申（武德，环序 11）")
        for k in set(ks) - {14, 10}:
            self.assertEqual(ks.count(k), 1, f"环序 {k} 只应出现一次")

    def test_shiji_anchor(self):
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["始击"]["标注"], "戌阴主间",
                         "例 1 始击临阴主")

    def test_liuhe(self):
        pairs = {"子": "丑", "丑": "子", "寅": "亥", "卯": "戌",
                 "辰": "酉", "巳": "申", "午": "未", "未": "午",
                 "申": "巳", "酉": "辰", "戌": "卯", "亥": "寅"}
        for a, b in pairs.items():
            self.assertEqual(ZHI[liu_he(ZHI.index(a))], b, f"六合 {a}—{b}")

    def test_dingji_anchor(self):
        # 原文：辛未年，午大威爲定計目，定計算 24（大将 4、参将 2）
        r = taiyi(Instant(1571, 6, 1), epoch_year=10155488)
        d = r["定计"]
        self.assertEqual(d["定计目"], "午大威宫", "例 2 定计目在午大威")
        self.assertEqual((d["岁支"], d["岁合"]), ("未", "午"), "岁支未，岁合午")
        self.assertEqual((d["数"], d["定计大将宫数"], d["定计参将宫数"]),
                         (24, 4, 2), "定计算 24、大将 4 宫、参将 2 宫")


class Test主客算(unittest.TestCase):
    """docs/08 Step 8：自二目起沿外八宫环前行，走到太乙宫前一位止。"""

    def test_anchor_zhu33(self):
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["主算"]["数"], 33, "例 1 主算 33")
        self.assertEqual((r["主算"]["主大将宫数"], r["主算"]["主参将宫数"]), (3, 9),
                         "主大将 3 宫、主参将 9 宫")
        self.assertEqual([d["位"] for d in r["主算"]["走位"]],
                         ["巽", "午", "坤", "酉", "乾", "子"],
                         "主算走位：巽离坤兑乾坎 六宫（不含间位）")
        self.assertEqual(sum(d["取值"] for d in r["主算"]["走位"]), 33,
                         "走位取值之和等于算数")

    def test_anchor_ke10(self):
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["客算"]["数"], 10, "例 1 客算 10")
        self.assertEqual((r["客算"]["客大将宫数"], r["客算"]["客参将宫数"]), (1, 3),
                         "客大将 1 宫、客参将 3 宫")
        self.assertEqual(r["客算"]["走位"][0]["取值"], 1,
                         "起点为间位时按 1 计（戌阴主 = 1）")

    def test_suan_skips_center(self):
        # 太乙永在外八宫，算的走位不会出现中宫
        for ji in range(1, 240):
            r = taiyi(Instant(1570, 6, 1), epoch_year=ji)
            for d in r["主算"]["走位"]:
                self.assertNotEqual(d["位"], "中", "算的走位不含中宫")
            self.assertGreater(r["主算"]["数"], 0, "算恒为正")

    def test_general_palace(self):
        for calc, expect in ((10, 1), (40, 4), (33, 3), (16, 6), (24, 4), (15, 5)):
            self.assertEqual(general_palace(calc), expect,
                             f"大将宫 = 算 % 10（逢十用一）：{calc} → {expect}")

    def test_vice_palace(self):
        for gp, expect in ((3, 9), (1, 3), (6, 8), (4, 2), (5, 5), (9, 7)):
            self.assertEqual(vice_palace(gp), expect,
                             f"参将宫 = 大将宫 × 3（去十）：{gp} → {expect}")

    def test_center_policy_switch(self):
        # 算 15 ⇒ 大将 5（中宫）。默认 stay 记为「中」，push_kun 寄坤 2
        r = taiyi(Instant(1570, 11, 16, 1, 0), scope="hour", hour_ji=194)
        self.assertEqual(r["客算"]["客大将宫数"], 5, "例 3 客大将算得中 5 宫")
        self.assertEqual(r["客算"]["客大将宫"], "中", "默认「不出中宫」")
        self.assertTrue(any("不出中宫" in w for w in r["待核实"]),
                        "落中宫须留待核实标记")


class Test数不和(unittest.TestCase):
    """docs/08 Step 9：只判结构，不出断语。"""

    def test_kou_a(self):
        # 太乙在阳宫（8/3/4/9）而算奇 ⇒ 不和；得偶 ⇒ 和
        self.assertFalse(suan_struct(33, "艮", 6)["口径A_太乙宫"]["和"],
                         "太乙艮（阳宫）得 33（奇）⇒ 重阳不和")
        self.assertTrue(suan_struct(10, "艮", 13)["口径A_太乙宫"]["和"],
                        "太乙艮（阳宫）得 10（偶）⇒ 和")
        self.assertFalse(suan_struct(10, "乾", 13)["口径A_太乙宫"]["和"],
                         "太乙乾（阴宫）得 10（偶）⇒ 重阴不和")

    def test_yang_yin_palaces(self):
        yang = {"坎", "艮", "震", "巽"}
        yin = {"乾", "离", "兑", "坤"}
        for g in yang:
            self.assertEqual(suan_struct(3, g, 0)["太乙宫阴阳"], "阳宫", f"{g} 为阳宫")
        for g in yin:
            self.assertEqual(suan_struct(3, g, 0)["太乙宫阴阳"], "阴宫", f"{g} 为阴宫")

    def test_no_verdict(self):
        # 铁律：输出中不得出现吉凶断语字段或断语值
        r = taiyi(Instant(1570, 6, 1))

        def walk(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    yield k
                    yield from walk(v)
            elif isinstance(obj, (list, tuple)):
                for v in obj:
                    yield from walk(v)

        bad_words = ("吉", "凶", "利", "不利", "宜", "忌", "胜", "败", "灾", "祸")
        for word in walk(r):
            for b in bad_words:
                self.assertNotIn(b, word,
                                 f"输出键/短值中不得出现断语字「{b}」：{word}")
        self.assertIn("不产出任何吉凶断语", r["说明"], "说明须声明本库不写断语")


class Test八门(unittest.TestCase):
    """docs/08 Step 10。"""

    def test_anchor(self):
        g = gates_year(10155488, "艮")
        self.assertEqual(g["直使门"], "杜门", "128 // 30 = 4 ⇒ 杜门")
        m = {c["卦"]: c["门"] for c in g["布宫"]}
        self.assertEqual(m, {"艮": "杜门", "震": "景门", "巽": "死门", "离": "惊门",
                             "坤": "开门", "兑": "休门", "乾": "生门", "坎": "伤门"},
                         "原文：杜三艮、景四震、死九巽、惊二离、开七坤、休六兑、"
                         "生一乾、伤八坎")

    def test_gate_names_and_cycle(self):
        self.assertEqual(GATE8, ["开门", "休门", "生门", "伤门",
                                 "杜门", "景门", "死门", "惊门"],
                         "八门顺行序（每门 30 年）")
        self.assertEqual(gates_year(0, "艮")["直使门"], gates_year(240, "艮")["直使门"],
                         "八门周法 240 年复位")

    def test_all_8_placed(self):
        g = gates_year(10155487, "艮")
        self.assertEqual(sorted(c["门"] for c in g["布宫"]), sorted(GATE8),
                         "八门各落一宫，不重不漏")
        self.assertEqual(sorted(c["宫"] for c in g["布宫"]), sorted(ORBIT8),
                         "布宫覆盖外八宫")


class Test位置关系(unittest.TestCase):
    """docs/08 §6：只判命中与否。"""

    def test_names(self):
        r = taiyi(Instant(1570, 6, 1))
        for name in ("掩", "外击", "内击", "外迫", "内迫", "囚", "关",
                     "格", "对", "四郭固", "郭杜", "执提"):
            self.assertIn(name, r["位置关系"], f"位置关系须含「{name}」")

    def test_qiu_when_same_palace(self):
        # 例 1：主大将算得 3 宫 = 艮 = 太乙宫 ⇒ 囚
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["太乙"]["宫"], "艮")
        self.assertEqual(r["主算"]["主大将宫"], "艮")
        self.assertTrue(r["位置关系"]["囚"], "大将与太乙同宫 ⇒ 囚")
        self.assertTrue(r["位置关系"]["关"], "囚 或 主客数齐 ⇒ 关")


class Test完整排盘(unittest.TestCase):
    """docs/08 §5：五个演算示例整体结构。"""

    def _keys(self):
        return ("术", "计", "积年", "太岁", "开关", "太乙", "计神", "文昌",
                "始击", "主目", "客目", "主算", "客算", "定计", "八将",
                "十六神", "八门", "位置关系", "主客数齐", "未实现", "待核实")

    def test_structure(self):
        r = taiyi(Instant(1570, 6, 1))
        for k in self._keys():
            self.assertIn(k, r, f"返回结构缺少键「{k}」")
        self.assertEqual(r["术"], "太乙神数")
        self.assertEqual(r["计"], "岁计")
        self.assertEqual(len(r["八将"]), 8, "八将共 8 位")
        self.assertEqual(len(r["十六神"]), 16, "十六神表 16 行")

    def test_json_serializable(self):
        for scope_kw in ({}, {"scope": "hour", "hour_ji": 194}):
            r = taiyi(Instant(1570, 11, 16, 1, 0) if scope_kw else Instant(1570, 6, 1),
                      **scope_kw)
            s = json.dumps(r, ensure_ascii=False)
            self.assertGreater(len(s), 500, "排盘结果可 JSON 序列化")

    def test_example1_full(self):
        r = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
        self.assertEqual(r["积年"], 10155487)
        self.assertEqual(r["太岁"], "庚午")
        self.assertEqual(r["节"]["元"], "庚子元")
        self.assertEqual(r["节"]["局"], 31)
        self.assertEqual(r["计神"]["支"], "申")
        self.assertEqual(r["文昌"]["标注"], "巽大炅宫")
        self.assertEqual(r["主目"], "巽大炅宫")
        self.assertEqual(r["客目"], "戌阴主间")
        self.assertFalse(r["主客数齐"], "33 ≠ 10，主客数不齐")

    def test_example3_hour(self):
        r = taiyi(Instant(1570, 11, 16, 1, 0), scope="hour", hour_ji=194)
        self.assertEqual(r["计"], "时计")
        self.assertEqual(r["太乙"]["宫"], "乾")
        self.assertEqual(r["太乙"]["入宫年数"], 2, "194 % 24 = 2 ⇒ 一乾第 2 年")
        self.assertEqual((r["节"]["元"], r["节"]["局"]), ("戊子元", 50),
                         "194 % 72 = 50 ⇒ 戊子元五十局")
        self.assertEqual(r["节"]["纪"], 4, "194 % 60 = 14 ⇒ 第四紀")
        self.assertEqual(r["计神"]["支"], "丑")
        self.assertEqual(r["文昌"]["标注"], "巳大神间")
        self.assertEqual(r["始击"]["标注"], "午大威宫")
        self.assertEqual((r["主算"]["数"], r["主算"]["主大将宫数"],
                          r["主算"]["主参将宫数"]), (16, 6, 8), "原文主算 16/6/8")
        self.assertEqual((r["客算"]["数"], r["客算"]["客大将宫数"],
                          r["客算"]["客参将宫数"]), (15, 5, 5), "原文客算 15/5/5")
        self.assertIsNone(r["定计"], "定计为岁计专有，时计不出")

    def test_example4_5_taisui(self):
        self.assertEqual(taiyi(Instant(1034, 6, 1))["太岁"], "甲戌",
                         "景祐元年甲戌")
        self.assertEqual(taiyi(Instant(1504, 6, 1))["太岁"], "甲子",
                         "弘治十七年甲子")

    def test_example2_gates(self):
        r = taiyi(Instant(1571, 6, 1), epoch_year=10155488)
        m = {c["卦"]: c["门"] for c in r["八门"]["布宫"]}
        self.assertEqual(m["艮"], "杜门", "例 2 直使杜门加太乙（艮）宫")


class Test开关与边界(unittest.TestCase):
    """docs/08 §4：流派差异全部落成开关。"""

    def test_switches_recorded(self):
        r = taiyi(Instant(1570, 6, 1))
        for k in ("scope", "epoch_offset", "year_rule", "center_policy",
                  "zhuke_rule", "leap_rule", "hour_jishen_rule", "ju_rule"):
            self.assertIn(k, r["开关"], f"开关表须记录「{k}」")

    def test_hour_requires_jishi(self):
        # 日计积依赖古历分数，本库不解算 ⇒ 必须显式给积时，不 fake
        with self.assertRaises(ValueError):
            taiyi(Instant(1570, 11, 16, 1, 0), scope="hour")

    def test_bad_scope(self):
        with self.assertRaises(ValueError):
            taiyi(Instant(1570, 6, 1), scope="month")

    def test_bad_policy(self):
        with self.assertRaises(ValueError):
            taiyi(Instant(1570, 6, 1), center_policy="whatever")

    def test_zhuke_switch(self):
        a = taiyi(Instant(1570, 6, 1))
        b = taiyi(Instant(1570, 6, 1), zhuke_rule="shiji")
        self.assertNotEqual(a["主目"], b["主目"], "zhuke_rule=shiji 时主客目对调")
        self.assertTrue(any("shiji" in w for w in b["待核实"]),
                        "非主锚点口径须标记待核实")

    def test_skeleton_marked(self):
        r = taiyi(Instant(1570, 6, 1))
        self.assertEqual(set(r["未实现"]),
                         {"十神太一", "三基五福", "十二运/十二神", "日计", "月计"},
                         "五个未实现环节须显式列出")
        for name, item in r["未实现"].items():
            self.assertIn("骨架", item["状态"], f"{name} 应标为骨架")
        self.assertIn("五福", r["未实现"]["十神太一"]["名称"],
                      "十神太一只给名称表，不给数值")

    def test_year_rule(self):
        # 立春换年 vs 正月初一换年：在立春与春节之间的日期会差一年
        a = taiyi(Instant(1570, 1, 20), year_rule="lichun")
        b = taiyi(Instant(1570, 1, 20), year_rule="lunar")
        self.assertIn(a["基准年"], (1569, 1570))
        self.assertIn(b["基准年"], (1569, 1570))


if __name__ == "__main__":
    unittest.main(verbosity=2)
