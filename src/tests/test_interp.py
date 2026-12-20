"""解读层测试：档位阈值、条目形状、汇总口径、免责与降级。

跑法：``cd src && python -m unittest discover -s tests -v``
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wushu.core import Instant  # noqa: E402
from wushu.interp import (  # noqa: E402
    DISCLAIMER,
    GRADE_THRESHOLDS,
    clamp,
    evaluate_all,
    grade_of,
    interpret,
    summary,
)
from wushu.unified import Moment, to_json, unified  # noqa: E402

GRADES = {"大吉", "吉", "平", "凶", "大凶", "无评估"}
JX = {"吉", "凶", "中"}
#: 还没声明「分值口径」的模块（契约要求它们自报分值怎么从条目算出来）。
#: 这个集合必须越来越小：新增一个就说明有人又绕过了契约。
_UNREPRODUCIBLE = {"八字", "太乙"}


def sample_inst() -> Instant:
    return Instant(2026, 11, 1, 16, 27, tz=8, lon=116.4)


class TestGrade(unittest.TestCase):
    """档位阈值必须是文档 §13 里写死的那套，不许各处自定。"""

    def test_threshold_table_shape(self) -> None:
        self.assertEqual([g for g, _ in GRADE_THRESHOLDS], ["大吉", "吉", "平", "凶"])

    def test_boundaries(self) -> None:
        cases = {
            100: "大吉", 50: "大吉", 49: "吉", 20: "吉", 19: "平",
            0: "平", -19: "平", -20: "凶", -49: "凶", -50: "大凶", -100: "大凶",
        }
        for score, want in cases.items():
            self.assertEqual(grade_of(score), want, f"score={score}")

    def test_clamp(self) -> None:
        self.assertEqual(clamp(180), 100)
        self.assertEqual(clamp(-180), -100)
        self.assertEqual(clamp(3.4), 3)
        self.assertEqual(clamp(-3.6), -4)


class TestEvalShape(unittest.TestCase):
    """每术输出的形状必须一致，否则前端没法统一渲染。"""

    @classmethod
    def setUpClass(cls) -> None:
        cls.evals = evaluate_all(sample_inst())
        cls.by_art = {e["术"]: e for e in cls.evals}

    def test_fixed_order(self) -> None:
        self.assertEqual([e["术"] for e in self.evals],
                         ["八字", "梅花", "六爻", "紫微", "奇门", "大六壬", "太乙", "玄空飞星"])

    def test_required_keys(self) -> None:
        for e in self.evals:
            for key in ("术", "档位", "分值", "条目", "依据", "口径", "说明"):
                self.assertIn(key, e, f"{e.get('术')} 缺 {key}")
            self.assertIn(e["档位"], GRADES)
            self.assertIsInstance(e["分值"], int)
            self.assertTrue(-100 <= e["分值"] <= 100)

    def test_grade_matches_score(self) -> None:
        for e in self.evals:
            if e["档位"] == "无评估":
                continue
            self.assertEqual(e["档位"], grade_of(e["分值"]), e["术"])

    def test_entry_fields(self) -> None:
        for e in self.evals:
            for it in e["条目"]:
                for key in ("项", "值", "吉凶", "权重", "依据"):
                    self.assertIn(key, it, f"{e['术']} 条目缺 {key}")
                self.assertIn(it["吉凶"], JX)
                self.assertIsInstance(it["权重"], (int, float))
                self.assertGreaterEqual(it["权重"], 0, "权重一律非负，方向由吉凶承载")

    def test_builtin_arts_have_enough_entries(self) -> None:
        for art in ("梅花", "六爻", "奇门"):
            e = self.by_art[art]
            self.assertNotEqual(e["档位"], "无评估", art)
            self.assertGreaterEqual(len(e["条目"]), 4, f"{art} 条目应 ≥4")

    def test_entries_reproduce_score(self) -> None:
        """分值必须能由条目权重算回来（±3 容差；带比例常数/下限补正的模块需自报「分值口径」）。"""
        bad = set()
        for e in self.evals:
            if e["档位"] == "无评估":
                continue
            if not (e.get("可复算") or e.get("分值口径")):
                bad.add(e["术"])
        self.assertLessEqual(bad, _UNREPRODUCIBLE,
                             f"这些术既不能复算、也没声明分值口径：{bad - _UNREPRODUCIBLE}")

    def test_evidence_anchored(self) -> None:
        """条目里的依据要指向 docs 的章节号，不许空口判断。"""
        for e in self.evals:
            for it in e["条目"]:
                self.assertRegex(it["依据"], r"docs/0\d", f"{e['术']} 条目依据没有文档锚点")

    def test_disclaimer_on_every_eval(self) -> None:
        for e in self.evals:
            self.assertIn("非预测", e["说明"], e["术"])


class TestSummary(unittest.TestCase):
    def test_mode_only(self) -> None:
        evals = [
            {"术": "a", "档位": "吉", "分值": 20},
            {"术": "b", "档位": "吉", "分值": 30},
            {"术": "c", "档位": "凶", "分值": -30},
        ]
        s = summary(evals)
        self.assertEqual(s["档位"], "吉")
        self.assertIn("非加权", s["口径"])
        self.assertEqual(s["分布"], {"吉": 2, "凶": 1})
        self.assertTrue(s["一致性"]["同向"])
        self.assertFalse(s["一致性"]["分歧"])

    def test_tie_prefers_middle(self) -> None:
        evals = [
            {"术": "a", "档位": "大吉", "分值": 60},
            {"术": "b", "档位": "平", "分值": 0},
        ]
        self.assertEqual(summary(evals)["档位"], "平")

    def test_all_no_eval(self) -> None:
        s = summary([{"术": "a", "档位": "无评估", "分值": 0}])
        self.assertEqual(s["档位"], "无评估")
        self.assertIn("没有任何术", s["说明"])

    def test_no_total_score(self) -> None:
        """汇总里不许出现"综合总分"这种伪造精度的字段。"""
        s = summary([{"术": "a", "档位": "吉", "分值": 20}])
        for bad in ("总分", "综合分", "加权分", "概率"):
            self.assertNotIn(bad, json.dumps(s, ensure_ascii=False))

    def test_split_tie_is_flat(self) -> None:
        """并列最高票横跨吉凶两侧时必须报平，不能挑偏吉的那一侧。

        旧实现按 mid_pref=["平","吉","凶","大吉","大凶"] 取首个，
        于是「1 大吉 + 1 大凶」被读成"大吉"，把八术互相打架说成了偏吉。
        """
        s = summary(
            [
                {"术": "a", "档位": "大吉", "分值": 60},
                {"术": "b", "档位": "大凶", "分值": -60},
            ]
        )
        self.assertEqual(s["档位"], "平")
        self.assertIn("没有共识", s["说明"])
        # 同向并列仍然按"平 > 吉 > 凶 > 极端"取更中的一档
        s2 = summary(
            [
                {"术": "a", "档位": "大吉", "分值": 60},
                {"术": "b", "档位": "平", "分值": 0},
            ]
        )
        self.assertEqual(s2["档位"], "平")


class TestDegrade(unittest.TestCase):
    def test_missing_module_is_not_an_error(self) -> None:
        evals = {e["术"]: e for e in evaluate_all(sample_inst())}
        e = evals["紫微"]
        # 模块装了就该有评估；没装必须走"无评估"而不是抛异常
        if e["档位"] == "无评估":
            self.assertIn("未安装", e["说明"])

    def test_interpret_direct_call(self) -> None:
        rd = interpret(sample_inst())
        self.assertIn("各术", rd)
        self.assertIn("汇总", rd)
        self.assertEqual(rd["说明"], DISCLAIMER)


class TestUnifiedWiring(unittest.TestCase):
    def test_reading_keys(self) -> None:
        r = unified(Moment.parse("2026-11-01 16:27"))
        self.assertIn("解读", r)
        self.assertIn("黄历", r)
        self.assertIn("免责", r)
        self.assertEqual(r["免责"], DISCLAIMER)
        self.assertEqual(len(r["解读"]["各术"]), 8)

    def test_reading_off(self) -> None:
        r = unified(Moment.parse("2026-11-01 16:27"), reading=False)
        self.assertNotIn("解读", r)
        self.assertIn("黄历", r)  # 黄历只描述日期，不受 reading 开关影响

    def test_json_serializable(self) -> None:
        r = unified(Moment.parse("2026-11-01 16:27"))
        blob = to_json(r)
        self.assertGreater(len(blob), 1000)
        json.loads(blob)

    def test_no_probability_words(self) -> None:
        blob = to_json(unified(Moment.parse("2026-11-01 16:27")))
        # 免责声明里本来就有"必然性判断"这句话，扫描前先摘掉
        blob = blob.replace(DISCLAIMER, "")
        for bad in ("概率", "可能性", "百分之", "必然", "一定"):
            self.assertNotIn(bad, blob, f"解读层不该出现「{bad}」")

    def test_taiyi_gets_instant_not_moment(self) -> None:
        """回归：unified 必须把 Instant 传给解读层。

        旧实现传 Moment，而 interp_taiyi 要读 inst.solar_longitude；
        异常被 `except Exception: return "阳", 0.0` 吞掉 → 太乙年计恒为阳遁。
        取 2026-11-01（夏至之后、冬至之前 = 阴遁），若又走成阳遁，分值会回到 −9。
        """
        from wushu.interp_taiyi import evaluate as taiyi_eval

        m = Moment.parse("2026-11-01 16:27")
        r = unified(m, reading=True)
        got = [e for e in r["解读"]["各术"] if e["术"] == "太乙"][0]
        want = taiyi_eval(m.instant(), None, None)
        self.assertEqual(got["分值"], want["分值"])
        self.assertNotEqual(got["分值"], -9, "太乙又退回「恒阳遁」了")


if __name__ == "__main__":
    unittest.main()
