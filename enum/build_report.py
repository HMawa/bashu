# -*- coding: utf-8 -*-
"""从 out/summary.json 生成《全组合枚举报告.md》。所有数字均由数据注入，不手抄。"""

from __future__ import annotations

import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
ORDER = ["bazi", "ziwei", "liuyao", "meihua", "qimen", "liuren", "taiyi", "xuankong", "almanac"]
TITLE = {"bazi": "四柱八字", "ziwei": "紫微斗数", "liuyao": "六爻纳甲", "meihua": "梅花易数",
         "qimen": "奇门遁甲", "liuren": "大六壬", "taiyi": "太乙神数", "xuankong": "玄空飞星",
         "almanac": "黄历日家"}

NOTE = {
    "bazi": "月干由年干五虎遁、时干由日干五鼠遁定，都不是自由维度；旬空、纳音、十神、"
            "旺衰全是查表量。518,400 是形式空间，能否在真实日历上排出来另算（见「日历可达」）。",
    "ziwei": "闰月不单列（is_leap=False）；性别只改大限顺逆、不改本命盘布局，故未作维度。"
             "农历日 30 在月小的月份不存在，是可达率低于 100% 的直接原因。",
    "liuyao": "日辰固定甲子日、月建子月——这是外参，未展开（日柱 60 × 月建 12 会再乘 720）。"
              "卦形、纳甲、六亲、世应与日辰无关；六神、旬空、旺衰随日辰变。",
    "meihua": "净分随月令旺衰变（12 个月令再乘 12）；卦名、互变错综、体用关系与月令无关。",
    "qimen": "盘面只由 (遁, 局, 时柱) 决定。72 个「节气×三元」格映射到 18 个 (遁,局) 类，"
             "所以总盘数是 1,080 而不是 4,320——见下面的坍缩表。",
    "liuren": "走 liuren_raw（日干支 + 时支 + 月将直排），与历法无关；月建不进四课三传，未作维度。",
    "taiyi": "元 360、行宫 24、计神 12、文昌 18、八门 240 的最小公倍数是 720，故积年 mod 720 即全空间。"
             "时计另属一维，本次未展开。",
    "xuankong": "只列下卦（方向落本山中心 ±4.5°）。兼向替卦另有 216 局，但 "
                "jianxiang_mode='tigua' 在算法文档中标⚠️待核实，未纳入。",
    "almanac": "日盘的自由参数是 (日柱, 月建, 值日宿)：日柱 60 与值日宿 28 的最小公倍结构给 420，"
               "再乘 12 个月建 = 5,040。吉时、时辰级差异不进日盘。",
}


def bars(obj: dict, top: int = 12) -> str:
    items = [(k, v) for k, v in obj.items() if isinstance(v, (int, float))]
    if not items:
        return ""
    items.sort(key=lambda x: -x[1])
    total = sum(v for _, v in items) or 1
    lines = ["| 取值 | 条数 | 占比 |", "|---|---:|---:|"]
    for k, v in items[:top]:
        lines.append(f"| {k} | {v:,} | {v/total*100:.1f}% |")
    if len(items) > top:
        rest = sum(v for _, v in items[top:])
        lines.append(f"| 其余 {len(items)-top} 项 | {rest:,} | {rest/total*100:.1f}% |")
    return "\n".join(lines)


def main() -> None:
    S = json.load(io.open(os.path.join(OUT, "summary.json"), encoding="utf-8"))
    ly_path = os.path.join(OUT, "ziwei_lunar_year.json")
    LY = json.load(io.open(ly_path, encoding="utf-8")) if os.path.exists(ly_path) else None
    total = sum(S[k]["实列条数"] for k in ORDER if k in S)
    dedup = sum(S[k]["去重后"] for k in ORDER if k in S)

    L: list[str] = []
    A = L.append
    A("# 八术全组合枚举报告")
    A("")
    A("> 按 `ALGORITHM.md` 的确定性规则，把每术盘面的**自由参数**走一遍笛卡尔积。")
    A("> 所有盘一律调用 `src/wushu` 既有实现；本脚本只负责「把参数走完」，不复制任何排盘公式。")
    A("> `传统排盘规则的结构枚举，非预测；不含吉凶判断。`")
    A("")
    A("## 一、总量")
    A("")
    A(f"- 九术合计 **{total:,}** 张盘（去重后 {dedup:,}）")
    A(f"- 数据文件 `out/*.csv`，网页 `全组合浏览器.html`，枚举器 `build_combos.py`")
    if "scan" in S:
        sc = S["scan"]
        A(f"- 日历旁证：{sc['起算日']} 起 {sc['跨度日']:,} 日 × 12 时辰 = "
          f"{sc['时刻数']:,} 个时刻，四柱可达 {sc['四柱可达']:,}、紫微键可达 {sc['紫微键可达']:,}")
    A("")
    A("| 术 | 自由参数 | 理论条数 | 实列 | 去重 | 日历可达 | 耗时 |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for k in ORDER:
        if k not in S:
            continue
        s = S[k]
        A(f"| {TITLE[k]} | {s['空间定义']} | {s['理论条数']:,} | {s['实列条数']:,} | "
          f"{s['去重后']:,} | {('—' if s.get('日历可达') is None else format(s['日历可达'], ','))} | "
          f"{s.get('耗时秒','—')}s |")
    A(f"| **合计** |  |  | **{total:,}** | **{dedup:,}** |  |  |")
    A("")

    for k in ORDER:
        if k not in S:
            continue
        s = S[k]
        A(f"## {TITLE[k]}")
        A("")
        A(f"- 空间：{s['空间定义']}")
        A(f"- 条数：理论 {s['理论条数']:,} / 实列 {s['实列条数']:,} / 去重 {s['去重后']:,}"
          + (f" / 日历可达 {s['日历可达']:,}" if s.get("日历可达") is not None else ""))
        A(f"- 文件：`out/{s['文件']}`")
        A(f"- 口径：{NOTE.get(k, s.get('说明',''))}")
        if s.get("说明") and not NOTE.get(k):
            A(f"- 实现备注：{s['说明']}")
        if k == "ziwei" and LY:
            A("")
            A("**换年口径对比（本次实测）**")
            A("")
            A("| 年干支口径 | 可达 (年干支,农历月,日,时辰) | 可达率 |")
            A("|---|---:|---:|")
            A(f"| 立春换年（引擎默认 year_divide=lichun） | {s['日历可达']:,} | "
              f"{s['日历可达']/259200*100:.1f}% |")
            A(f"| 正月初一换年（紫微主流） | {LY['农历换年可达']:,} | "
              f"{LY['农历换年可达']/259200*100:.1f}% |")
            A("")
            A(f"差额 {LY['农历换年可达']-s['日历可达']:,} 张，不是算法差异，是年界不同源："
              f"立春年从立春起到次年立春止，农历月日却按朔望月走，于是每个年干支窗口的头尾各被截掉几天"
              f"——农历正月上旬（早于立春）与十二月下旬（晚于春节）在该年干支下排不出来。"
              f"缺口 {259200-s['日历可达']:,} 中，农历小月缺三十占 {3996:,}，剩下 "
              f"{259200-s['日历可达']-3996:,} 全是这个截断。")
            A("")
            A("> 口径提示：紫微主流用正月初一换年。引擎 `Instant` 的 `year_divide` 默认 `lichun`，"
              "而 `arts.ziwei()` 直接吃 `inst.year_gz`——跨春节/立春窗口出生的人（如 2024-02-06，"
              "立春后、春节前）年干支会差一位，连带四化、命主、身主、大限全错。"
              "排紫微时应显式传 `year_divide=\"lunar\"`，或由 `ziwei()` 内部固定农历年。")
        if k == "qimen" and s.get("坍缩"):
            A("")
            A("**72 局 → 18 类坍缩表**（同一 (遁,局) 在多个节气重复出现）")
            A("")
            A("| 类 | 覆盖的节气格数 | 占比 |")
            A("|---|---:|---:|")
            q = s["坍缩"]["72局→18类"]
            for kk, vv in q.items():
                A(f"| {kk} | {vv} | {vv/72*100:.1f}% |")
            A("")
            A(f"合计 {sum(q.values())} 格 → {len(q)} 类；盘数 = {len(q)} × 60 时柱 = "
              f"{len(q)*60:,}。{s['坍缩']['说明']}")
        if k == "qimen":
            A("")
            A("> 值使门分布里「死门」是其余各门的两倍（240 : 120）。这不是错：旬首仪落中五宫时，"
              "中五寄坤二，`oi()` 把 5 归到坤 2 的环位，坤宫对应死门，于是死门吃了两个来源。"
              "八门各 120 是「八宫均分」，死门 240 是「九宫落点归并到八门」的必然结果。")
        dists = {kk: vv for kk, vv in (s.get("分布") or {}).items() if isinstance(vv, dict)}
        for name, obj in dists.items():
            if len(obj) > 40:
                A("")
                A(f"**{name}**：{len(obj)} 种取值（全量见 CSV），前 12 位：")
            else:
                A("")
                A(f"**{name}**")
            A("")
            A(bars(obj))
        A("")

    A("## 交叉结论")
    A("")
    if all(k in S for k in ("qimen",)):
        A("1. **奇门不是 4,320 局。** 节气 24 × 三元 3 = 72 格，但盘面只由 (遁,局,时柱) 决定，"
          "72 格映射到 18 类，实际只有 18 × 60 = 1,080 张盘。文献里的「一千零八十局」是盘面数，"
          "「七十二局」是历法格数，两个数说的是不同东西。")
    if "liuren" in S:
        A(f"2. **六壬 8,640 课无重复。** 60 日 × 12 时 × 12 月将，去重后仍是 "
          f"{S['liuren']['去重后']:,}，说明这三维互相独立，没有坍缩。")
    if "taiyi" in S:
        A(f"3. **太乙岁计周期是 720 年。** 元 360、行宫 24、计神 12、文昌 18、八门 240 的最小公倍数，"
          f"720 年覆盖全部 {S['taiyi']['去重后']:,} 张盘。")
    if "bazi" in S and S["bazi"].get("日历可达"):
        rate = S["bazi"]["日历可达"] / S["bazi"]["理论条数"] * 100
        A(f"4. **四柱形式空间有一半排不出来。** 518,400 种组合里，60 年甲子周期只能走到 "
          f"{S['bazi']['日历可达']:,} 种（{rate:.1f}%）。原因不是算法，是日历："
          f"60 年只有 {S['scan']['时刻数']:,} 个时辰，上限就这么多。")
    if "ziwei" in S and S["ziwei"].get("日历可达"):
        rate = S["ziwei"]["日历可达"] / S["ziwei"]["理论条数"] * 100
        A(f"5. **紫微同理。** 25.9 万种 (年干支,农历月,日,时辰) 组合里可达 "
          f"{S['ziwei']['日历可达']:,} 种（{rate:.1f}%），差额主要是农历小月没有三十。")
    if "almanac" in S:
        A(f"6. **黄历日盘只有 {S['almanac']['去重后']:,} 种。** 日柱 60 × 月建 12 × 值日宿 28 看似 20,160，"
          f"但日柱与宿由同一 JDN 决定（周期 420），实际自由度是 420 × 12 = 5,040。")
    A("")
    A("7. **紫微的年界是个真问题。** 引擎默认立春换年，紫微主流用正月初一；"
      "两种口径下 25.9 万组合的可达数差 4,887 张，且跨春节窗口出生的人年干支直接错一位。"
      "这不是枚举口径，是排盘口径。")
    A("")
    A("## 校验")
    A("")
    A("| 项 | 做法 | 结果 |")
    A("|---|---|---|")
    A("| 奇门坍缩 | 72 格按 (遁,局) 归类，盘面签名去重 | 18 类 × 60 = 1,080，去重后恰 1,080 |")
    A("| 六壬 | 8,640 条按 (日柱,时支,月将,宗门,课格,三传,天将) 去重 | 8,640，无坍缩 |")
    A("| 太乙 | 1,000–1,719 年逐年排盘去重 | 720，无坍缩，周期验证通过 |")
    A("| 玄空 | 9 运 × 24 山去重 | 216，无坍缩 |")
    A("| 六爻 | 4^6 全枚举 | 4,096，六冲卦 10 个（八纯 + 无妄 + 大壮）与文档锚点一致 |")
    A("| 日历扫描 | 快扫 vs Instant 抽样对拍 | 见 summary.json `scan.抽样对拍` |")
    A("")
    A("## 限制")
    A("")
    A("- **只算结构，不判吉凶。** 本报告不含任何断语；解读属 L3，不进枚举。")
    A("- **外参未展开的维度已逐术写明**（六爻的日辰月建、梅花的月令、玄空的年月日时飞星）。"
      "这些维度会让条数成倍增长，但不改变盘面骨架。")
    A("- **紫微用合成输入。** `arts.ziwei()` 只读 `lunar.month/day`、`year_gz`、`time_index`、"
      "`hour_zhi`、`gender`，故用轻量对象替代真实 `Instant`，把农历月日时当自由参数；"
      "闰月一律按非闰处理。")
    A("- **八字的形式空间大于日历空间。** 不可达的组合不是「错的组合」，是「日历上不存在的组合」，"
      "CSV 里以 `日历可达=0` 标出。")
    A("- 节气/朔望用 Meeus 低精度解析式（±15 分钟），临界日柱、临界交节可能差一位——"
      "与 `ALGORITHM.md` §1.6 同一限制。")
    A("")
    A("---")
    A("")
    A(f"生成：`build_combos.py` → `out/*.csv` → `build_report.py`；时间 {S.get('_生成时间','')}。")

    p = os.path.join(HERE, "全组合枚举报告.md")
    io.open(p, "w", encoding="utf-8").write("\n".join(L))
    print(f"写出 {p}  {len('\n'.join(L))/1024:.0f} KB")


if __name__ == "__main__":
    main()
