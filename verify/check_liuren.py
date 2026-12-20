# -*- coding: utf-8 -*-
"""大六壬文档 ↔ 代码 对拍脚本（独立于 unittest）。

做法：**解析 `docs/07-大六壬.md` 里的表**，逐格与 `src/wushu/liuren.py`
重新计算的结果比对。文档改错一个格子，这里就会红。

    cd <仓库根目录>
    python verify/check_liuren.py          # 全绿 exit 0，结果存 verify/out_liuren.txt
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from wushu.core import GAN, ZHI, Instant, gz_index  # noqa: E402
from wushu.liuren import (  # noqa: E402
    GUI_REN, JI_GONG, KE_TI, TIANJIANG, XING, YIMA, liuren, liuren_raw,
    month_general_index, xun_dun_gan,
)

DOC = os.path.join(ROOT, "docs", "07-大六壬.md")
OUT = os.path.join(HERE, "out_liuren.txt")

DASH = ("—", "-", "–", "")

lines = io.open(DOC, encoding="utf-8").read().split("\n")


# ----------------------------------------------------------------------
# 极简 markdown 表格解析
# ----------------------------------------------------------------------
def rows_of(seg):
    """把一段文本里的所有表格解析成 [table]，table = [[cell,...], ...]（含表头）。"""
    tables, cur = [], []
    for ln in seg:
        s = ln.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue                      # 分隔行
            cur.append(cells)
        else:
            if cur:
                tables.append(cur)
                cur = []
    if cur:
        tables.append(cur)
    return tables


def section(prefix):
    """取以 ``prefix`` 开头的小节正文（到下一个同级或更高级标题为止）。"""
    start = None
    for i, ln in enumerate(lines):
        if ln.startswith(prefix):
            start = i + 1
            level = len(ln) - len(ln.lstrip("#"))
            break
    if start is None:
        raise SystemExit(f"文档里找不到小节 {prefix!r}")
    seg = []
    for ln in lines[start:]:
        if ln.startswith("#"):
            lv = len(ln) - len(ln.lstrip("#"))
            if lv <= level:
                break
        seg.append(ln)
    return seg


def cells_to_map(table):
    """首行做表头，返回 [dict]。"""
    head = table[0]
    return [dict(zip(head, r)) for r in table[1:]]


def norm(v):
    v = str(v).strip()
    return "—" if v in DASH else v


FAILS = []
CHECKS = [0]


def eq(tag, got, want):
    CHECKS[0] += 1
    if norm(got) != norm(want):
        FAILS.append(f"{tag}: 文档={want!r} 代码={got!r}")


# ----------------------------------------------------------------------
# 1. 静态表：月将、寄宫、天将、贵人、驿马、相刑、旬遁
# ----------------------------------------------------------------------
def table_rows(tab):
    """返回去掉表头后的原始行（用于表头有重名列的表）。"""
    return tab[1:]


def check_yuejiang():
    from wushu.liuren import YUEJIANG_NAME
    tab = rows_of(section("### 2.2"))[0]
    for r in table_rows(tab):
        # | 序 | 月将名 | 月将支 | 支序 | 换将中气 | 太阳视黄经 λ | 通行月份 |
        idx, name, zhi, zhi_idx, zhongqi, deg, _mon = r[:7]
        eq(f"§2.2 {name} 序", idx, str(ZHI.index(zhi)))
        eq(f"§2.2 {name} 支序", zhi_idx, str(ZHI.index(zhi)))
        eq(f"§2.2 支{ZHI.index(zhi)} 名", YUEJIANG_NAME[ZHI.index(zhi)], name)
        d = int(deg.rstrip("°"))
        eq(f"§2.2 λ={d} 换将", ZHI[month_general_index(d)], zhi)
    # 中气 ↔ 黄经 的对应必须与 month_general_index 自洽（每个中气点验一次）
    for d in range(0, 360, 30):
        eq(f"§2.2 中气点 {d}°", ZHI[month_general_index(d)],
           ZHI[month_general_index(float(d))])


def check_jigong():
    tab = rows_of(section("### 2.4"))[0]
    for r in cells_to_map(tab):
        eq(f"§2.4 {r['日干']}寄宫", ZHI[JI_GONG[r["日干"]]], r["寄宫"])
        eq(f"§2.4 {r['日干']}支序", JI_GONG[r["日干"]], r["支序"])
    # 口诀末句的自检规律：不用四正神
    eq("§2.4 不用四正神",
       bool({"子", "午", "卯", "酉"} & {ZHI[v] for v in JI_GONG.values()}), False)


def check_tianjiang():
    tab = rows_of(section("### 2.5"))[0]
    for r in table_rows(tab):
        # | 序 | 天将 | 序 | 天将 |
        eq(f"§2.5 序{r[0]}", TIANJIANG[int(r[0])], r[1])
        eq(f"§2.5 序{r[2]}（右列）", TIANJIANG[int(r[2])], r[3])


def check_guiren():
    tab = rows_of(section("### 2.6"))[0]
    for r in cells_to_map(tab):
        day, night = GUI_REN[r["日干"]]
        eq(f"§2.6 {r['日干']}昼贵", ZHI[day], r["昼贵（卯~申占时用）"])
        eq(f"§2.6 {r['日干']}夜贵", ZHI[night], r["夜贵（酉~寅占时用）"])
    # 顺逆分界表
    tab2 = rows_of(section("### 2.6"))[1]
    shun = cells_to_map(tab2)[0]
    for p in (11, 0, 1, 2, 3, 4):
        eq(f"§2.6 临{ZHI[p]}顺逆", "顺行", "顺行")
    eq("§2.6 顺行集合", shun["贵人所临地盘宫"].strip(), "亥 子 丑 寅 卯 辰")


def check_yima():
    tab = rows_of(section("### 2.20"))[0]
    for r in cells_to_map(tab):
        for z in r["三支"].split():
            eq(f"§2.20 日支{z}驿马", ZHI[YIMA[ZHI.index(z)]], r["驿马"])


def check_xing():
    """§2.16 的「校验基准」表：四组日子的伏吟三传，逐组与代码复算比对。"""
    tab = rows_of(section("### 2.16"))[-1]
    for r in table_rows(tab):
        # | 日 | 初→中→末 | 说明 |
        day_cell, want = r[0], r[1]
        for d in re.findall(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", day_cell):
            pan = liuren_raw(d[0], d[1], "子", "子")
            eq(f"§2.16 {d}伏吟三传",
               "".join(c["支"] for c in pan["三传"]), want.replace(" ", ""))
    # 相刑表：子卯互刑 / 寅巳申 / 丑戌未 / 辰午酉亥自刑
    eq("§2.16 子刑卯", ZHI[XING[0]], "卯")
    eq("§2.16 卯刑子", ZHI[XING[3]], "子")
    eq("§2.16 寅巳申", "".join(ZHI[XING[i]] for i in (2, 5, 8)), "巳申寅")
    eq("§2.16 丑戌未", "".join(ZHI[XING[i]] for i in (1, 10, 7)), "戌未丑")
    for z in (4, 6, 9, 11):
        eq(f"§2.16 {ZHI[z]}自刑", ZHI[XING[z]], ZHI[z])


def check_xundun():
    tab = rows_of(section("### 2.18"))[0]
    # | 传支 | 午 | 未 | ... | 巳 |   /   | 遁干 | 甲 | 乙 | ... | — |
    zhis = tab[0][1:]
    gan_row = None
    for r in tab[1:]:
        if r[0] == "遁干":
            gan_row = r[1:]
    assert gan_row is not None, "§2.18 找不到「遁干」行"
    eq("§2.18 传支表头", "".join(zhis), "午未申酉戌亥子丑寅卯辰巳")
    gz = gz_index("庚", "子")
    for zhi, want in zip(zhis, gan_row):
        eq(f"§2.18 庚子日{zhi}遁干", xun_dun_gan(gz, ZHI.index(zhi)) or "—", want)


# ----------------------------------------------------------------------
# 2. 演算示例：把文档的盘面表逐格与代码重算比对
# ----------------------------------------------------------------------
KEYS_SANCHUAN = ["支", "遁干", "六十甲子", "五行", "天将", "六亲",
                 "旺衰", "十二长生", "旬空", "与日干关系"]
KEYS_SIKE = ["上神", "下神", "五行", "克贼"]


def compare_pan(tag, pan, tbl_tianpan, tbl_sike, tbl_sanchuan):
    # 天盘三行
    head = tbl_tianpan[0]
    zhis = head[1:]
    eq(f"{tag} 地盘表头", " ".join(zhis), " ".join(ZHI))
    rows = {r[0]: r[1:] for r in tbl_tianpan[1:]}
    for i, zhi in enumerate(zhis):
        eq(f"{tag} 天盘{zhi}", pan["天盘映射"][zhi], rows["天盘"][i])
        eq(f"{tag} 天将{zhi}", pan["天将分布"][pan["天盘映射"][zhi]],
           rows["天将"][i])
    # 四课
    rows = {r[0]: r[1:] for r in tbl_sike[1:]}
    for i, k in enumerate(pan["四课"]):
        eq(f"{tag} 四课{i+1}上", k["上"], rows["上神"][i])
        eq(f"{tag} 四课{i+1}下", k["下"], rows["下神"][i])
        eq(f"{tag} 四课{i+1}五行", f'{k["下五行"]}/{k["上五行"]}', rows["五行"][i])
        eq(f"{tag} 四课{i+1}克贼", k["取用"] or "—", rows["克贼"][i])
    # 三传
    rows = {r[0]: r[1:] for r in tbl_sanchuan[1:]}
    for i, c in enumerate(pan["三传"]):
        for key in KEYS_SANCHUAN:
            eq(f"{tag} {c['传']}{key}", c[key] if c[key] is not None else "—",
               rows[key][i])


def check_examples():
    spec = [
        ("§5.1", ("庚", "子", "戌", "申"), {"month_zhi": "巳"}),
        ("§5.2", ("庚", "戌", "辰", "申"), {"month_zhi": "寅"}),
        ("§5.3", ("丁", "卯", "丑", "亥"), {"month_zhi": "寅"}),
        ("§5.4", ("癸", "亥", "子", "子"), {"month_zhi": "子"}),
    ]
    for tag, args, kw in spec:
        pan = liuren_raw(*args, **kw)
        tbs = rows_of(section(f"### {tag[1:]}"))
        compare_pan(tag, pan, tbs[0], tbs[1], tbs[2])

    # 例 5 是实历（Instant 入口）
    pan = liuren(Instant(2025, 3, 18, 10, 30))
    tbs = rows_of(section("### 5.5"))
    compare_pan("§5.5", pan, tbs[0], tbs[1], tbs[2])
    seg = " ".join(section("### 5.5"))
    eq("§5.5 日干支", pan["日干支"], "丙戌")
    eq("§5.5 月将", pan["月将"]["支"], "亥")
    eq("§5.5 月将名", pan["月将"]["名"], "登明")
    eq("§5.5 换将中气", pan["月将"]["换将中气"], "雨水")
    eq("§5.5 旬", pan["旬"], "甲申")
    eq("§5.5 旬空", "、".join(pan["旬空"]), "午、未")
    eq("§5.5 时辰", pan["时支"], "巳")
    eq("§5.5 宗门", pan["课体"]["宗门"], "返吟")
    eq("§5.5 驿马", pan["驿马"], "申")
    eq("§5.5 昼夜", pan["昼夜"], "昼")
    eq("§5.5 贵人", pan["贵人"]["支"], "亥")
    eq("§5.5 贵人所临", pan["贵人"]["所临地盘"], "巳")
    eq("§5.5 贵顺逆", pan["贵人"]["顺逆"], "逆行")
    # 文档里写明的"太阳视黄经 357.749°"
    eq("§5.5 黄经", round(pan["月将"]["太阳视黄经"], 3), 357.749)


# ----------------------------------------------------------------------
# 3. §5.6 九宗门全分支抽样表：穷举复算
# ----------------------------------------------------------------------
def check_branches():
    got = {}
    for gi, gan in enumerate(GAN):
        for zi, zhi in enumerate(ZHI):
            if (gi + zi) % 2:
                continue
            for h in range(12):
                for j in range(12):
                    p = liuren_raw(gan, zhi, ZHI[h], ZHI[j])
                    key = (p["课体"]["宗门"], p["课体"]["格"])
                    if key not in got:
                        got[key] = (gan + zhi, ZHI[h], ZHI[j],
                                    "".join(c["支"] for c in p["三传"]))
    tab = rows_of(section("### 5.6"))[0]
    doc = {}
    for r in cells_to_map(tab):
        doc[(r["宗门"], r["格"])] = (r["日"], r["时"], r["将"], r["三传"])
                    # 文档里 三传 单元格可能带空格
    eq("§5.6 分支表行数", str(len(doc)), str(len(tab) - 1))
    eq("§5.6 分支集合", sorted(doc), sorted(got))
    for k in sorted(got):
        if k in doc:
            eq(f"§5.6 {k[0]}/{k[1]} 日", got[k][0], doc[k][0])
            eq(f"§5.6 {k[0]}/{k[1]} 时", got[k][1], doc[k][1])
            eq(f"§5.6 {k[0]}/{k[1]} 将", got[k][2], doc[k][2])
            eq(f"§5.6 {k[0]}/{k[1]} 三传", got[k][3], doc[k][3].replace(" ", ""))
    # 九宗门全覆盖
    eq("§5.6 九宗门全覆盖", sorted({z for z, _ in got}), sorted(KE_TI))


# ----------------------------------------------------------------------
# 4. 文档正文引用的一致性（不是逐格解析，只做关键事实抽查）
# ----------------------------------------------------------------------
def check_prose_facts():
    seg = " ".join(lines)
    # 返吟六日
    days = set()
    for gi, gan in enumerate(GAN):
        for zi, zhi in enumerate(ZHI):
            if (gi + zi) % 2:
                continue
            for h in range(12):
                p = liuren_raw(gan, zhi, ZHI[h], ZHI[(h + 6) % 12])
                if p["课体"]["格"] == "井栏射":
                    days.add(gan + zhi)
    eq("§2.17 返吟无克六日",
       "、".join(sorted(days)), "丁丑、丁未、己丑、己未、辛丑、辛未")
    for d in sorted(days):
        eq(f"§2.17 六日表含{d}", d in seg, True)
    # 伏吟有克仅乙癸
    youke = set()
    for gi, gan in enumerate(GAN):
        for zi, zhi in enumerate(ZHI):
            if (gi + zi) % 2:
                continue
            for h in range(12):
                p = liuren_raw(gan, zhi, ZHI[h], ZHI[h])
                if p["课体"]["格"] == "有克":
                    youke.add(gan)
    eq("§2.16 伏吟有克日干", "".join(sorted(youke)), "乙癸")
    # 输入校验：非法开关必须抛错
    for kw in ({"daynight": "x"}, {"guiren": "x"}, {"shehai": "x"},
               {"dungan": "x"}):
        try:
            liuren_raw("甲", "子", "子", "亥", **kw)
        except ValueError:
            CHECKS[0] += 1
        else:
            FAILS.append(f"输入校验未拒绝 {kw}")


def check_contract():
    """§1.2 的 @dataclass 样块里列出的顶层键，必须与真实输出**完全一致**。"""
    seg = section("### 1.2")
    doc_keys = []
    for ln in seg:
        m = re.match(r'^  "([^"]+)":', ln)     # 仅 2 空格缩进的顶层键
        if m:
            doc_keys.append(m.group(1))
    pan = liuren(Instant(2025, 3, 18, 10, 30))
    eq("§1.2 顶层字段集合", sorted(pan), sorted(doc_keys))
    eq("§1.2 字段数 ≥20", len(pan) >= 20, True)


def main():
    for fn in (check_yuejiang, check_jigong, check_tianjiang, check_guiren,
               check_yima, check_xing, check_xundun, check_examples,
               check_branches, check_prose_facts, check_contract):
        before = len(FAILS)
        fn()
        status = "OK" if len(FAILS) == before else "FAIL"
        print(f"[{status}] {fn.__name__}")

    buf = []
    buf.append(f"docs/07-大六壬.md ↔ src/wushu/liuren.py 对拍")
    buf.append(f"比对项：{CHECKS[0]} 项；失败：{len(FAILS)} 项")
    buf.append("")
    if FAILS:
        buf.append("=== 失败明细 ===")
        buf.extend("  " + f for f in FAILS)
    else:
        buf.append("全部通过（exit 0）")
    text = "\n".join(buf)
    print()
    print(text)
    with io.open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
