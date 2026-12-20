# -*- coding: utf-8 -*-
"""对枚举产物做独立校验：不信任生成脚本的计数，直接从 CSV 重算。

每条检查都是可证伪的断言；任何一条不过就打印 ✗ 并以非零码退出。
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "src")))

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("  ✓ " if ok else "  ✗ ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(name)


def rows(name: str):
    with io.open(os.path.join(OUT, f"{name}.csv"), encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            yield row


def main() -> None:
    S = json.load(io.open(os.path.join(OUT, "summary.json"), encoding="utf-8"))

    print("\n[1] 行数与 summary 一致")
    for k in ["bazi", "ziwei", "liuyao", "meihua", "qimen", "liuren", "taiyi",
              "xuankong", "almanac"]:
        if k not in S:
            continue
        n = sum(1 for _ in rows(k))
        check(f"{k} 行数 = {n:,}", n == S[k]["实列条数"],
              f"summary 记 {S[k]['实列条数']:,}")

    print("\n[2] 八字：可达标记数 = 日历扫描可达数")
    if "bazi" in S and S["bazi"].get("日历可达"):
        n_ok = sum(1 for r in rows("bazi") if r["日历可达"] == "1")
        check(f"可达 {n_ok:,}", n_ok == S["bazi"]["日历可达"],
              f"应为 {S['bazi']['日历可达']:,}")
        # 独立重算：四柱四列全组合唯一
        uniq = {(r["年柱"], r["月柱"], r["日柱"], r["时柱"]) for r in rows("bazi")}
        check(f"四柱组合唯一 {len(uniq):,}", len(uniq) == 518400)
        # 十神一致性：日干对三干的十神必须查表自洽
        from wushu.core import shishen
        bad = 0
        for i, r in enumerate(rows("bazi")):
            dg = r["日主"]
            if (r["年干十神"] != shishen(dg, r["年柱"][0])
                    or r["月干十神"] != shishen(dg, r["月柱"][0])
                    or r["时干十神"] != shishen(dg, r["时柱"][0])):
                bad += 1
                if bad < 3:
                    print("    不一致：", r)
            if i > 20000:
                break
        check("十神抽样 2 万行自洽", bad == 0, f"不符 {bad}")

    print("\n[3] 紫微：可达标记数与盘面去重")
    if "ziwei" in S and S["ziwei"].get("日历可达"):
        n_ok = sum(1 for r in rows("ziwei") if r["日历可达"] == "1")
        check(f"可达 {n_ok:,}", n_ok == S["ziwei"]["日历可达"],
              f"应为 {S['ziwei']['日历可达']:,}")
        key = {(r["年干支"], r["农历月"], r["农历日"], r["时辰"]) for r in rows("ziwei")}
        check(f"参数组合唯一 {len(key):,}", len(key) == 259200)

    print("\n[4] 六爻：4^6 唯一 + 六冲卦 10 个（文档锚点）")
    if "liuyao" in S:
        vals = [r["爻值"] for r in rows("liuyao")]
        check(f"爻值组合 {len(set(vals)):,}", len(set(vals)) == 4096)
        # 六冲：内外卦三爻全冲 → 由本卦反推
        from wushu.core import TRI, bits_of
        chong = 0
        names = []
        seen = set()
        for r in rows("liuyao"):
            g = r["本卦"]
            if g in seen:
                continue
            seen.add(g)
            # 六冲判定：初四、二五、三六 地支相冲
            zhis = [x[-1] for x in r["纳甲(初→上)"].split(",")]
            ZHI = "子丑寅卯辰巳午未申酉戌亥"
            if all(abs(ZHI.index(zhis[i]) - ZHI.index(zhis[i + 3])) == 6 for i in range(3)):
                chong += 1
                names.append(g)
        check(f"六冲卦 {chong} 个", chong == 10, " ".join(sorted(names)))

    print("\n[5] 梅花：384 唯一（上下卦×动爻）")
    if "meihua" in S:
        key = {(r["上卦"], r["下卦"], r["动爻"]) for r in rows("meihua")}
        check(f"组合 {len(key)}", len(key) == 384)

    print("\n[6] 奇门：18 类 × 60 时柱，且每类每时柱恰好一张")
    if "qimen" in S:
        rows_q = list(rows("qimen"))
        keys = {(r["遁"], r["局"], r["时柱"]) for r in rows_q}
        check(f"唯一 (遁,局,时柱) {len(keys):,}", len(keys) == 1080)
        chk = Counter((r["遁"], r["局"]) for r in rows_q)
        check(f"遁/局类 {len(chk)} 个，各 60 张", len(chk) == 18 and set(chk.values()) == {60},
              f"分类 {sorted(chk.values())[:3]}…")
        per = Counter(r["时柱"] for r in rows_q)
        check(f"每时柱 {len(per)} 种、各 18 张", len(per) == 60 and set(per.values()) == {18})

    print("\n[7] 六壬：8,640 唯一")
    if "liuren" in S:
        key = {(r["日干支"], r["时支"], r["月将"]) for r in rows("liuren")}
        check(f"唯一 {len(key):,}", len(key) == 8640)
        z = Counter(r["宗门"] for r in rows("liuren"))
        check(f"九宗门覆盖 {len(z)} 类", len(z) >= 7, " ".join(f"{k}{v}" for k, v in z.items()))

    print("\n[8] 太乙：720 唯一 + 周期 720")
    if "taiyi" in S:
        rs = list(rows("taiyi"))
        jy = [int(r["积年"]) for r in rs]
        check(f"积年连续 720 个 {len(jy)}", len(jy) == 720 and jy[-1] - jy[0] == 719)
        key = {(r["太岁"], r["太乙宫"], r["计神"], r["文昌位"], r["始击位"],
                r["主算"], r["客算"], r["直使门"]) for r in rs}
        check(f"盘面唯一 {len(key)}", len(key) == 720)

    print("\n[9] 玄空：216 唯一")
    if "xuankong" in S:
        key = {(r["运"], r["坐山"]) for r in rows("xuankong")}
        check(f"运×山 {len(key)}", len(key) == 216)
        y = Counter(r["运"] for r in rows("xuankong"))
        check("每运 24 山", set(y.values()) == {24})

    print("\n[10] 黄历：5,040 唯一 + 二十八宿全覆盖")
    if "almanac" in S:
        rs = list(rows("almanac"))
        key = {(r["日干支"], r["月建"], r["二十八宿"]) for r in rs}
        check(f"唯一 {len(key):,}", len(key) == 5040)
        xiu = {r["二十八宿"] for r in rs}
        check(f"二十八宿 {len(xiu)} 种", len(xiu) == 28)
        jc = Counter(r["建除"] for r in rs)
        check(f"建除十二神 {len(jc)} 种", len(jc) == 12)

    print()
    if FAILS:
        print(f"✗ {len(FAILS)} 项未通过：" + "；".join(FAILS))
        sys.exit(1)
    print("全部校验通过 ✓")


if __name__ == "__main__":
    main()
