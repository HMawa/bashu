"""六爻「手动起卦」回归（docs/01 §3 + unified 接线）。

覆盖三件事：① 六爻值 → 本卦/动爻/变卦 的映射；② 手动起卦后全盘仍自洽
（其余七术不受影响、交叉校验降级为"差异"而非"告警"）；③ 非法输入必须抛错，
不许静默退回时间法。
"""

from __future__ import annotations

import unittest

from wushu.arts import liuyao
from wushu.cli import build_parser
from wushu.core import Instant
from wushu.unified import Moment, unified

INST = Instant(2026, 11, 1, 16, 27, tz=8, lon=116.4)


class TestYaoMapping(unittest.TestCase):
    def test_liuyao_values_map_to_gua(self) -> None:
        """6/9 动、7/8 静；奇数为阳、偶数为阴。"""
        r = liuyao(INST, lines=[6, 7, 7, 8, 8, 9])
        self.assertEqual(r["本卦"], "山风蛊")
        self.assertEqual(r["动爻"], [1, 6])
        self.assertEqual(r["变卦"]["卦名"], "地天泰")
        self.assertEqual(r["爻值"], [6, 7, 7, 8, 8, 9])
        self.assertEqual(r["起卦方式"], "手动")

    def test_all_old_yang_flips_to_kun(self) -> None:
        """六爻皆老阳（9）→ 乾为天，六爻全动 → 变坤为地。"""
        r = liuyao(INST, lines=[9] * 6)
        self.assertEqual(r["本卦"], "乾为天")
        self.assertEqual(r["动爻"], [1, 2, 3, 4, 5, 6])
        self.assertEqual(r["变卦"]["卦名"], "坤为地")
        self.assertEqual([ln["爻"] for ln in r["六爻"]], ["阳"] * 6)

    def test_all_old_yin_flips_to_qian(self) -> None:
        r = liuyao(INST, lines=[6] * 6)
        self.assertEqual(r["本卦"], "坤为地")
        self.assertEqual(r["变卦"]["卦名"], "乾为天")
        self.assertEqual([ln["爻"] for ln in r["六爻"]], ["阴"] * 6)

    def test_quiet_hexagram_has_no_bian(self) -> None:
        """全是少阳（7）→ 无动爻 → 无变卦（不是"变回自己"）。"""
        r = liuyao(INST, lines=[7] * 6)
        self.assertEqual(r["本卦"], "乾为天")
        self.assertEqual(r["动爻"], [])
        self.assertIsNone(r["变卦"])

    def test_explicit_moving_overrides_auto(self) -> None:
        """只报动爻、不报老阴老阳时，以显式 moving 为准。"""
        r = liuyao(INST, lines=[7, 7, 7, 7, 7, 7], moving=[6])
        self.assertEqual(r["动爻"], [6])
        self.assertEqual(r["变卦"]["卦名"], "泽天夬")

    def test_gua_name_mode_matches_manual_values(self) -> None:
        """报卦名 + 动爻 与 报六爻值 必须给出同一个盘（牡丹占：天风姤五爻动 → 火风鼎）。"""
        a = liuyao(INST, gua="天风姤", moving=[5])
        # 天风姤 = 乾上（阳阳阳）巽下（阴阳阳）→ 初爻起：8 7 7 7 7 7
        b = liuyao(INST, lines=[8, 7, 7, 7, 7, 7], moving=[5])
        self.assertEqual(a["本卦"], "天风姤")
        self.assertEqual(a["变卦"]["卦名"], "火风鼎")
        self.assertEqual(a["本卦"], b["本卦"])
        self.assertEqual(a["变卦"]["卦名"], b["变卦"]["卦名"])
        # 世应、纳甲、六亲必须同（同一卦的装卦结果与起卦方式无关）
        for key in ("宫", "世爻", "应爻"):
            self.assertEqual(a[key], b[key], key)
        self.assertEqual([ln["干支"] for ln in a["六爻"]],
                         [ln["干支"] for ln in b["六爻"]])

    def test_time_mode_unchanged(self) -> None:
        """不给 lines/gua 时行为不变（2026-11-01 16:27 → 山地剥 六爻动）。"""
        r = liuyao(INST)
        self.assertEqual(r["起卦方式"], "时间法")
        self.assertEqual(r["本卦"], "山地剥")
        self.assertEqual(r["动爻"], [6])
        self.assertIsNone(r["爻值"])


class TestManualErrors(unittest.TestCase):
    def test_wrong_length(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            liuyao(INST, lines=[7, 8, 9])
        self.assertIn("6 个值", str(ctx.exception))

    def test_bad_values(self) -> None:
        for bad in ([1, 2, 3, 4, 5, 6], [7, 7, 7, 7, 7, 10], [0, 7, 7, 7, 7, 7]):
            with self.assertRaises(ValueError, msg=str(bad)):
                liuyao(INST, lines=bad)

    def test_unknown_bit_source(self) -> None:
        with self.assertRaises(ValueError):
            liuyao(INST, bit_source="coins")


class TestUnifiedManual(unittest.TestCase):
    def setUp(self) -> None:
        self.m = Moment.parse("2026-11-01 16:27", lon=116.4)
        self.auto = unified(self.m, reading=True)
        self.manual = unified(self.m, yao=[6, 7, 7, 8, 8, 9], reading=True)

    def test_only_liuyao_changes(self) -> None:
        """手动起卦只改六爻；其余七术必须逐字节不变。"""
        for art in ("八字", "梅花", "紫微", "奇门", "大六壬", "太乙", "玄空飞星"):
            self.assertEqual(self.auto["五术"][art], self.manual["五术"][art], art)
        self.assertNotEqual(self.auto["五术"]["六爻"]["本卦"],
                            self.manual["五术"]["六爻"]["本卦"])

    def test_cross_check_degrades_to_diff(self) -> None:
        """不同源是口径不是 bug：必须是"差异"，绝不能是"告警"。"""
        items = {c["项"]: c for c in self.manual["交叉校验"]}
        self.assertIn("起卦口径", items)
        self.assertEqual(items["起卦口径"]["状态"], "差异")
        self.assertIn("手动", items["起卦口径"]["说明"])
        self.assertNotIn("起卦一致", items)
        self.assertFalse([c for c in self.manual["交叉校验"] if c["状态"] == "告警"])

    def test_reading_reflects_manual_chart(self) -> None:
        """解读层的六爻档位必须跟着手动盘走（不能还按时间法的盘打分）。"""
        got = [e for e in self.manual["解读"]["各术"] if e["术"] == "六爻"][0]
        want = [e for e in self.auto["解读"]["各术"] if e["术"] == "六爻"][0]
        self.assertNotEqual(got["分值"], want["分值"])

    def test_gua_mode_equals_yao_mode(self) -> None:
        a = unified(self.m, gua="山风蛊", moving=[1, 6], reading=False)
        b = unified(self.m, yao=[6, 7, 7, 8, 8, 9], reading=False)
        self.assertEqual(a["五术"]["六爻"]["本卦"], b["五术"]["六爻"]["本卦"])
        self.assertEqual(a["五术"]["六爻"]["动爻"], b["五术"]["六爻"]["动爻"])


class TestCliParsing(unittest.TestCase):
    def test_yao_arg(self) -> None:
        args = build_parser().parse_args(["2026-11-01 16:27", "--yao", "6,7,7,8,8,9"])
        self.assertEqual(args.yao, "6,7,7,8,8,9")

    def test_gua_arg(self) -> None:
        args = build_parser().parse_args(
            ["2026-11-01 16:27", "--gua", "天风姤", "--moving", "5"])
        self.assertEqual(args.gua, "天风姤")
        self.assertEqual(args.moving, [5])


if __name__ == "__main__":
    unittest.main()
