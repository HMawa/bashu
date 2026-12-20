# -*- coding: utf-8 -*-
"""紫微斗数吉凶评估回归测试 —— 对应 ``docs/02-紫微斗数排盘.md §18``。

跑法（任选其一）::

    cd src && python -m unittest tests.test_interp_ziwei -v
    python -m unittest src/tests/test_interp_ziwei.py -v     # 仓库根目录

测试与文档的对应关系：

* :class:`TestBrightnessTable` —— §18.2 168 格庙旺利陷全表
* :class:`TestGeometry`         —— §18.3 三方四正与宫位几何
* :class:`TestTier`             —— §18.1 档位阈值
* :class:`TestContract`         —— §18.1 返回契约与降级
* :class:`TestMutagen`          —— §18.4 四化吉凶与三口径
* :class:`TestPatterns`         —— §18.5 传统格局 18 格
* :class:`TestHoroscope`        —— §18.6 大限 / 流年简评
* :class:`TestRealExamples`     —— §18.7 实测例（可手算复核）

约定：所有断言都可在文档里找到依据；凡是"调参调出来的数"都写成区间或
口径校验，只有 §18.7 的实测例才写死具体分值（它们同时充当回归基线）。
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # → src/

from wushu import interp_ziwei as Z  # noqa: E402
from wushu.arts import ziwei  # noqa: E402
from wushu.core import GAN, ZHI, Instant, fix, jdn, lunar_from_jdn, ymd_from_jdn  # noqa: E402
from wushu.interp import _normalize, grade_of  # noqa: E402

PALACE_NAMES = ("命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
                "迁移", "交友", "官禄", "田宅", "福德", "父母")
GRADES = {"大吉", "吉", "平", "凶", "大凶", "无评估"}
JX = {"吉", "凶", "中"}
ENTRY_KEYS = {"项", "值", "吉凶", "权重", "依据"}
RESULT_KEYS = {"术", "档位", "分值", "条目", "依据", "口径", "说明"}
#: 禁用词：不得出现概率表述、事件断言、健康/寿命/法律/投资/婚配必然性判断
FORBIDDEN = ("一定会", "百分之", "概率", "%", "注定", "必死", "寿元",
             "离婚", "破产", "车祸", "官司必胜", "保证", "准保")

#: §18.7 三个实测例的回归基线（分值, 档位）——由 ``docs/02 §18.7`` 记录
GOLDEN = {
    "EX1": (30, "吉"),   # 1990-04-10 12:00 男（农历 1990-03-15 午时）
    "EX2": (-1, "平"),   # 1985-09-21 08:00 女（农历 1985-08-07 辰时）
    "EX3": (2, "平"),    # 1976-10-15 08:00 女（农历 1976-闰08-22 辰时）
    "EX4": (-10, "平"),  # 2000-01-31 23:00 男（农历 1999-12-25 晚子时→26 日）
}

_CACHE: dict[tuple, tuple[Instant, dict]] = {}


def chart_of(y: int, m: int, d: int, hh: int = 12, gender: str = "male"):
    """构造 ``Instant`` + ``arts.ziwei`` 结果（带缓存）。

    ``core.Instant`` 现在自带 ``gender`` 字段（唯一事实来源），直接由构造器
    传入；不再需要 ``object.__setattr__`` 事后补写。
    """
    key = (y, m, d, hh, gender)
    if key not in _CACHE:
        inst = Instant(y, m, d, hh, 0, gender=gender)
        _CACHE[key] = (inst, ziwei(inst))
    return _CACHE[key]


def view_of(chart: dict) -> "Z._View":
    soul, body = Z._soul_body(chart)
    return Z._View(chart, soul, body)


def ev_of(key: str) -> dict:
    y, m, d, hh, g = EXAMPLES[key]
    inst, ch = chart_of(y, m, d, hh, g)
    return Z.evaluate(inst, ch)


#: §18.7 公历出生资料（已用 core.lunar_from_jdn 反查过农历）
EXAMPLES = {
    "EX1": (1990, 4, 10, 12, "male"),
    "EX2": (1985, 9, 21, 8, "female"),
    "EX3": (1976, 10, 15, 8, "female"),
    "EX4": (2000, 1, 31, 23, "male"),
}


class TestBrightnessTable(unittest.TestCase):
    """§18.2：168 格全表必须完整、可查、可复核。"""

    def test_row_count_and_width(self) -> None:
        self.assertEqual(len(Z.BRIGHT), 14)
        self.assertEqual(len(Z.MAJOR_STARS), 14)
        self.assertEqual(set(Z.BRIGHT), set(Z.MAJOR_STARS))
        for star, row in Z.BRIGHT.items():
            self.assertEqual(len(row), 12, "%s 行长度应为 12" % star)

    def test_all_168_cells_filled(self) -> None:
        """168 格逐格断言：无空格、无 None、无未定义等级。"""
        n = 0
        for star in Z.MAJOR_STARS:
            for zhi in ZHI:
                lv = Z.brightness(star, zhi)
                self.assertIn(lv, Z.LEVELS, "%s%s=%r 不在七级内" % (star, zhi, lv))
                self.assertIsInstance(lv, str)
                self.assertTrue(lv)
                n += 1
        self.assertEqual(n, 168, "必须覆盖 14×12=168 格")

    def test_all_168_have_pts(self) -> None:
        for star in Z.MAJOR_STARS:
            for zhi in ZHI:
                self.assertEqual(
                    Z.brightness_pts(star, zhi),
                    Z.LEVEL_PTS[Z.brightness(star, zhi)],
                    "%s%s 折算分不符" % (star, zhi),
                )

    def test_level_pts_table(self) -> None:
        self.assertEqual(tuple(Z.LEVELS), ("庙", "旺", "得地", "利", "平", "不得地", "陷"))
        self.assertEqual(Z.LEVEL_PTS["庙"], 6)
        self.assertEqual(Z.LEVEL_PTS["陷"], -5)
        self.assertEqual(Z.LEVEL_PTS["平"], -1)
        self.assertNotIn(0, [Z.LEVEL_PTS[l] for l in ("庙", "旺", "陷")])

    def test_level_pts_monotone(self) -> None:
        pts = [Z.LEVEL_PTS[lv] for lv in Z.LEVELS]
        self.assertEqual(pts, sorted(pts, reverse=True), "庙→陷 必须单调递减")

    def test_filled_cells_documented(self) -> None:
        """9 个《全书》未标格已用现代通行表补齐，且逐格留档（§17 待核实）。"""
        self.assertEqual(len(Z.FILLED_CELLS), 9)
        expect = {
            ("紫微", "子"): "平", ("紫微", "卯"): "旺", ("紫微", "酉"): "旺",
            ("天府", "子"): "庙", ("天府", "午"): "旺",
            ("天梁", "巳"): "陷", ("天梁", "亥"): "陷",
            ("破军", "巳"): "平", ("破军", "亥"): "平",
        }
        self.assertEqual(set(Z.FILLED_CELLS), set(expect))
        for (star, zhi), lv in expect.items():
            self.assertEqual(Z.brightness(star, zhi), lv)

    def test_conflict_cells_documented(self) -> None:
        """与「现代通行表」真分歧的 13 格必须都能查到值并留档（§18.2 表 18-3）。"""
        self.assertEqual(len(Z.CONFLICT_CELLS), 13)
        for star, zhi in Z.CONFLICT_CELLS:
            self.assertIn(Z.brightness(star, zhi), Z.LEVELS)
        for cell in (("太阳", "酉"), ("太阳", "戌"), ("巨门", "辰"),
                     ("廉贞", "寅"), ("七杀", "酉"), ("太阴", "酉")):
            self.assertIn(cell, Z.CONFLICT_CELLS)

    def test_known_cells(self) -> None:
        """抽查若干无争议格（《全书》原文与通行表一致）。"""
        self.assertEqual(Z.brightness("太阳", "卯"), "庙")
        self.assertEqual(Z.brightness("太阳", "子"), "陷")
        self.assertEqual(Z.brightness("紫微", "午"), "庙")
        self.assertEqual(Z.brightness("天机", "丑"), "陷")
        self.assertEqual(Z.brightness("七杀", "巳"), "平")
        self.assertEqual(Z.brightness("巨门", "丑"), "不得地")
        self.assertEqual(Z.brightness("天同", "午"), "陷")
        self.assertEqual(Z.brightness("武曲", "辰"), "庙")

    def test_unknown_star_default(self) -> None:
        """辅星不在 168 格表内，按"平"处理（§18.2 末尾）。"""
        self.assertEqual(Z.brightness("左辅", "子"), "平")
        self.assertEqual(Z.brightness_pts("左辅", "子"), Z.LEVEL_PTS["平"])


class TestGeometry(unittest.TestCase):
    """§18.3：宫位几何。坐标统一用 P（0=寅）。"""

    def test_trine(self) -> None:
        self.assertEqual(Z.trine(0), (0, 4, 8))
        self.assertEqual(Z.trine(11), (11, 3, 7))
        for p in range(12):
            self.assertEqual(len(set(Z.trine(p))), 3)

    def test_opposite(self) -> None:
        self.assertEqual(Z.opposite(0), 6)
        for p in range(12):
            self.assertEqual(Z.opposite(Z.opposite(p)), p)
            self.assertNotEqual(Z.opposite(p), p)

    def test_four_ways(self) -> None:
        fw = Z.four_ways(0)
        self.assertEqual(fw, frozenset({0, 4, 6, 8}))
        for p in range(12):
            self.assertEqual(len(Z.four_ways(p)), 4)
            self.assertIn(p, Z.four_ways(p))
            self.assertIn(Z.opposite(p), Z.four_ways(p))

    def test_palace_p(self) -> None:
        """十二宫名自命宫**逆行**（§4.3）：兄弟=命−1，父母=命+1。"""
        soul = 5
        self.assertEqual(Z.palace_p(soul, "命宫"), soul)
        self.assertEqual(Z.palace_p(soul, "兄弟"), fix(soul - 1))
        self.assertEqual(Z.palace_p(soul, "夫妻"), fix(soul - 2))
        self.assertEqual(Z.palace_p(soul, "父母"), fix(soul + 1))
        self.assertEqual(Z.palace_p(soul, "迁移"), fix(soul + 6))
        seen = {Z.palace_p(soul, n) for n in PALACE_NAMES}
        self.assertEqual(len(seen), 12)

    def test_zhi_of(self) -> None:
        self.assertEqual(Z.zhi_of(0), "寅")
        self.assertEqual(Z.zhi_of(10), "子")
        self.assertEqual(Z.zhi_of(11), "丑")
        for p in range(12):
            self.assertEqual(Z.zhi_of(p), ZHI[fix(p + 2)])

    def test_lianzhen_tianxiang_never_adjacent(self) -> None:
        """廉贞=紫微−8、天相=−紫微+4 ⇒ 相距 2×紫微，恒为偶数宫 ⇒ 永不相邻。

        这是 §18.5 改判「刑囚夹印」的几何依据，也是旧判据在 10368 张盘里
        命中 0 次的原因。
        """
        for zw in range(12):
            lz = fix(zw - 8)
            yue = fix(-zw + 4)
            self.assertEqual(fix(yue - lz) % 2, 0, "紫微在 %s 时廉相相邻" % Z.zhi_of(zw))
            self.assertNotIn(fix(yue - lz), (1, 11))

    def test_palace_naming_matches_arts(self) -> None:
        """回归：``arts.ziwei`` 的宫名与 §4.3 逆行排法逐宫等值（镜像 bug 已修复）。

        历史：``arts.py`` 曾写成 ``idx = (p - soul) % 12``，把兄弟宫放到命宫
        顺行下一宫（镜像）。修复后为 ``idx = (soul - p) % 12``，与本模块
        ``palace_p`` 一致；天伤/天使同步改回 ``soul - idx``。
        """
        for key in ("EX1", "EX2", "EX3", "EX4"):
            inst, ch = chart_of(*EXAMPLES[key])
            soul, _body = Z._soul_body(ch)
            by_name = {pa["宫名"]: pa["P"] for pa in ch["十二宫"]}
            self.assertEqual(len(by_name), 12)
            for name in PALACE_NAMES:
                self.assertEqual(by_name[name], Z.palace_p(soul, name),
                                 "%s 的「%s」宫位不一致" % (key, name))
            # 逆行方向（§4.3）逐条钉死，防止再次被改回镜像
            self.assertEqual(by_name["命宫"], soul)
            self.assertEqual(by_name["兄弟"], fix(soul - 1))
            self.assertEqual(by_name["父母"], fix(soul + 1))
            self.assertEqual(by_name["迁移"], Z.opposite(soul))
            # 三方四正集合与宫名方向无关，故「命宫分」不受此排法影响
            self.assertEqual(set(Z.four_ways(soul)),
                             set(Z.four_ways(by_name["命宫"])))


class TestTier(unittest.TestCase):
    """§18.1：档位阈值。"""

    def test_thresholds(self) -> None:
        cases = [(100, "大吉"), (50, "大吉"), (49, "吉"), (20, "吉"),
                 (19, "平"), (0, "平"), (-19, "平"), (-20, "凶"),
                 (-49, "凶"), (-50, "大凶"), (-100, "大凶")]
        for score, tier in cases:
            self.assertEqual(Z._tier(score), tier, "分值 %s 档位错" % score)

    def test_tier_matches_shared_grade_of(self) -> None:
        for score in range(-100, 101):
            self.assertEqual(Z._tier(score), grade_of(score), "与共享层不一致：%s" % score)

    def test_clamp(self) -> None:
        self.assertEqual(Z._clamp(0), 0)
        self.assertEqual(Z._clamp(1000), 100)
        self.assertEqual(Z._clamp(-1000), -100)
        self.assertEqual(Z._clamp(100), 100)
        self.assertEqual(Z._clamp(-100), -100)

    def test_score_in_range(self) -> None:
        for y in (1972, 1988, 2000):
            for hh in (2, 12):
                for g in ("male", "female"):
                    inst, ch = chart_of(y, 6, 15, hh, g)
                    ev = Z.evaluate(inst, ch)
                    self.assertGreaterEqual(ev["分值"], -100)
                    self.assertLessEqual(ev["分值"], 100)
                    self.assertEqual(ev["档位"], Z._tier(ev["分值"]))
                    self.assertIn(ev["档位"], GRADES)


class TestContract(unittest.TestCase):
    """§18.1：返回契约、可复算、降级与免责。"""

    def test_result_keys(self) -> None:
        ev = ev_of("EX1")
        self.assertEqual(set(ev), RESULT_KEYS)
        self.assertEqual(ev["术"], "紫微")

    def test_entry_shape(self) -> None:
        ev = ev_of("EX1")
        self.assertGreaterEqual(len(ev["条目"]), 4)
        for e in ev["条目"]:
            self.assertEqual(set(e), ENTRY_KEYS)
            self.assertIsInstance(e["项"], str)
            self.assertTrue(e["项"])
            self.assertIsInstance(e["权重"], int)
            self.assertIn(e["吉凶"], JX)
            self.assertTrue(e["依据"].startswith("docs/02 §"), e["依据"])

    def test_weight_sign_matches_luck(self) -> None:
        for key in EXAMPLES:
            for e in ev_of(key)["条目"]:
                if e["权重"] > 0:
                    self.assertEqual(e["吉凶"], "吉", e["项"])
                elif e["权重"] < 0:
                    self.assertEqual(e["吉凶"], "凶", e["项"])
                else:
                    self.assertEqual(e["吉凶"], "中", e["项"])

    def test_score_is_sum_of_weights(self) -> None:
        """分值口径：Σ条目权重 → clamp（§18.1），保证可手算。"""
        for key in EXAMPLES:
            ev = ev_of(key)
            total = sum(int(e["权重"]) for e in ev["条目"])
            self.assertEqual(ev["分值"], Z._clamp(total), key)

    def test_disclaimer(self) -> None:
        for key in EXAMPLES:
            self.assertIn(Z.DISCLAIMER, ev_of(key)["说明"])
        self.assertIn("非预测", Z.DISCLAIMER)

    def test_no_forbidden_words(self) -> None:
        for key in EXAMPLES:
            blob = json.dumps(ev_of(key), ensure_ascii=False)
            for word in FORBIDDEN:
                self.assertNotIn(word, blob, "出现禁用词 %r" % word)

    def test_deterministic(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        a = Z.evaluate(inst, ch)
        b = Z.evaluate(inst, ch)
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=True),
                         json.dumps(b, ensure_ascii=False, sort_keys=True))

    def test_evaluate_without_result(self) -> None:
        """``result=None`` 时内部现算，结果与传入盘面一致。"""
        inst, ch = chart_of(*EXAMPLES["EX1"])
        self.assertEqual(Z.evaluate(inst, ch)["分值"], Z.evaluate(inst)["分值"])

    def test_options_echo(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        ev = Z.evaluate(inst, ch, {"四化表": "tianxiang_ji",
                                   "庙旺严格度": "loose", "流年斗君": "A"})
        self.assertEqual(ev["口径"]["四化表"], "tianxiang_ji")
        self.assertEqual(ev["口径"]["庙旺严格度"], "loose")
        self.assertEqual(ev["口径"]["流年斗君"], "A")
        self.assertIn("clamp", ev["口径"]["分值口径"])

    def test_options_accepts_describe_dict(self) -> None:
        from wushu.options import Options

        inst, ch = chart_of(*EXAMPLES["EX1"])
        ev = Z.evaluate(inst, ch, Options().describe())
        self.assertEqual(ev["口径"]["四化表"], "quanshu")
        self.assertNotEqual(ev["档位"], "无评估")

    def test_invalid_options_fall_back(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        ev = Z.evaluate(inst, ch, {"四化表": "nope", "庙旺严格度": "weird",
                                   "流年斗君": "Z"})
        self.assertEqual(ev["口径"]["四化表"], "quanshu")
        self.assertEqual(ev["口径"]["庙旺严格度"], "standard")
        self.assertEqual(ev["口径"]["流年斗君"], "B")
        self.assertIn("四化表", ev["口径"])

    def test_bad_data_gives_none_eval(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        bad = [
            {},
            {"命宫": "X"},
            {"命宫": "子"},                      # 缺身宫
            {"命宫": "子", "身宫": "丑"},          # 缺十二宫
            {"命宫": "戌", "身宫": "戌", "十二宫": []},
            dict(ch, 十二宫=[{"P": 0}]),
            dict(ch, 命宫=None),
        ]
        for item in bad:
            ev = Z.evaluate(inst, item)
            self.assertEqual(ev["档位"], "无评估", item)
            self.assertEqual(ev["分值"], 0)
            self.assertGreaterEqual(len(ev["条目"]), 4)
            self.assertEqual(set(ev), RESULT_KEYS)

    def test_normalize_accepts_output(self) -> None:
        """共享层 _normalize 必须认可本模块输出（可复算 + 档位不被改写）。"""
        for key in EXAMPLES:
            ev = ev_of(key)
            low = {k.lower(): v for k, v in ev.items()}
            out = _normalize(low)
            self.assertEqual(out.get("档位"), ev["档位"], key)
            self.assertTrue(out.get("可复算", True), key)


class TestMutagen(unittest.TestCase):
    """§18.4：十天干四化，三口径仅在庚干分岔。"""

    def test_three_tables_agree_when_not_geng(self) -> None:
        for key in ("EX2", "EX3", "EX4"):
            inst, ch = chart_of(*EXAMPLES[key])
            gan = ch["年干支"][0]
            self.assertNotEqual(gan, "庚")
            vals = {tb: Z.evaluate(inst, ch, {"四化表": tb})["分值"]
                    for tb in ("quanshu", "tianfu_ke", "tianxiang_ji")}
            self.assertEqual(len(set(vals.values())), 1, "%s 年干%s 三口径应同分" % (key, gan))

    def test_geng_tables_differ(self) -> None:
        """庚干：quanshu=太阴科/天同忌；tianxiang_ji=天同科/天相忌 ⇒ 分值必须变。"""
        inst, ch = chart_of(*EXAMPLES["EX1"])
        self.assertEqual(ch["年干支"][0], "庚")
        base = Z.evaluate(inst, ch, {"四化表": "quanshu"})
        alt = Z.evaluate(inst, ch, {"四化表": "tianxiang_ji"})
        self.assertNotEqual(base["分值"], alt["分值"])
        base_items = [e["项"] for e in base["条目"]]
        alt_items = [e["项"] for e in alt["条目"]]
        self.assertTrue(any("化科太阴" == i for i in base_items), base_items)
        self.assertTrue(any("化科天同" == i for i in alt_items), alt_items)
        self.assertTrue(any("化忌天同" == i for i in base_items), base_items)
        self.assertTrue(any("化忌天相" == i for i in alt_items), alt_items)

    def test_mutagen_stars_present(self) -> None:
        for key in EXAMPLES:
            inst, ch = chart_of(*EXAMPLES[key])
            names = {s for pa in ch["十二宫"] for s in pa["主星"] + pa["辅星"]}
            for star in ch["四化"].values():
                self.assertIn(star, names, "%s 四化星 %s 不在盘上" % (key, star))

    def test_w_mutagen_shape(self) -> None:
        self.assertEqual(set(Z.W_MUTAGEN), {"化禄", "化权", "化科", "化忌"})
        for kind, row in Z.W_MUTAGEN.items():
            self.assertEqual(set(row), {"命", "四正", "余"})
        self.assertLess(Z.W_MUTAGEN["化忌"]["命"], 0)
        self.assertGreater(Z.W_MUTAGEN["化禄"]["命"], 0)
        self.assertLess(Z.W_MUTAGEN["化忌"]["命"], Z.W_MUTAGEN["化忌"]["四正"])


class TestPatterns(unittest.TestCase):
    """§18.5：传统格局判定（条件全部可判定）。"""

    def test_at_least_ten_patterns(self) -> None:
        self.assertGreaterEqual(len(Z.PATTERN_NAMES), 10)
        self.assertEqual(len(Z.PATTERN_NAMES), 18)
        self.assertEqual(set(Z.PATTERN_NAMES), set(Z.PATTERN_WEIGHTS))
        self.assertTrue(all(w == int(w) for w in Z.PATTERN_WEIGHTS.values()))

    def test_warn_set(self) -> None:
        self.assertIn("火贪格", Z.PATTERN_WARN)
        self.assertIn("刑囚夹印", Z.PATTERN_WARN)
        self.assertIn("命无正曜", Z.PATTERN_WARN)
        self.assertTrue(Z.PATTERN_WARN <= set(Z.PATTERN_NAMES))

    def test_hit_shape_and_weights(self) -> None:
        checked = 0
        for y in (1965, 1978, 1990, 2003):
            for hh in (4, 12, 20):
                inst, ch = chart_of(y, 3, 9, hh, "male")
                for hit in Z.patterns(view_of(ch), ch["四化"], "standard"):
                    self.assertEqual(set(hit), {"名", "条件", "吉凶", "权重", "依据", "待核实"})
                    self.assertIn(hit["名"], Z.PATTERN_WEIGHTS)
                    self.assertEqual(hit["权重"], Z.PATTERN_WEIGHTS[hit["名"]], hit["名"])
                    self.assertIn(hit["吉凶"], JX)
                    self.assertTrue(hit["条件"])
                    self.assertEqual(hit["依据"], "docs/02 §18.5")
                    checked += 1
        self.assertGreater(checked, 0, "扫描样本里一个格局都没命中，判定条件可能过严")

    def test_coverage(self) -> None:
        """多盘扫描至少要命中 10 种不同格局。"""
        seen: set[str] = set()
        for y in range(1960, 2000, 2):
            for hh in (2, 8, 14, 20):
                for g in ("male", "female"):
                    inst, ch = chart_of(y, 5, 11, hh, g)
                    for hit in Z.patterns(view_of(ch), ch["四化"], "standard"):
                        seen.add(hit["名"])
        self.assertGreaterEqual(len(seen), 10, "只命中 %s" % sorted(seen))

    def test_mutually_exclusive(self) -> None:
        for y in range(1960, 2000, 3):
            for hh in (2, 14):
                inst, ch = chart_of(y, 7, 3, hh, "female")
                names = [h["名"] for h in Z.patterns(view_of(ch), ch["四化"], "standard")]
                self.assertFalse("紫府同宫" in names and "紫府朝垣" in names, names)
                self.assertFalse("火贪格" in names and "铃贪格" in names, names)
                self.assertFalse("火铃夹命" in names and "羊刃入命" in names, names)

    def test_standard_implies_loose(self) -> None:
        """标准口径比宽松口径更严：standard 命中的格，loose 也必须命中。"""
        for y in (1970, 1985, 1999):
            inst, ch = chart_of(y, 9, 17, 16, "male")
            v = view_of(ch)
            std = {h["名"] for h in Z.patterns(v, ch["四化"], "standard")}
            loo = {h["名"] for h in Z.patterns(v, ch["四化"], "loose")}
            self.assertTrue(std <= loo, (std, loo))

    def test_pattern_entries_in_result(self) -> None:
        ev = ev_of("EX1")
        names = [e["项"] for e in ev["条目"] if e["项"].startswith("格局·")]
        self.assertGreaterEqual(len(names), 1)
        for e in ev["条目"]:
            if e["项"].startswith("格局·"):
                self.assertTrue(e["依据"].startswith("docs/02 §18.5"))


class TestHoroscope(unittest.TestCase):
    """§18.6：大限 / 流年简评（只判四化落点偏向）。"""

    def test_decadal_before_start(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        self.assertEqual(ch["五行局"], "土五局")
        r = Z.decadal_review(ch, 3)
        self.assertEqual(r["档位"], "无评估")
        self.assertIn("不在任何大限", r["说明"])

    def test_decadal_first_limit_at_ming(self) -> None:
        """起限虚岁 = 局数（5 岁），第一限必在命宫（阳男顺行）。"""
        inst, ch = chart_of(*EXAMPLES["EX1"])
        for age in (5, 9, 14):
            r = Z.decadal_review(ch, age)
            self.assertEqual(r["宫支"], ch["命宫"], age)
            self.assertEqual(r["大限"], (5, 14))
        # 第二限：阳男顺行 → 命宫 +1
        r2 = Z.decadal_review(ch, 15)
        self.assertEqual(r2["宫支"], Z.zhi_of(fix(Z._soul_body(ch)[0] + 1)))

    def test_decadal_shape(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX2"])
        r = Z.decadal_review(ch, 30)
        self.assertIn(r["档位"], {"吉", "中", "凶"})
        self.assertLessEqual(abs(r["分值"]), 20)
        self.assertGreater(len(r["条目"]), 0)
        for e in r["条目"]:
            self.assertEqual(set(e), ENTRY_KEYS)
            self.assertTrue(e["依据"].startswith("docs/02 §18.6"))

    def test_yearly_ming_palace(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        r = Z.yearly_review(ch, "乙亥")
        self.assertEqual(r["宫支"], "亥")
        self.assertEqual(r["流年命宫"], "亥")
        self.assertIn(r["档位"], {"吉", "中", "凶"})

    def test_yearly_bad_input(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        r = Z.yearly_review(ch, "")
        self.assertEqual(r["档位"], "无评估")

    def test_doujun_switches(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        r_a = Z.yearly_review(ch, "丙午", {"流年斗君": "A"})
        r_b = Z.yearly_review(ch, "丙午", {"流年斗君": "B"})
        self.assertNotEqual(r_a["斗君"], r_b["斗君"])
        self.assertIn("方案A", r_a["说明"])
        self.assertIn("方案B", r_b["说明"])

    def test_evaluate_with_targets(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        ev = Z.evaluate(inst, ch, {"目标虚岁": 30, "目标流年": 2026})
        items = [e["项"] for e in ev["条目"]]
        self.assertTrue(any("大限" in i for i in items), items)
        self.assertTrue(any("流年" in i for i in items), items)
        self.assertEqual(ev["分值"], Z._clamp(sum(int(e["权重"]) for e in ev["条目"])))

    def test_no_targets_no_horoscope(self) -> None:
        ev = ev_of("EX1")
        self.assertFalse(any("大限" in e["项"] for e in ev["条目"]))
        self.assertFalse(any("流年" in e["项"] for e in ev["条目"]))


class TestRealExamples(unittest.TestCase):
    """§18.7：三个实测例 + 晚子时例（同时是回归基线）。"""

    def _golden(self, key: str) -> dict:
        inst, ch = chart_of(*EXAMPLES[key])
        ev = Z.evaluate(inst, ch)
        score, tier = GOLDEN[key]
        if score is not None:
            self.assertEqual(ev["分值"], score, "%s 分值变了（要同步 docs §18.7）" % key)
            self.assertEqual(ev["档位"], tier, key)
        return ev

    def test_ex1(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX1"])
        self.assertEqual(ch["年干支"], "庚午")
        self.assertEqual(ch["命宫"], "戌")
        self.assertEqual(ch["身宫"], "戌")
        self.assertEqual(ch["五行局"], "土五局")
        ev = self._golden("EX1")
        self.assertGreaterEqual(len(ev["条目"]), 10)

    def test_ex2(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX2"])
        self.assertEqual(ch["年干支"], "乙丑")
        self.assertEqual(ch["命宫"], "巳")
        self.assertEqual(ch["身宫"], "丑")
        self.assertEqual(ch["五行局"], "金四局")
        self._golden("EX2")

    def test_ex3_leap_month(self) -> None:
        inst, ch = chart_of(*EXAMPLES["EX3"])
        self.assertEqual(ch["年干支"], "丙辰")
        self.assertEqual(ch["命宫"], "午")
        self.assertEqual(ch["身宫"], "寅")
        self.assertEqual(ch["五行局"], "金四局")
        self._golden("EX3")

    def test_ex4_late_zi(self) -> None:
        """晚子时（23:00）按 zi23 口径算次日：农历 25 日 → 26 日（§14.1）。"""
        inst, ch = chart_of(*EXAMPLES["EX4"])
        self.assertEqual(ch["时辰"], "子时")
        self.assertIn("12月26日", str(ch["农历"]).replace("年", "年").replace("月", "月"))
        self._golden("EX4")

    def test_examples_reproducible_by_hand(self) -> None:
        for key in EXAMPLES:
            ev = ev_of(key)
            total = sum(int(e["权重"]) for e in ev["条目"])
            self.assertEqual(ev["分值"], Z._clamp(total), key)
            self.assertEqual(ev["档位"], Z._tier(ev["分值"]), key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
