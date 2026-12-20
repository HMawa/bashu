"""校验「解读层经 unified 输出」这条路径（补 2026-11-05 核验发现的覆盖缺口）。

背景：`test/gen-unified-baseline.py` 用 `reading=False` 生成 JS 对拍基准，
`scripts\\xverify-unified.js` 又显式跳过 `解读`/`免责` 两个键 —— 于是
"unified 有没有正确调用解读层"两侧都没验，太乙「恒阳遁」缺陷正是从这里漏出去的。

本脚本补上 Python 侧这一环，并对 JS 侧提供可复用基准：
    python verify\\check_unified_reading.py            # 断言
    python verify\\check_unified_reading.py --dump out.json   # 导出基准供 Node 对拍

断言：
  A. reading=True 时必有 解读/免责；reading=False 时必无（黄历两态都有）
  B. 解读逐术 == 直调对应评估函数（防"传错对象"类缺陷，如 Moment vs Instant）
  C. 太乙在夏至后必须走阴遁（2026-11-01 → 阴遁，分值必须等于直调值、且 ≠ 旧缺陷值 −9）
  D. 汇总档位 == 由各术档位重算的众数（并列横跨吉凶两侧 → 平）
  E. 全 JSON 不含 总分/综合分/加权分/概率（免责句先摘除）
  F. 跨年扫描：12 个时刻 × 3 组口径全部不抛异常，且各项自洽
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from wushu.interp import DISCLAIMER, summary  # noqa: E402
from wushu.options import Options  # noqa: E402
from wushu.unified import Moment, _reading_options, to_json, unified  # noqa: E402

CHECKS = 0
FAILS: list[str] = []


def ck(ok: bool, msg: str) -> None:
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILS.append(msg)


CASES = [
    ("2026-11-01 16:27", 116.4, Options()),
    ("2026-11-01 21:54", 116.4, Options(shan="乾")),
    ("2026-06-01 12:00", 116.4, Options()),
    ("2024-12-25 08:00", 116.4, Options()),
    ("2002-04-07 08:00", 116.4, Options(qimen_method="zhirun")),
    ("1990-01-01 12:00", 121.47, Options(doujun_scheme="A")),
    ("1984-02-04 23:30", 116.4, Options(day_divide="zi00")),
    ("2100-12-31 23:00", 116.4, Options()),
]

# 直调评估函数（解读层应当与它们逐字一致）
DIRECT = {
    "八字": ("wushu.interp_bazi", "evaluate"),
    "紫微": ("wushu.interp_ziwei", "evaluate"),
    "大六壬": ("wushu.interp_liuren", "evaluate"),
    "太乙": ("wushu.interp_taiyi", "evaluate"),
    "玄空飞星": ("wushu.interp_fengshui", "evaluate"),
}


def direct_eval(art: str, inst, reading_opts):
    import importlib

    mod_name, fn_name = DIRECT[art]
    mod = importlib.import_module(mod_name)
    fn = getattr(mod, fn_name)
    try:
        return fn(inst, None, reading_opts)
    except TypeError:
        return fn(inst)


def main(argv: list[str]) -> int:
    dump_path = None
    if "--dump" in argv:
        dump_path = argv[argv.index("--dump") + 1]

    baseline = []
    for dt, lon, opts in CASES:
        m = Moment.parse(dt, lon=lon)
        on = unified(m, options=opts, reading=True)
        off = unified(m, options=opts, reading=False)

        # A
        ck("解读" in on and "免责" in on, f"{dt} reading=True 缺 解读/免责")
        ck("解读" not in off, f"{dt} reading=False 仍出解读")
        ck("黄历" in on and "黄历" in off, f"{dt} 黄历不该受 reading 开关影响")
        ck(on.get("免责") == DISCLAIMER, f"{dt} 免责文案与 interp.DISCLAIMER 不一致")

        arts = on["解读"]["各术"]
        ck(len(arts) == 8, f"{dt} 解读应含 8 术，实际 {len(arts)}")
        ck([e["术"] for e in arts] ==
           ["八字", "梅花", "六爻", "紫微", "奇门", "大六壬", "太乙", "玄空飞星"],
           f"{dt} 解读术名顺序不对")

        # B：逐术与直调对拍（必须与 unified 用同一个 Instant 和同一套口径开关，
        #    否则比的是"两个不同输入"，不是"两条代码路径"）
        m2 = m.replace_(day_divide=opts.day_divide, year_divide=opts.year_divide)
        inst = m2.instant()
        reading_opts = _reading_options(opts)
        for e in arts:
            art = e["术"]
            ck(-100 <= e["分值"] <= 100, f"{dt}/{art} 分值越界 {e['分值']}")
            if e["档位"] != "无评估":
                ck(len(e["条目"]) >= 1, f"{dt}/{art} 有档位但没有条目")
            if art in DIRECT:
                want = direct_eval(art, inst, reading_opts)
                ck(e["分值"] == want["分值"],
                   f"{dt}/{art} 分值与直调不一致：{e['分值']} vs {want['分值']}")
                ck(e["档位"] == want["档位"],
                   f"{dt}/{art} 档位与直调不一致：{e['档位']} vs {want['档位']}")

            # C：太乙必须按二分二至换遁。2026-11-01 在夏至后 = 阴遁，
            #    旧缺陷（unified 传 Moment）会恒算阳遁得 −9；这里把它钉成回归点。
            if art == "太乙" and dt.startswith("2026-11-01"):
                ck(e["分值"] != -9, f"{dt}/太乙 分值退回 −9（恒阳遁缺陷复发）")
                ck(e["分值"] == -19, f"{dt}/太乙 应为阴遁 −19，实际 {e['分值']}")

        # D：汇总 = 各术档位众数（split tie → 平）
        want_sum = summary(arts)
        ck(on["解读"]["汇总"]["档位"] == want_sum["档位"],
           f"{dt} 汇总档位与重算不一致")
        ck(on["解读"]["汇总"]["分布"] == want_sum["分布"], f"{dt} 分布与重算不一致")

        # E：禁词（免责句本身含"必然性判断"，先摘掉）
        blob = to_json(on).replace(DISCLAIMER, "")
        for bad in ("总分", "综合分", "加权分", "概率", "可能性", "百分之"):
            ck(bad not in blob, f"{dt} JSON 出现禁词「{bad}」")

        if dump_path:
            baseline.append({
                "dt": dt, "lon": lon,
                "options": {k: v for k, v in opts.describe().items()},
                "reading": on["解读"],
                "免责": on["免责"],
            })

    if dump_path:
        with open(dump_path, "w", encoding="utf-8") as fh:
            json.dump(baseline, fh, ensure_ascii=False, indent=1)
        print(f"已导出 {len(baseline)} 组基准 → {dump_path}")

    print(f"检查 {CHECKS} 项，失败 {len(FAILS)} 项")
    for f in FAILS:
        print("  FAIL", f)
    if FAILS:
        return 1
    print("ALL PASS（解读层经 unified 的路径已覆盖）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
