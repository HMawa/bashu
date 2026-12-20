"""坐向口径（玄空飞星）回归：Options.shan/xiang → unified → 解读层出真档位。

玄空飞星没有坐向就排不出宅盘，因此解读层只能给「无评估」。这条链路是
"用户填不填坐向"到"能不能出吉凶"的唯一通道，单独测。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wushu.options import DEFAULT_OPTIONS, Options, SHAN24  # noqa: E402
from wushu.unified import Moment, unified  # noqa: E402

WHEN = "2026-11-01 16:27"


def _arts(options: Options | None = None) -> dict:
    res = unified(Moment.parse(WHEN, lon=116.4), options=options)
    return {e["术"]: e for e in res["解读"]["各术"]}


class TestShanXiangOption(unittest.TestCase):
    def test_default_has_no_shan(self) -> None:
        self.assertIsNone(DEFAULT_OPTIONS.shan)
        self.assertIsNone(DEFAULT_OPTIONS.xiang)
        self.assertIn("未提供坐向", str(DEFAULT_OPTIONS.describe()["坐向说明"]))

    def test_shan_accepts_suffix_form(self) -> None:
        self.assertEqual(Options(shan="乾山").shan, "乾")
        self.assertEqual(Options(xiang="巽向").xiang, "巽")

    def test_all_24_shan_accepted(self) -> None:
        self.assertEqual(len(SHAN24), 24)
        for s in SHAN24:
            self.assertEqual(Options(shan=s).shan, s)

    def test_bad_shan_rejected(self) -> None:
        for bad in ("错", "乾乾乾", "N", 123):
            with self.assertRaises((ValueError, TypeError), msg=bad):
                Options(shan=bad)  # type: ignore[arg-type]

    def test_describe_echoes_shan(self) -> None:
        d = Options(shan="乾").describe()
        for key in ("坐山", "朝向", "坐向说明"):
            self.assertIn(key, d)
        self.assertEqual(d["坐山"], "乾")


class TestFengshuiGradingNeedsShan(unittest.TestCase):
    def test_without_shan_is_no_eval(self) -> None:
        e = _arts()["玄空飞星"]
        self.assertEqual(e["档位"], "无评估")
        self.assertTrue(e["条目"], "无评估也该给出参考条目，方便看它为什么不出档位")

    def test_with_shan_gives_grade(self) -> None:
        e = _arts(Options(shan="乾"))["玄空飞星"]
        self.assertNotEqual(e["档位"], "无评估")
        self.assertLessEqual(abs(e["分值"]), 100)
        self.assertGreaterEqual(len(e["条目"]), 4)

    def test_shan_does_not_change_other_arts(self) -> None:
        base = _arts()
        with_shan = _arts(Options(shan="乾"))
        for art in ("八字", "梅花", "六爻", "紫微", "奇门", "大六壬", "太乙"):
            if art not in base:
                continue
            self.assertEqual(base[art]["分值"], with_shan[art]["分值"], art)

    def test_xiang_derived_when_absent(self) -> None:
        a = _arts(Options(shan="乾"))
        b = _arts(Options(shan="乾", xiang="巽"))
        # 乾山对宫即巽向；显式给与自动推导必须同盘
        self.assertEqual(a["玄空飞星"]["分值"], b["玄空飞星"]["分值"])


if __name__ == "__main__":
    unittest.main()
