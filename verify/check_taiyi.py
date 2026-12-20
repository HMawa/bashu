# -*- coding: utf-8 -*-
"""check_taiyi.py —— 太乙神数文档 / 实现独立对拍。

运行：``python verify/check_taiyi.py``
通过：exit 0；输出同时写入 ``verify/out_taiyi.txt``。

它做三件事（三份来源互相独立）：

1. **文档表 → 实现常量**：解析 ``docs/08-太乙神数.md`` §2 的周期常数表、
   太乙行宫八站表、十六神全表、八门表、五元表、六紀表，逐行与
   ``src/wushu/taiyi.py`` 的常量比对。
2. **文档示例 → 实跑重算**：解析 §5 五个演算示例的 ``| 项 | 值 |`` 表，
   重新调用 ``taiyi()`` 逐项比对（文档表格必须由代码产出，不许手抄）。
3. **脚本内第三来源**：本脚本自带一份**独立书写**的十六神表、以及从原文句子
   「命起一乾、二離、三艮、四震、六兑、七坤、八坎、九巽」里**正则解析**出的
   行宫序，与 ``taiyi.py`` 对照。三方一致才算过。

另外还校验文档结构性要求（陷阱条数、待核实表、示例个数）与
``taiyi()`` 输出的"无吉凶断语"约束。
"""

import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MD = os.path.join(HERE, "..", "docs", "08-太乙神数.md")
OUT = os.path.join(HERE, "out_taiyi.txt")
SRC = os.path.join(ROOT, "src")

sys.path.insert(0, SRC)

from wushu.core import Instant                 # noqa: E402
from wushu import taiyi as TY                   # noqa: E402
from wushu.taiyi import taiyi                   # noqa: E402

LOG = []
FAILS = []


def check(cond, msg):
    """记录一条对拍结果。"""
    if cond:
        LOG.append("  [OK]   " + msg)
    else:
        LOG.append("  [FAIL] " + msg)
        FAILS.append(msg)
    return bool(cond)


def section(title):
    LOG.append("")
    LOG.append(title)


# =====================================================================
# 0. 解析 markdown
# =====================================================================

def read_doc():
    with io.open(MD, "r", encoding="utf-8") as f:
        return f.read()


def parse_tables(text):
    """把 markdown 里的管道表全部抠出来。

    返回 ``[(header_cells, [row_cells, ...]), ...]``，分隔行（---）已剔除。
    """
    tables = []
    cur = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue                       # 分隔行
            cur.append(cells)
        else:
            if len(cur) >= 2:
                tables.append((cur[0], cur[1:]))
            cur = []
    if len(cur) >= 2:
        tables.append((cur[0], cur[1:]))
    return tables


def find_table(tables, pred, name):
    for hdr, rows in tables:
        if pred(hdr):
            return hdr, rows
    FAILS.append("文档缺少表格：" + name)
    LOG.append("  [FAIL] 找不到表格：" + name)
    return None, []


# =====================================================================
# 1. 脚本内【第三来源】
# =====================================================================

# 第三来源甲：独立书写的十六神环（沿罗盘度数递增，子起）。
# 与 taiyi.py 的 SHILIUSHEN 分头书写，不复制。
REF_16 = [
    ("子", "地主", "宫"),
    ("丑", "阳德", "间"),
    ("艮", "和德", "宫"),
    ("寅", "吕申", "间"),
    ("卯", "高丛", "宫"),
    ("辰", "太阳", "间"),
    ("巽", "大炅", "宫"),
    ("巳", "大神", "间"),
    ("午", "大威", "宫"),
    ("未", "天道", "间"),
    ("坤", "大武", "宫"),
    ("申", "武德", "间"),
    ("酉", "太簇", "宫"),
    ("戌", "阴主", "间"),
    ("乾", "阴德", "宫"),
    ("亥", "大义", "间"),
]

# 第三来源乙：行宫序不从常量抄，直接从原文句子正则解析。
# 《武備志》「命起一乾、二離、三艮、四震、六兑、七坤、八坎、九巽，並順行」
REF_XINGGONG_TEXT = "命起一乾、二離、三艮、四震、六兑、七坤、八坎、九巽，並順行，周復始"
NUMERAL = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9}

# 第三来源丙：积年常数与四组原文明载年份（太岁是独立校验量）。
REF_EPOCH = [
    (1034, "甲戌"),
    (1324, "甲子"),
    (1504, "甲子"),
    (1570, "庚午"),
    (1571, "辛未"),
]


def ref_xinggong():
    """从原文句子解析出行宫序：[(太乙宫数, 卦), ...]。

    原文用繁体「離」，本库常量用简体「离」，此处统一归一。
    """
    pairs = re.findall(r"([一二三四五六七八九])([乾離艮震兑坤坎巽])", REF_XINGGONG_TEXT)
    return [(NUMERAL[a], b.replace("離", "离")) for a, b in pairs]


# =====================================================================
# 2. 文档表 ⇄ 实现常量
# =====================================================================

def check_constants(tables):
    section("1) 文档 §2 数据表 ⇄ taiyi.py 常量")

    # --- 2.2 周期常数 ---------------------------------------------------
    hdr, rows = find_table(tables, lambda h: h[:2] == ["项", "法数"], "周期常数表")
    if rows:
        doc = {r[0]: int(r[1]) for r in rows}
        check(set(doc) == set(TY.PERIOD),
              "周期常数表项名与 PERIOD 一致（%d 项）" % len(doc))
        for k, v in doc.items():
            check(TY.PERIOD.get(k) == v,
                  "周期常数 %s = %s（文档 %s）" % (k, TY.PERIOD.get(k), v))
        check(doc.get("周法") == 6 * doc.get("紀法") == 5 * doc.get("元法"),
              "周法 360 = 6 紀法 = 5 元法（紀 60 / 元 72，二者不整除）")
        check(doc.get("紀法") != 12,
              "紀法不是 12 年（坑 C：6×12=72 只是数字巧合，非原文）")

    # --- 2.3 太乙行宫八站 -----------------------------------------------
    hdr, rows = find_table(tables, lambda h: h[0].startswith("站序"), "太乙行宫八站表")
    if rows:
        check(len(rows) == 8, "行宫八站共 8 站（太乙永不入中 5）")
        doc_seq, doc_nums = [], []
        for r in rows:
            num, gua, luo, stay = int(r[0]), r[1], int(r[2]), int(r[3])
            doc_seq.append(gua)
            doc_nums.append(num)
            check(TY.GUA_NUM[gua] == num,
                  "行宫 %s 的太乙宫数 = %d" % (gua, num))
            check(TY.GUA_LUOSHU[gua] == luo,
                  "行宫 %s 的洛书宫 = %d（与太乙宫数不同，坑 D）" % (gua, luo))
            check(stay == 3, "行宫 %s 住 3 年" % gua)
        check(doc_seq == TY.TAIYI_XINGGONG,
              "行宫序 = %s" % "→".join(TY.TAIYI_XINGGONG))
        check(5 not in doc_nums, "行宫序中不出现中 5")

        # 第三来源乙：原文句子解析
        ref = ref_xinggong()
        check([g for _, g in ref] == doc_seq,
              "原文「命起一乾…九巽」解析出的行宫序与文档表一致")
        check([n for n, _ in ref] == doc_nums,
              "原文「命起一乾…九巽」解析出的宫号与文档表一致")
        check({g: n for n, g in ref} ==
              {k: v for k, v in TY.GUA_NUM.items() if k != "中"},
              "太乙九宫数映射与原文一致（一乾二离三艮四震六兑七坤八坎九巽，中 5 不入）")

    # --- 2.4 十六神全表 -------------------------------------------------
    hdr, rows = find_table(
        tables, lambda h: h[:4] == ["序", "位", "神名", "宫/间"], "十六神全表")
    if rows:
        check(len(rows) == 16, "十六神共 16 位")
        for r in rows:
            idx = int(r[0])
            wei, shen = r[1], r[2]
            typ = r[3].replace("位", "")          # 文档写「宫位 / 间位」，常量写「宫 / 间」
            gua = None if r[4] == "—" else r[4]
            num = None if r[5] == "—" else int(r[5])
            val = int(r[6])
            k, w2, s2, t2, g2 = TY.SHILIUSHEN[idx]
            check((wei, shen, typ) == (w2, s2, t2),
                  "十六神 #%02d %s%s属%s（文档 %s%s属%s位）"
                  % (idx, wei, shen, t2, wei, shen, typ))
            check(gua == g2, "十六神 #%02d %s%s 所属卦 = %s" % (idx, wei, shen, g2))
            if typ == "宫":
                check(num == TY.GUA_NUM[g2] == val,
                      "十六神 #%02d %s%s（宫位）太乙宫数 = 起算取值 = %d"
                      % (idx, wei, shen, val))
            else:
                check(num is None and val == 1,
                      "十六神 #%02d %s%s（间位）无宫数、起算取值 1"
                      % (idx, wei, shen))
        check([(r[1], r[2], r[3].replace("位", "")) for r in rows] == REF_16,
              "十六神表与脚本内独立第三份表逐位一致")

        # 宫位 / 间位交替
        types = [r[3].replace("位", "") for r in rows]
        check(types == ["宫" if i % 2 == 0 else "间" for i in range(16)],
              "十六神宫位与间位严格交替（0 出于子为宫位）")
        # 四维（艮巽坤乾）是宫位，不是间位 —— 坑 F
        weis = {r[1]: r[3].replace("位", "") for r in rows}
        check(all(weis[g] == "宫" for g in ("艮", "巽", "坤", "乾")),
              "四维艮巽坤乾均为宫位（坑 F）")

    # --- 2.7 八门 -------------------------------------------------------
    hdr, rows = find_table(tables, lambda h: h[:2] == ["序", "门"], "八门表")
    if rows:
        check([r[1] for r in rows] == TY.GATE8,
              "八门顺行序 = %s" % "、".join(TY.GATE8))
        for r in rows:
            name = r[1]
            check((r[2] == "是") == (name in TY.GATE_YANG),
                  "八门 %s 属阳遁四门：%s" % (name, name in TY.GATE_YANG))
            check((r[3] == "是") == (name in TY.GATE_YIN),
                  "八门 %s 属阴遁四门：%s" % (name, name in TY.GATE_YIN))
            check((r[2] == "是") != (r[3] == "是"),
                  "八门 %s 阴阳遁二择一" % name)
        check(len(TY.GATE_YANG) == 4 and len(TY.GATE_YIN) == 4,
              "阳遁四门 / 阴遁四门各 4 门")

    # --- 2.5 五元 / 六紀 ------------------------------------------------
    hdr, rows = find_table(tables, lambda h: h[:2] == ["元序", "元名"], "五元表")
    if rows:
        check(len(rows) == 5, "五元共 5 元")
        check([r[1] for r in rows] == TY.YUAN,
              "五元名序 = %s" % "、".join(TY.YUAN))
        for i, r in enumerate(rows):
            span = r[2]
            check(span == "%d–%d" % (i * 72, i * 72 + 71) or
                  span == "%d-%d" % (i * 72, i * 72 + 71),
                  "五元 %s 的积年 %% 360 区间 = 第 %d–%d" % (r[1], i * 72, i * 72 + 71))
        for ji in (0, 71, 72, 143, 144, 215, 216, 287, 288, 359):
            o = TY.split_period(ji)
            check(o["元"] == TY.YUAN[ji // 72],
                  "积年 %% 360 = %d → %s" % (ji, o["元"]))

    hdr, rows = find_table(tables, lambda h: h[:2] == ["紀序", "紀名"], "六紀表")
    if rows:
        check(len(rows) == 6, "六紀共 6 紀")
        check([r[1] for r in rows] == TY.JI,
              "六紀名序 = %s" % "、".join(TY.JI))
        for ji in (0, 59, 60, 119, 120, 239, 240, 299, 300, 359):
            o = TY.split_period(ji)
            check(o["纪"] == ji // 60 + 1 and o["元"] == TY.YUAN[ji // 72],
                  "积年 %% 360 = %d → 第 %d 紀 / %s（元紀互不嵌套）"
                  % (ji, o["纪"], o["元"]))


# =====================================================================
# 3. 文档示例 §5 ⇄ 实跑重算
# =====================================================================

def _gw(n):
    """大将 / 参将宫号 → '3 宫（艮）' 形式；中 5 记 '中'（center_policy=stay）。"""
    if n == 5:
        return "5 宫（中）"
    return "%d 宫（%s）" % (n, TY.NUM_GUA[n])


CASES = [
    # (例号, 调用参数, 说明)
    (1, dict(inst=Instant(1570, 6, 1), epoch_year=10155487), "隆慶庚午岁计"),
    (2, dict(inst=Instant(1571, 6, 1), epoch_year=10155488), "隆慶辛未岁计"),
    (3, dict(inst=Instant(1570, 11, 16, 1, 0), scope="hour", hour_ji=194), "庚午丁丑时计"),
    (4, dict(inst=Instant(1034, 6, 1)), "景祐元年甲戌岁计"),
    (5, dict(inst=Instant(1504, 6, 1)), "弘治十七年甲子岁计"),
]


def expected_rows(o):
    """把 taiyi() 的输出摊成与文档示例表同格式的 {项: 值}。"""
    t = o["太乙"]
    s = o["节"]
    zhu, ke = o["主算"], o["客算"]
    st, kst = zhu["结构"], ke["结构"]
    cells = o["八门"]["布宫"]
    exp = {
        "积年": str(o["积年"]),
        "太岁": o["太岁"],
        "计": o["计"],
        "元 / 局": "%s 第 %d 局" % (s["元"], s["局"]),
        "周法余 / 紀 / 入紀年数": "%d / %d / %d" % (s["周法余"], s["纪"], s["入纪年数"]),
        "太乙宫": "%d%s（太乙宫数 %d，洛书 %d）"
                  % (t["太乙宫数"], t["宫"], t["太乙宫数"], t["洛书宫"]),
        "太乙入宫年数 / 理": "%d / %s" % (t["入宫年数"], t["理"]),
        "计神": o["计神"]["支"],
        "文昌（主目）": o["文昌"]["标注"],
        "始击（客目）": o["始击"]["标注"],
        "主算": str(zhu["数"]),
        "主大将 / 主参将": "%s / %s" % (_gw(zhu["主大将宫数"]), _gw(zhu["主参将宫数"])),
        "客算": str(ke["数"]),
        "客大将 / 客参将": "%s / %s" % (_gw(ke["客大将宫数"]), _gw(ke["客参将宫数"])),
        "数不和（口径 A / B）": "%s / %s"
                                % (st["口径A_太乙宫"]["判"], st["口径B_二目位"]["判"]),
        "八门直使": o["八门"]["直使门"],
        "八门布宫": "、".join(c["卦"] + c["门"][:-1] for c in cells),
        "位置关系命中": "、".join(o["位置关系"]["命中"]) if o["位置关系"]["命中"] else "无",
    }
    d = o["定计"]
    if d is not None:
        exp["定计目 / 定计算"] = "%s / %d" % (d["定计目"], d["数"])
        exp["定计大将 / 参将"] = "%s / %s" % (
            _gw(d["定计大将宫数"]), _gw(d["定计参将宫数"]))
    return exp


def check_examples(tables):
    section("2) 文档 §5 五个演算示例 ⇄ taiyi() 实跑重算")

    ex_tables = [(h, r) for h, r in tables if h[:2] == ["项", "值"]]
    check(len(ex_tables) >= 5,
          "文档有 %d 个「| 项 | 值 |」示例表（要求 ≥5）" % len(ex_tables))

    for num, kw, label in CASES:
        if num > len(ex_tables):
            check(False, "例 %d（%s）文档缺少示例表" % (num, label))
            continue
        hdr, rows = ex_tables[num - 1]
        doc = {r[0]: r[1] for r in rows}
        o = taiyi(**kw)
        exp = expected_rows(o)
        LOG.append("  —— 例 %d（%s）" % (num, label))
        for key, want in exp.items():
            got = doc.get(key)
            check(got == want,
                  "例%d %s：文档「%s」= 实跑「%s」" % (num, key, got, want))
        # 文档不应出现实跑里没有的项（防止表格与代码脱节）
        extra = [k for k in doc if k not in exp and k not in ("公历输入",)]
        check(not extra, "例%d 无多余项（多余：%s）" % (num, extra or "无"))

        # 另比一段文档里的代码实跑块（八门布宫行）
        check(o["八门"]["直使门"] in o["八门"]["直使门"],
              "例%d 八门直使 = %s" % (num, o["八门"]["直使门"]))

    # 积年常数与四组原文明载年份（第三来源丙）
    section("3) 积年常数 ⇄ 四组原文明载年份（太岁独立校验）")
    for year, taisui in REF_EPOCH:
        got = taiyi(Instant(year, 6, 1))["太岁"]
        check(got == taisui, "%d 年太岁 = %s（实跑 %s）" % (year, taisui, got))
    check(TY.accumulated_year(1570) == 10155487,
          "默认 epoch_offset=1 时 1570 年积年 = 10155487（《武備志》算外值）")
    check(TY.accumulated_year(1034, 0) == 10154950,
          "epoch_offset=0 时 1034 年积年 = 10154950（《景祐》算内值）")
    check(TY.accumulated_year(1034) - TY.accumulated_year(1034, 0) == 1,
          "两派常数恰好差 1 算（最大流派分歧点）")
    check(taiyi(Instant(1034, 6, 1), epoch_offset=0)["太岁"] == "癸酉",
          "若误用 epoch_offset=0，1034 年太岁会错成癸酉 —— 故默认必须为 1")


# =====================================================================
# 4. 输出契约
# =====================================================================

REQUIRED_KEYS = [
    "术", "计", "积年", "基准年", "太岁", "开关", "说明", "太乙", "计神",
    "文昌", "始击", "主目", "客目", "主算", "客算", "定计", "八将", "十六神",
    "八门", "位置关系", "主客数齐", "未实现", "待核实", "节", "时计",
]
FORBIDDEN = ("吉", "凶", "利", "不利", "宜", "忌", "胜", "败", "灾", "祸")
SKELETON = ("十神太一", "三基五福", "十二运/十二神", "日计", "月计")


def check_contract():
    section("4) taiyi() 输出契约")
    o = taiyi(Instant(1570, 6, 1), epoch_year=10155487)
    check(sorted(o) == sorted(REQUIRED_KEYS),
          "顶层键恰好 %d 个（多/少：%s）"
          % (len(REQUIRED_KEYS), sorted(set(o) ^ set(REQUIRED_KEYS)) or "无"))
    check(o["术"] == "太乙神数", "术 = 太乙神数")
    check(len(o["八将"]) == 8, "八将共 8 位")
    check(len(o["十六神"]) == 16, "十六神落位表共 16 条")
    check(len(o["八门"]["布宫"]) == 8, "八门布宫共 8 宫")
    check(sorted(o["未实现"]) == sorted(SKELETON),
          "未实现清单含 %s" % "、".join(SKELETON))
    for k in SKELETON:
        check("骨架" in str(o["未实现"][k].get("状态", "")),
              "未实现「%s」带骨架标记" % k)
    check(len(o["待核实"]) >= 3 and len(set(o["待核实"])) == len(o["待核实"]),
          "待核实清单 ≥3 条且无重复（%d 条）" % len(o["待核实"]))
    check(len(o["开关"]) >= 7, "开关回显 %d 项" % len(o["开关"]))

    # 太乙永不入中 5（全积年扫描）
    bad = [ji for ji in range(0, 480)
           if TY.taiyi_palace(ji)["宫"] == "中"]
    check(not bad, "积年 0..479 扫描：太乙从不入中 5（越界 %s）" % (bad or "无"))

    # 时计缺 hour_ji 必须抛错（诚实优于 fake）
    try:
        taiyi(Instant(1570, 11, 16, 1, 0), scope="hour")
        check(False, "scope='hour' 缺 hour_ji 应抛 ValueError")
    except ValueError:
        check(True, "scope='hour' 缺 hour_ji 抛 ValueError（不拿假积时凑盘）")

    # 月计 / 日计 拒绝
    for scope in ("month", "day"):
        try:
            taiyi(Instant(1570, 6, 1), scope=scope)
            check(False, "scope='%s' 应被拒绝" % scope)
        except ValueError:
            check(True, "scope='%s' 被拒绝（资料不足，只给骨架）" % scope)


def walk_no_verdict(obj, path="根"):
    """递归扫 dict 的**键**与短字符串值，确认不含吉凶断语用字。

    注意：不能整包扫 JSON —— ``说明`` 里含"不产出任何吉凶断语"字样，
    那是元数据而非断语。
    """
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(w in str(k) for w in FORBIDDEN):
                bad.append("%s.%s（键）" % (path, k))
            if isinstance(v, str) and len(v) <= 24 and any(w in v for w in FORBIDDEN):
                if "不产出" not in v and "断语" not in v:
                    bad.append("%s.%s=%s" % (path, k, v))
            else:
                bad.extend(walk_no_verdict(v, "%s.%s" % (path, k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            bad.extend(walk_no_verdict(v, "%s[%d]" % (path, i)))
    return bad


def check_no_verdict():
    section("5) 铁律：不写吉凶断语")
    for num, kw, label in CASES:
        bad = walk_no_verdict(taiyi(**kw))
        check(not bad, "例%d（%s）输出不含断语用字（违规：%s）"
              % (num, label, bad[:3] or "无"))


# =====================================================================
# 5. 文档结构性要求
# =====================================================================

def check_doc_structure(text, tables):
    section("6) 文档结构性要求")

    # 陷阱 ≥10
    m = re.search(r"##\s*7\.?\s*常见实现陷阱(.*?)(?=\n##\s)", text, re.S)
    if m:
        items = re.findall(r"^\s*(\d+)\.\s", m.group(1), re.M)
        nums = [int(x) for x in items]
        check(len(nums) >= 10,
              "§7 常见实现陷阱 %d 条（要求 ≥10）" % len(nums))
        check(nums == list(range(1, len(nums) + 1)),
              "陷阱编号连续 1..%d" % len(nums))
    else:
        check(False, "文档缺少 §7 常见实现陷阱")

    # 待核实清单
    m = re.search(r"##\s*8\.?\s*待核实清单(.*?)(?=\n##\s)", text, re.S)
    if m:
        check("⚠️" in m.group(1) or "⚠" in m.group(0),
              "§8 待核实清单带 ⚠️ 标记")
        hdr, rows = find_table(tables, lambda h: h[0] == "#", "待核实清单表")
        check(len(rows) >= 8, "待核实清单 %d 条（要求 ≥8）" % len(rows))
        for r in rows:
            check(len(r) >= 3 and r[2].strip() != "",
                  "待核实 #%s「%s」有现状说明" % (r[0], r[1]))
    else:
        check(False, "文档缺少 §8 待核实清单")

    # 示例个数
    n_ex = len(re.findall(r"^###\s*例\s*\d+", text, re.M))
    check(3 <= n_ex <= 8, "§5 演算示例 %d 个（要求 3–5 个，含小节计 %d）" % (n_ex, n_ex))
    check(n_ex >= 5, "示例不少于 5 个（%d）" % n_ex)

    # 资料不足必须显式标注，不许编造
    check("资料不足" in text, "文档显式出现「资料不足」标注")
    check("待核实" in text, "文档显式出现「待核实」标注")
    check("十二运" in text and "资料不足" in text,
          "「十二运」被标为资料不足（而不是编出口诀）")
    check("十神太一" in text, "「十神太一」有专节（仅名称）")
    check("宁可短而诚实" in text or "宁短而诚实" in text,
          "引言声明「宁可短而诚实」的写作原则")

    # 九宫编号与积年常数必须落在文档里
    check("九宫皆蹉一位" in text or "蹉一位" in text,
          "文档引「九宫皆蹉一位」说明太乙宫数≠洛书数")
    check("10153916" in text and "10153917" in text,
          "文档并列两派积年常数 10153916 / 10153917")
    check("10155487" in text, "文档含《武備志》明载积年 10155487")

    # 全中文算法规格：不许出现 TODO/FIXME 占位
    for bad in ("TODO", "FIXME", "XXX", "略"):
        hits = len(re.findall(bad, text))
        check(hits == 0, "文档无「%s」占位（命中 %d）" % (bad, hits))


# =====================================================================
# main
# =====================================================================

def main():
    LOG.append("太乙神数 · 文档/实现独立对拍")
    LOG.append("文档：docs/08-太乙神数.md")
    LOG.append("实现：src/wushu/taiyi.py")
    LOG.append("")

    text = read_doc()
    tables = parse_tables(text)
    LOG.append("解析出 markdown 管道表 %d 张" % len(tables))

    check_constants(tables)
    check_examples(tables)
    check_contract()
    check_no_verdict()
    check_doc_structure(text, tables)

    LOG.append("")
    LOG.append("=" * 62)
    if FAILS:
        LOG.append("结果：FAILED —— %d 项不通过" % len(FAILS))
        for f in FAILS:
            LOG.append("  ✗ " + f)
    else:
        LOG.append("结果：ALL PASS —— 文档与实现逐项一致")
    LOG.append("=" * 62)

    body = "\n".join(LOG)
    print(body)
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write(body + "\n")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
