"""命令行入口：``python -m wushu "2026-11-01 16:27" --lon 116.4``。

口径开关（全部会改变盘面，且一定回显在输出的「口径」段）：

======  ==========================  ==================================================
EXP1    ``--mutagen``               quanshu / tianfu_ke / tianxiang_ji（庚干四化三口径）
EXP2    ``--doujun``                A / B（流年斗君方案）
EXP3    ``--qimen-method``          chaibu / zhirun（+ ``--zhirun-threshold``）
EXP4    ``--day-divide``            zi23 / zi00（晚子时）
—       ``--year-divide``          lichun / zheng（换年）
======  ==========================  ==================================================
"""
from __future__ import annotations

import argparse
import sys

from .options import DOUJUN_SCHEMES, MUTAGEN_TABLE_NAMES, QIMEN_METHODS, Options
from .unified import Moment, render, to_json, unified


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="wushu",
        description="五术同盘：八字 / 梅花 / 六爻 / 紫微 / 奇门 共用一套历法内核（+ 六壬/太乙/玄空）",
        epilog='示例：python -m wushu "2026-11-01 16:27" --lon 116.4 --mutagen tianfu_ke --doujun A',
    )
    p.add_argument("datetime", nargs="+", help='日期时间，如 "2026-11-01 16:27" 或 "20261101 1627"')
    p.add_argument("--tz", type=float, default=8.0, help="时区（小时），默认 8")
    p.add_argument("--lon", type=float, default=120.0, help="经度，用于真太阳时，默认 120（北京时间基准）")
    p.add_argument("--true-solar", action="store_true", help="启用真太阳时（经度差 + 均时差）")
    p.add_argument("--no-eot", action="store_true", help="真太阳时只做经度差、不修正均时差")
    p.add_argument("--gender", choices=["male", "female"], default="male", help="性别（仅大运/小限用）")
    p.add_argument("--day-divide", choices=["zi23", "zi00"], default="zi23",
                   help="zi23=晚子归次日（默认）；zi00=分早晚子时")
    p.add_argument("--year-divide", choices=["lichun", "zheng"], default="lichun",
                   help="lichun=立春换年（默认）；zheng=正月初一换年")
    p.add_argument("--nums", type=int, nargs="+", metavar="N", help="报数起卦（梅花），如 --nums 7 5")
    p.add_argument("--moving", type=int, nargs="+", metavar="L", help="指定动爻（六爻），1–6")
    p.add_argument("--ju", type=int, metavar="N", help="强制奇门局数（1–9，用于两法对照）")
    # ---------------------------------------------------------- 口径包
    p.add_argument("--mutagen", choices=sorted(MUTAGEN_TABLE_NAMES), default="quanshu",
                   help="四化表：" + "；".join(f"{k}={v}" for k, v in MUTAGEN_TABLE_NAMES.items()))
    p.add_argument("--doujun", choices=sorted(DOUJUN_SCHEMES), default="B",
                   help="斗君方案：" + "；".join(f"{k}={v}" for k, v in DOUJUN_SCHEMES.items()))
    p.add_argument("--qimen-method", choices=sorted(QIMEN_METHODS), default="chaibu",
                   help="奇门定局：" + "；".join(f"{k}={v}" for k, v in QIMEN_METHODS.items()))
    p.add_argument("--zhirun-threshold", type=int, default=9, metavar="D",
                   help="置闰法超神阈值（日），仅 --qimen-method zhirun 生效，默认 9")
    p.add_argument("--json", action="store_true", help="输出 JSON 而非文本")
    p.add_argument("--shan", metavar="山", help="坐山（二十四山之一，如 乾）；给了才排玄空宅盘、才评玄空吉凶")
    p.add_argument("--xiang", metavar="向", help="朝向（二十四山之一）；不给则按坐山对宫推导")
    p.add_argument("--no-reading", action="store_true",
                   help="不算解读层（吉凶评估）；黄历仍算，因为它只描述日期不断吉凶")
    p.add_argument("--yao", metavar="V6",
                   help='手动摇卦的六爻值，初爻在前，逗号分隔，如 "6,7,7,8,8,9"（6 老阴 7 少阳 8 少阴 9 老阳）；动爻由 6/9 自动定')
    p.add_argument("--gua", metavar="卦名",
                   help='手动指定六爻本卦，如 "山地剥"（配合 --moving 给动爻）')
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    text = " ".join(args.datetime)
    try:
        options = Options(
            mutagen_table=args.mutagen,
            doujun_scheme=args.doujun,
            qimen_method=args.qimen_method,
            zhirun_threshold=args.zhirun_threshold,
            day_divide=args.day_divide,
            year_divide="lunar" if args.year_divide == "zheng" else "lichun",
            shan=args.shan,
            xiang=args.xiang,
        )
        moment = Moment.parse(
            text, tz=args.tz, lon=args.lon, gender=args.gender,
            true_solar=args.true_solar, apply_eot=not args.no_eot,
            day_divide=args.day_divide, year_divide=args.year_divide,
        )
        yao = None
        if args.yao:
            raw = args.yao.replace("，", ",").replace(" ", ",")
            try:
                yao = [int(x) for x in raw.split(",") if x != ""]
            except ValueError:
                raise ValueError(f"六爻值必须是逗号分隔的数字，收到：{args.yao!r}") from None
        result = unified(moment, nums=args.nums, moving=args.moving,
                         force_ju=args.ju, options=options,
                         reading=not args.no_reading, yao=yao, gua=args.gua)
    except ValueError as exc:
        print(f"输入错误：{exc}", file=sys.stderr)
        return 2
    print(to_json(result) if args.json else render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
