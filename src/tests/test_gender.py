# -*- coding: utf-8 -*-
"""性别必须真的走到推运规则里（回归：曾经所有 Instant 都被当成男命）。

背景：``arts.dayun()`` 用 ``getattr(inst, "gender", "male")`` 取性别，而
``core.Instant`` 原本没有 gender 字段 —— 于是"按 Instant 排盘"永远按男命顺逆，
阳年女/阴年男的**顺逆反转走不到**，界面上选了性别也没用。
现在 gender 是 ``Instant`` 的字段（带别名归一），本文件守住三件事：

1. 别名归一（男/女/M/F 都收）；
2. 非法值抛 ValueError（不静默降级）；
3. 男女的**大运方向确实相反**，而四柱本身**不受性别影响**。
"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wushu.core import Instant  # noqa: E402
from wushu.unified import Moment, unified  # noqa: E402


class TestGenderField(unittest.TestCase):
    def test_default_is_male(self):
        self.assertEqual(Instant(2026, 11, 1).gender, "male")

    def test_aliases(self):
        for raw in ("male", "M", "m", "男"):
            self.assertEqual(Instant(2026, 11, 1, gender=raw).gender, "male", raw)
        for raw in ("female", "F", "f", "女"):
            self.assertEqual(Instant(2026, 11, 1, gender=raw).gender, "female", raw)

    def test_invalid_raises(self):
        for raw in ("x", "", "男女", 1, None):
            with self.assertRaises((ValueError, AttributeError, TypeError), msg=repr(raw)):
                Instant(2026, 11, 1, gender=raw)

    def test_moment_carries_gender_into_instant(self):
        self.assertEqual(Moment.parse("1990-01-01 12:00", gender="female").instant().gender, "female")


class TestGenderReachesDayun(unittest.TestCase):
    """1990-01-01 12:00 上海：庚午年（阳年），男顺女逆。"""

    def _dayun(self, gender):
        r = unified(Moment.parse("1990-01-01 12:00", lon=121.47, gender=gender))
        return r["五术"]["八字"]["大运"]

    def test_pillars_unaffected_by_gender(self):
        m = unified(Moment.parse("1990-01-01 12:00", lon=121.47, gender="male"))
        f = unified(Moment.parse("1990-01-01 12:00", lon=121.47, gender="female"))
        four = ("年柱", "月柱", "日柱", "时柱")
        self.assertEqual([m["内核"][k] for k in four], [f["内核"][k] for k in four])

    def test_direction_is_opposite(self):
        from wushu.core import gz_index

        def seq(gender):
            return [s["干支"] for s in self._dayun(gender)["大运"]]

        def steps(names):
            idx = [gz_index(n[0], n[1]) for n in names]
            return [(b - a) % 60 for a, b in zip(idx, idx[1:])]

        male, female = seq("male"), seq("female")
        self.assertTrue(male and female)
        self.assertNotEqual(male[0], female[0])          # 首步必然不同
        # 大运是六十甲子的连续步进：顺行每步 +1，逆行每步 -1（模 60 即 59）
        self.assertEqual(set(steps(male)), {59}, male)   # 逆行
        self.assertEqual(set(steps(female)), {1}, female)  # 顺行
        # 同一出生时刻的顺逆由「年干阴阳 + 性别」决定，方向必须相反
        self.assertEqual(set(steps(male)) | set(steps(female)), {1, 59})

    def test_bazi_eval_does_not_depend_on_gender(self):
        """评分条目按四柱与月令判定，性别只影响大运段，不该改总分。"""
        m = unified(Moment.parse("1990-01-01 12:00", lon=121.47, gender="male"),
                    reading=True)["解读"]["各术"]
        f = unified(Moment.parse("1990-01-01 12:00", lon=121.47, gender="female"),
                    reading=True)["解读"]["各术"]
        mb = next(e for e in m if e["术"] == "八字")
        fb = next(e for e in f if e["术"] == "八字")
        self.assertEqual(mb["分值"], fb["分值"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
