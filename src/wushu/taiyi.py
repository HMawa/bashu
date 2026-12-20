"""太乙神数（岁计 / 时计）排盘 —— ``docs/08-太乙神数.md`` 的参考实现。

设计要点
--------
* 纯标准库；只依赖 :mod:`wushu.core`（历法与干支的唯一入口是 :class:`Instant`）。
* 每一步在 ``docs/08`` 里都有编号步骤、完整数据表、以及原文验算锚点；
  本模块的常量表与 ``docs/08`` §2 的表格逐项对应（``verify/check_taiyi.py`` 负责对拍）。
* 主锚点是《武備志》卷 169「太乙廟算」的逐步法文与四组完整演算，
  以及《景祐太乙福應經》卷一「推太乙四計總法」「釋十六神所在」「釋九宫所主」等篇。
  两者在积年常数、十六神表、行宫顺序、算的走法上互相印证；
  冲突处一律落成参数开关，并在 ``docs/08`` §4 / §8 说明。
* 本模块**不产出任何吉凶断语**：只输出结构（宫位、数、位置关系的布尔量）。
  原文里「主兵戈」「主旱涝」「臣強君弱」一类占断一律不实现。
* 资料不足处（十神太一 / 三基五福 / 十二运 / 月计 / 日计）只给骨架与
  ``"待核实"`` 标记，绝不编造口诀或数值。

用法::

    from wushu.core import Instant
    from wushu.taiyi import taiyi

    r = taiyi(Instant(2025, 5, 10, 16, 0))
    print(r["太乙"]["宫"], r["主算"]["数"], r["客算"]["数"])
"""
from __future__ import annotations

from .core import ZHI, Instant, gz_str

# =====================================================================
# 1. 基本常数表
# =====================================================================

# 积年 = 西元年 + (10153916 + epoch_offset)
#   epoch_offset = 0 → K = 10153916，与《景祐太乙福應經》三组年锚自洽
#                         （景祐元年甲戌 1034 = 10154950 等，见 docs/08 §2.1）
#   epoch_offset = 1 → K = 10153917，与《武備志》隆慶庚午 1570 = 10155487 自洽
# 两者差 1 算 = 「上元当年是否计入第一算」。
EPOCH_K_BASE = 10153916

# 四计周期常数（《景祐太乙福應經》「推太乙四計總法第二」原文值）
PERIOD = {
    "周法": 360,      # 周紀法 360 = 6 紀 = 5 元（6×60 = 5×72 = 360）
    "紀法": 60,       # 六紀，每紀 60 年
    "元法": 72,       # 五元，每元 72 年
    "小周法": 24,     # 太乙小周：每宫 3 年 × 8 宫
    "大周天": 240,    # 太乙行宫大周：10 × 24（含重复走过的 8 宫）
    "天目周法": 18,   # 文昌（天目）：16 神 + 乾、坤各重留一算
    "計周法": 12,     # 計神
    "八門周法": 240,  # 八门 × 30 年
}
YUAN = ["甲子元", "丙子元", "戊子元", "庚子元", "壬子元"]
JI = ["第一紀", "第二紀", "第三紀", "第四紀", "第五紀", "第六紀"]

# 太乙九宫数（「九宫皆蹉一位」后的宫号，中 5 太乙永不入）
#   一乾 二离 三艮 四震 五中 六兑 七坤 八坎 九巽
GUA_NUM = {"乾": 1, "离": 2, "艮": 3, "震": 4, "中": 5,
           "兑": 6, "坤": 7, "坎": 8, "巽": 9}
NUM_GUA = {v: k for k, v in GUA_NUM.items()}

# 洛书后天宫号（core.PALACE_GUA 的同构），仅用于和奇门 / 八门布宫对齐
GUA_LUOSHU = {"坎": 1, "坤": 2, "震": 3, "巽": 4, "中": 5,
              "乾": 6, "兑": 7, "艮": 8, "离": 9}

# 太乙行宫 8 站（站序 = 太乙宫数，跳过中 5）
#   廟算：「命起一乾、二離、三艮、四震、六兑、七坤、八坎、九巽，並順行，周復始」
TAIYI_XINGGONG = ["乾", "离", "艮", "震", "兑", "坤", "坎", "巽"]

# 外八宫环（罗盘度数递增，与奇门 ORBIT 同序）—— 值与 core.PALACE_GUA 的洛书号一致
#   坎1 → 艮8 → 震3 → 巽4 → 离9 → 坤2 → 兑7 → 乾6
ORBIT8 = [1, 8, 3, 4, 9, 2, 7, 6]
LUOSHU_GUA = {1: "坎", 2: "坤", 3: "震", 4: "巽", 9: "离", 7: "兑", 6: "乾", 8: "艮"}

# 十六神环（序 0..15 = 罗盘度数递增；宫位与间位严格交替）
#   (序, 位, 神名, 类, 该位所临之卦)
SHILIUSHEN: list[tuple[int, str, str, str, str | None]] = [
    (0, "子", "地主", "宫", "坎"),
    (1, "丑", "阳德", "间", None),
    (2, "艮", "和德", "宫", "艮"),
    (3, "寅", "吕申", "间", None),
    (4, "卯", "高丛", "宫", "震"),
    (5, "辰", "太阳", "间", None),
    (6, "巽", "大炅", "宫", "巽"),      # 或作「太炅」，异体
    (7, "巳", "大神", "间", None),
    (8, "午", "大威", "宫", "离"),
    (9, "未", "天道", "间", None),
    (10, "坤", "大武", "宫", "坤"),
    (11, "申", "武德", "间", None),
    (12, "酉", "太簇", "宫", "兑"),    # 或作「大簇」，异体
    (13, "戌", "阴主", "间", None),
    (14, "乾", "阴德", "宫", "乾"),
    (15, "亥", "大义", "间", None),
]
NSHEN = 16


def _k_of_gua(gua: str) -> int:
    """卦 → 十六神环序。"""
    for k, _, _, typ, g in SHILIUSHEN:
        if typ == "宫" and g == gua:
            return k
    raise ValueError(f"非太乙九宫之宫：{gua}")


def _k_of_zhi(z: int) -> int:
    """支序 0..11 → 十六神环序。

    16 环 = 12 支 + 4 维，宫位/间位交替，故支在环上的步长不等：
    子0 丑1 寅3 卯4 辰5 巳7 午8 未9 申11 酉12 戌13 亥15。
    等价闭式：``z + (z + 1) // 3``。
    """
    return z + (z + 1) // 3


def _pos(k: int) -> tuple[str, str, str]:
    """十六神环序 → (位, 神名, 类)。"""
    _, wei, shen, typ, _ = SHILIUSHEN[k % NSHEN]
    return wei, shen, typ


def _label(k: int) -> str:
    wei, shen, typ = _pos(k)
    return f"{wei}{shen}{'宫' if typ == '宫' else '间'}"


def _label_gua(gua: str) -> str:
    """太乙九宫数编号 + 卦名，如 ``三艮``。"""
    return f"{GUA_NUM[gua]}{gua}" if gua != "中" else "五中"


# =====================================================================
# 2. 周期分解：积年 / 元 / 纪 / 局 / 太岁
# =====================================================================

def accumulated_year(year: int, epoch_offset: int = 1) -> int:
    """积年 = 西元年 + K。

    ``epoch_offset``：0 = 《景祐經》常数，1 = 《武備志》常数（默认）。
    """
    if epoch_offset not in (0, 1):
        raise ValueError("epoch_offset 只能取 0 或 1")
    return year + EPOCH_K_BASE + epoch_offset


def split_period(ji: int) -> dict:
    """积年 → 元 / 纪 / 局 / 太岁。

    周法 360 = 6 纪 × 60 = 5 元 × 72（纪 60 年、元 72 年，二者不可整除，
    只是同为 360 的因数组合 —— 这是最容易写错的一条，见 docs/08 §2.2）。
    """
    z = ji % 360
    yuan_seq = ["甲子元", "丙子元", "戊子元", "庚子元", "壬子元"]
    yuan_i = z // 72                      # 0..4
    bureau = z % 72 or 72                 # 局数 1..72
    ji_i = z // 60                        # 纪 0..5
    ji_year = z % 60                      # 入纪年数 0..59
    tai_sui = gz_str((ji % 60 or 60) - 1)  # 「命起甲子算外」→ 1 起算
    return {
        "积年": ji,
        "周法余": z,
        "元": yuan_seq[yuan_i],
        "元序": yuan_i + 1,
        "局": bureau,
        "纪": ji_i + 1,
        "入纪年数": ji_year,
        "太岁": tai_sui,
    }


# =====================================================================
# 3. 太乙行宫（每宫 3 年，24 年一小周，不入中五）
# =====================================================================

GONG_INTRA = ["理天", "理地", "理人"]   # 廟算：「零一爲理天，零二爲理地，零三爲理人」


def taiyi_palace(ji: int) -> dict:
    """积年 → 太乙所在宫。

    ``r = ji % 24``（0 视作 24）；``站 = ceil(r / 3)``；站序即太乙宫数。
    原文验算：10155487 % 240 = 7 → 起乾 3 算、离 3 算、不尽 1
    → 太乙入三艮宫第 1 年（理天）。
    """
    r = ji % 24 or 24
    stand = (r + 2) // 3                  # ceil(r/3) → 1..8
    gua = TAIYI_XINGGONG[stand - 1]
    intra = r - 3 * (stand - 1)           # 1..3
    return {
        "宫": gua,
        "太乙宫数": GUA_NUM[gua],
        "洛书宫": GUA_LUOSHU[gua],
        "行宫小周余": r,
        "站序": GUA_NUM[gua],
        "入宫年数": intra,
        "理": GONG_INTRA[intra - 1],
        "第几站": stand,
    }


# =====================================================================
# 4. 计神 / 文昌（天目）/ 始击（客目）/ 定计目
# =====================================================================

def ji_shen_sui(ji: int) -> int:
    """岁计计神：起寅逆行，积年 % 12 步 → 返回支序 0..11。

    「計神子年起自寅，十二辰中要逆巡」（武備志）。
    验算：10155487 % 12 = 7 → 寅(1) 丑(2) 子(3) 亥(4) 戌(5) 酉(6) 申(7) → 申。
    """
    r = ji % 12 or 12
    return (2 - (r - 1)) % 12


def ji_shen_shi(hour_zhi: int, yang_ju: bool) -> int:
    """时计计神：**按时辰支**起寅（阳局）/ 起申（阴局）逆行。

    武備志原文只给「命子起寅，逆行丑時，是丑即計神」一例，故只认这一口径，
    并在 docs/08 §8 标为 ⚠️待核实（此规则不随积时变化，结构上可疑）。
    """
    return (2 - hour_zhi) % 12 if yang_ju else (8 - hour_zhi) % 12


def wen_chang(ji: int, yin_ju: bool = False) -> dict:
    """文昌（主目 / 天目）：积年 % 18，起申（阳局）或起寅吕申（阴局）顺行十六神，
    遇乾坤（阳局）/ 艮巽（阴局）各重留一算。

    阳局序列（起申，乾、坤重留）：申酉戌乾乾亥子丑艮寅卯辰巽巳午未坤坤
    验算：n = 13 → 巽（大炅）✓；n = 14 → 巳（大神）✓
    阴局序列（起寅吕申，艮、巽重留）：寅卯辰巽巽巳午未申酉戌乾亥子丑艮艮
    """
    n = ji % 18 or 18
    if yin_ju:
        start, dup = 3, (2, 6)            # 吕申(寅)；和德(艮)、大炅(巽)
    else:
        start, dup = 11, (14, 10)         # 武德(申)；阴德(乾)、大武(坤)
    seq: list[int] = []
    k = start
    while len(seq) < 18:
        seq.append(k)
        if k in dup:
            seq.append(k)
        k = (k + 1) % NSHEN
    idx = seq[n - 1]
    return {"环序": idx, "位": _pos(idx)[0], "神": _pos(idx)[1], "余数": n}


def rotate_to(wen_chang_k: int, anchor_k: int, base_k: int) -> int:
    """天盘刚体旋转：把「天盘锚 anchor_k」加在「地盘锚 base_k」上，看文昌所临。

    始击：anchor = 计神，base = 和德(艮, 环序 2)
    定计目：anchor = 岁合，base = 岁支
    返回旋转后文昌所临的十六神环序。
    """
    off = (base_k - anchor_k) % NSHEN
    return (wen_chang_k + off) % NSHEN


def liu_he(z: int) -> int:
    """六合（岁合）：子丑 寅亥 卯戌 辰酉 巳申 午未。"""
    return (1 - z) % 12


# =====================================================================
# 5. 主算 / 客算
# =====================================================================

def suan(start_k: int, taiyi_gua: str) -> tuple[int, list[dict]]:
    """自二目所在位起，沿外八宫环前行，至太乙宫**前一位**止。

    * 宫位（8 个正宫位）加其「太乙九宫数」；
    * 间神位只在**起算位**时加 1（中途经过的间神位不计）；
    * 若二目恰临太乙宫，「只依其宫得算便住」。

    原文五例全部由本函数复现（见 docs/08 §5 与 §3 Step 6）：
    主算 33 / 客算 10 / 时计主算 16 / 时计客算 15 / 月计主算 1 / 定计 24。
    """
    total = 0
    detail: list[dict] = []
    k = start_k
    while True:
        _, wei, shen, typ, gua = SHILIUSHEN[k]
        if typ == "宫":
            assert gua is not None
            n = GUA_NUM[gua]
            if gua == taiyi_gua:
                if k == start_k:
                    total += n
                    detail.append({"位": wei, "神": shen, "取值": n,
                                   "注": "二目临太乙宫，只依其宫得算便住"})
                break
            total += n
            detail.append({"位": wei, "神": shen, "取值": n,
                           "注": "宫位，加太乙九宫数"})
        elif k == start_k:
            total += 1
            detail.append({"位": wei, "神": shen, "取值": 1,
                           "注": "间神位起算一"})
        k = (k + 1) % NSHEN
    return total, detail


def general_palace(calc: int) -> int:
    """大将宫 = 算去十取零；若恰为十的整倍数，则「以九去之」（算 mod 9，0 视作 9）。

    验算：10→1、40→4、33→3、16→6、24→4、15→5（中宫）、1→1。
    """
    r = calc % 10
    if r:
        return r
    return calc % 9 or 9


def vice_palace(gp: int) -> int:
    """参将宫 = 三因大将宫数，满十去之（大将宫 1..9 → 3..27，mod 10 永不为 0）。

    验算：3→9、1→3、6→8、4→2、5→5。
    """
    return (gp * 3) % 10


def suan_struct(calc: int, taiyi_gua: str, start_k: int) -> dict:
    """算的结构分类。只输出可判定的结构量，**不做吉凶推论**。

    「和 / 不和」按武備志的两条并存口径各算一次（原文两说并存，
    王希明《金鏡》另有一套纯阳/杂阳分类，本库不实现，见 docs/08 §8）：
      A. 太乙宫阴阳 × 算奇偶：阳宫(坎艮震巽)得偶、阴宫(乾离兑坤)得奇为「和」；
         阳宫得奇为「重阳」、阴宫得偶为「重阴」，皆为「不和」。
      B. 二目所临之位阴阳 × 算奇偶：宫位为阳、间神位为阴；同为不和。
    """
    yang_palace = taiyi_gua in ("坎", "艮", "震", "巽")
    odd = calc % 2 == 1
    kou_a_he = (yang_palace and not odd) or ((not yang_palace) and odd)
    if yang_palace and odd:
        kou_a = "重阳（不和）"
    elif (not yang_palace) and (not odd):
        kou_a = "重阴（不和）"
    else:
        kou_a = "和"
    start_yang = SHILIUSHEN[start_k][3] == "宫"
    kou_b_he = (start_yang and not odd) or ((not start_yang) and odd)
    if start_yang and odd:
        kou_b = "目在阳位得奇（不和）"
    elif (not start_yang) and (not odd):
        kou_b = "目在阴位得偶（不和）"
    else:
        kou_b = "和"
    s = str(calc)
    return {
        "数": calc,
        "位数": len(s),
        "单数": calc < 10,
        "奇偶": "奇" if odd else "偶",
        "含一": "1" in s,
        "含五": "5" in s,
        "太乙宫阴阳": "阳宫" if yang_palace else "阴宫",
        "口径A_太乙宫": {"和": kou_a_he, "判": kou_a},
        "口径B_二目位": {"和": kou_b_he, "判": kou_b},
    }


# =====================================================================
# 6. 八门（直使与布宫）
# =====================================================================

GATE8 = ["开门", "休门", "生门", "伤门", "杜门", "景门", "死门", "惊门"]
GATE_YANG = ["开门", "生门", "惊门", "休门"]    # 阳遁四门
GATE_YIN = ["杜门", "死门", "伤门", "景门"]     # 阴遁四门


def gates_year(ji: int, taiyi_gua: str) -> dict:
    """岁计八门：直使 = GATE8[(积年 % 240) // 30]；直使加太乙宫，左旋布八宫。

    验算：10155488（辛未）% 240 = 128，128 // 30 = 4 → 杜门；
    太乙在艮 8（洛书），沿环前行 → 杜艮 景震 死巽 惊离 开坤 休兑 生乾 伤坎 ✓
    """
    r = ji % 240
    zhi_shi = GATE8[r // 30]
    start = ORBIT8.index(GUA_LUOSHU[taiyi_gua])
    zhi_shi_i = GATE8.index(zhi_shi)
    cells = []
    for d in range(8):
        luo = ORBIT8[(start + d) % 8]
        gate = GATE8[(zhi_shi_i + d) % 8]
        cells.append({"宫": luo, "卦": LUOSHU_GUA[luo], "门": gate})
    return {"直使门": zhi_shi, "门周余": r, "布宫": cells}


# =====================================================================
# 7. 位置关系（纯结构判定，不含吉凶）
# =====================================================================

REL_NAMES = ["掩", "外击", "内击", "外迫", "内迫", "囚", "关", "格", "对",
             "四郭固", "郭杜", "执提"]


def _gua_of_num(n: int, center_policy: str) -> str | None:
    """大将/参将的宫号 → 卦。center_policy：stay 保留中宫不下环，push_kun 寄坤 2。"""
    if n == 5:
        return "坤" if center_policy == "push_kun" else None
    return NUM_GUA[n]


def relations(taiyi_gua: str, wenchang_k: int, shiji_k: int,
              generals: dict[str, int],
              center_policy: str, gates: dict,
              zhu_calc: int, ke_calc: int) -> dict:
    """太乙与二目 / 四将 / 八门的相对位置关系。

    判据全部来自《景祐太乙福應經》卷三「釋掩」「釋擊」「釋迫」「釋囚」
    「釋關」「釋格」「釋對」「釋四郭固」「釋郭杜」「釋執提」，只判命中与否。
    原文的「前一宫 / 后一宫」「对宫」「冲」几种距离口径本身有歧义，
    本函数取「环上相隔 2 位 = 隔一宫」「相隔 8 位 = 相冲」两种读法，见 docs/08 §8。
    """
    base = _k_of_gua(taiyi_gua)

    def dist(k: int) -> int:
        """沿环从太乙向前走到 k 的步数（0..15）。"""
        return (k - base) % NSHEN

    # 四将（大小四将）落环；落中 5 且 center_policy=stay 者不入环，跳过
    four: list[tuple[str, int]] = []
    for name, n in generals.items():
        g = _gua_of_num(n, center_policy)
        if g is None:
            continue
        four.append((name, _k_of_gua(g)))

    def near(k: int) -> bool:
        """在太乙左侧（含紧邻间位「辰」与隔一宫位）。"""
        d = dist(k)
        return d in (1, 2)

    def near_back(k: int) -> bool:
        d = dist(k)
        return d != 0 and (16 - d) in (1, 2)

    # 掩：始击将临太乙宫
    yan = shiji_k == base
    # 击：始击在太乙前一宫为外击、后一宫为内击
    wai_ji = dist(shiji_k) == 2
    nei_ji = dist(shiji_k) == 14
    # 迫：上目（文昌）与大小四将在太乙左右；原文「下目无迫义，惟上目有之」
    wai_po = near(wenchang_k) or any(near(k) for _, k in four)
    nei_po = near_back(wenchang_k) or any(near_back(k) for _, k in four)
    # 囚：文昌及主客大小四将与太乙同宫
    qiu = (wenchang_k == base) or any(k == base for _, k in four)
    # 关：主客数齐，或与太乙同宫
    guan = (zhu_calc == ke_calc) or qiu
    # 格：大小四将与太乙对宫（相冲，环上相隔 8 位）
    ge = any(dist(k) == 8 for _, k in four)
    # 对：二目与太乙冲而相当
    dui = dist(wenchang_k) == 8 or dist(shiji_k) == 8
    # 四郭固：文昌囚太乙宫，兼四将併宫
    sigure = (wenchang_k == base) and bool(four)
    # 郭杜：客参将与文昌併，或主参将与客大将併
    gd = (generals.get("主参将") == generals.get("客大将"))
    # 执提：太乙与开、生二门冲合 —— 原文「假令开门为直事，不可与开门冲合」
    zhi_ti = gates.get("直使门") in ("开门", "生门")

    flag = {"掩": yan, "外击": wai_ji, "内击": nei_ji,
            "外迫": wai_po, "内迫": nei_po, "囚": qiu, "关": guan,
            "格": ge, "对": dui, "四郭固": sigure, "郭杜": gd, "执提": zhi_ti}
    return {"命中": [n for n in REL_NAMES if flag.get(n)], **flag}


# =====================================================================
# 8. 主入口
# =====================================================================

_FORBIDDEN = "本模块只输出结构与位置关系，不产出任何吉凶断语（见 docs/08 引言）。"


def taiyi(inst: Instant, *,
          scope: str = "year",
          epoch_offset: int = 1,
          year_rule: str = "lichun",
          center_policy: str = "stay",
          zhuke_rule: str = "wenchang",
          leap_rule: str = "none",
          hour_ji: int | None = None,
          hour_jishen_rule: str = "zhi",
          epoch_year: int | None = None,
          ju_rule: str = "standard") -> dict:
    """太乙神数排盘（岁计 / 时计）。

    :param inst: 时刻（历法与干支的唯一入口，见 ``docs/00``）。
    :param scope: ``"year"`` 岁计（默认） 或 ``"hour"`` 时计。
    :param epoch_offset: 积年起算档位，0/1，见 :data:`EPOCH_K_BASE`。
    :param year_rule: ``"lichun"`` 立春换年（默认） 或 ``"lunar"`` 正月初一换年。
    :param center_policy: 大将/参将算得中 5 时的处理，``"stay"``（默认，原文「不出中宫」）
        或 ``"push_kun"``（寄坤 2，⚠️非太乙原文，仅为兼容另派）。
    :param zhuke_rule: 主客分界，``"wenchang"``（文昌为主目、始击为客目，默认）
        或 ``"shiji"``（对调，⚠️少数本以始击为主目）。
    :param leap_rule: 闰年处理。岁计口径下 ``"none"`` 与 ``"lunar"`` **等价**
        （积年按年不按月，本来就不涉闰）；保留该开关是为接月计/日计骨架，见 docs/08 §4.4。
    :param hour_ji: 时计的「积时」数。原文的日计积依赖古历分数
        （閏月法三十二分五十七秒 / 日平會法二十九日五十一分零六秒），本库不解算，
        必须显式传入；不给则抛 ``ValueError``，见 docs/08 §4.5。
    :param hour_jishen_rule: 时计计神口径，``"zhi"``（原文，按时辰支起寅/起申逆行）
        或 ``"ji"``（按积时 % 12，岁计口径类推，⚠️）。
    :param epoch_year: 直接指定积年（覆盖 ``epoch_offset`` 推算），用于原文明载的年份复核。
    :param ju_rule: 时计的阴/阳局口径。``"standard"``（默认）= 原文五组演算实际所用，
        一律用阳序，可完整复现原文；``"season"`` = 按冬至/夏至分阴阳局并启用
        《景祐》阴遁天目与阴局计神之说（与本库主锚点演算冲突，见 docs/08 §4.4）。
    """
    if scope not in ("year", "hour"):
        raise ValueError('scope 只能是 "year" 或 "hour"')
    if center_policy not in ("stay", "push_kun"):
        raise ValueError('center_policy 只能是 "stay" 或 "push_kun"')
    if zhuke_rule not in ("wenchang", "shiji"):
        raise ValueError('zhuke_rule 只能是 "wenchang" 或 "shiji"')
    if leap_rule not in ("none", "lunar"):
        raise ValueError('leap_rule 只能是 "none" 或 "lunar"')
    if year_rule not in ("lichun", "lunar"):
        raise ValueError('year_rule 只能是 "lichun" 或 "lunar"')
    if ju_rule not in ("standard", "season"):
        raise ValueError('ju_rule 只能是 "standard" 或 "season"')

    # ---- 基准年 / 积年 ------------------------------------------------
    if year_rule == "lunar" and inst.year_divide != "lunar":
        year = inst.lunar.year
    else:
        year = inst.bazi_year
    ji = epoch_year if epoch_year is not None else accumulated_year(year, epoch_offset)

    # 岁计用积年，时计用积时（原文：积时 % 360 → % 72 局、% 24 太乙宫、% 18 文昌）
    if scope == "hour":
        if hour_ji is None:
            raise ValueError("scope='hour' 必须显式传入 hour_ji（积时）；"
                             "日计积依赖古历分数，本库不解算，见 docs/08 §4.5")
        base = hour_ji
    else:
        base = ji

    warnings: list[str] = []
    # ---- 时计：阳局 / 阴局 --------------------------------------------
    lam = inst.solar_longitude
    season_yang = (lam >= 270.0) or (lam < 90.0)   # 冬至 ~ 夏至 为阳局
    # 「标准」= 原文五组演算实际所用口径（不分阴阳局，一律用阳序）；
    # 「season」= 《景祐》阴遁天目/时计阴局之说（与本库主锚点演算冲突，见 docs/08 §4.4）
    yang_ju = True if ju_rule == "standard" else season_yang

    out: dict = {
        "术": "太乙神数",
        "计": "岁计" if scope == "year" else "时计",
        "积年": ji,
        "基准年": year,
        "太岁": gz_str((ji % 60 or 60) - 1),
        "开关": {
            "scope": scope,
            "epoch_offset": epoch_offset,
            "year_rule": year_rule,
            "center_policy": center_policy,
            "zhuke_rule": zhuke_rule,
            "leap_rule": leap_rule,
            "hour_jishen_rule": hour_jishen_rule,
            "ju_rule": ju_rule,
        },
        "说明": _FORBIDDEN,
    }

    # ---- 太乙行宫 ------------------------------------------------------
    tp = taiyi_palace(base)
    taiyi_gua = tp["宫"]
    out["太乙"] = {
        "宫": taiyi_gua,
        "太乙宫数": tp["太乙宫数"],
        "洛书宫": tp["洛书宫"],
        "标号": _label_gua(taiyi_gua),
        "第几站": tp["第几站"],
        "入宫年数": tp["入宫年数"],
        "理": tp["理"],
        "行宫小周余": tp["行宫小周余"],
        "行宫序列": TAIYI_XINGGONG,
    }

    # ---- 计神 / 文昌 / 始击 -------------------------------------------
    if scope == "year":
        zs = ji_shen_sui(ji)
        js_rule_used = "岁计：起寅逆行，积年 % 12"
    else:
        hz = ZHI.index(inst.hour_zhi)
        if hour_jishen_rule == "zhi":
            zs = ji_shen_shi(hz, yang_ju)
            js_rule_used = ("时计：按时辰支起寅逆行（阳局）" if yang_ju
                            else "时计：按时辰支起申逆行（阴局）")
        else:
            zs = (3 - (ji % 12 or 12)) % 12
            js_rule_used = "时计：借岁计口径（积时 % 12 起寅逆行）"
        warnings.append("时计计神口径仅有一例原文，⚠️待核实")

    wc = wen_chang(base, yin_ju=(scope == "hour" and not yang_ju))
    wc_k = wc["环序"]

    # 始击：计神加和德(艮, 环序 2)，看文昌所临
    sj_k = rotate_to(wc_k, _k_of_zhi(zs), 2)

    out["计神"] = {"支": ZHI[zs], "支序": zs, "口径": js_rule_used}
    out["文昌"] = {"环序": wc_k, "位": wc["位"], "神": wc["神"],
                   "标注": _label(wc_k), "积年余18": wc["余数"]}
    out["始击"] = {"环序": sj_k, "位": _pos(sj_k)[0], "神": _pos(sj_k)[1],
                   "标注": _label(sj_k),
                   "口径": "计神加和德（艮）上，看文昌所临"}

    # 主目 / 客目（zhuke_rule 只改标签，不改算法）
    if zhuke_rule == "wenchang":
        zhu_k, ke_k = wc_k, sj_k
    else:
        zhu_k, ke_k = sj_k, wc_k
        warnings.append("zhuke_rule=shiji：主客目对调，⚠️非主锚点口径")
    out["主目"] = _label(zhu_k)
    out["客目"] = _label(ke_k)

    # ---- 主算 / 客算 ---------------------------------------------------
    zhu_calc, zhu_detail = suan(zhu_k, taiyi_gua)
    ke_calc, ke_detail = suan(ke_k, taiyi_gua)
    zg = general_palace(zhu_calc)
    kg = general_palace(ke_calc)
    zc = vice_palace(zg)
    kc = vice_palace(kg)
    out["主算"] = {
        "数": zhu_calc,
        "走位": zhu_detail,
        "主大将宫数": zg,
        "主大将宫": _gua_of_num(zg, center_policy) or "中",
        "主参将宫数": zc,
        "主参将宫": _gua_of_num(zc, center_policy) or "中",
        "结构": suan_struct(zhu_calc, taiyi_gua, zhu_k),
    }
    out["客算"] = {
        "数": ke_calc,
        "走位": ke_detail,
        "客大将宫数": kg,
        "客大将宫": _gua_of_num(kg, center_policy) or "中",
        "客参将宫数": kc,
        "客参将宫": _gua_of_num(kc, center_policy) or "中",
        "结构": suan_struct(ke_calc, taiyi_gua, ke_k),
    }
    if zg == 5 or kg == 5 or zc == 5 or kc == 5:
        warnings.append("有将落中 5 宫：原文作「不出中宫」，⚠️见 docs/08 §4.2")

    # ---- 定计（客重审，岁计专有）---------------------------------------
    dingji: dict | None = None
    if scope == "year":
        nian_zhi = ZHI.index(out["太岁"][1])
        he_zhi = liu_he(nian_zhi)
        dj_k = rotate_to(wc_k, _k_of_zhi(he_zhi), _k_of_zhi(nian_zhi))
        dj_calc, dj_detail = suan(dj_k, taiyi_gua)
        djg = general_palace(dj_calc)
        djc = vice_palace(djg)
        dingji = {
            "定计目": _label(dj_k),
            "环序": dj_k,
            "岁支": ZHI[nian_zhi],
            "岁合": ZHI[he_zhi],
            "口径": "以岁合加岁支上，看文昌所临",
            "数": dj_calc,
            "走位": dj_detail,
            "定计大将宫数": djg,
            "定计大将宫": _gua_of_num(djg, center_policy) or "中",
            "定计参将宫数": djc,
            "定计参将宫": _gua_of_num(djc, center_policy) or "中",
            "所属": "客重审",
        }
    out["定计"] = dingji

    # ---- 八将 ----------------------------------------------------------
    def _gw(n: int) -> str:
        """大将/参将的宫号写法：太乙九宫数 + 卦，如「3宫·艮」。"""
        return f"{n}宫·{_gua_of_num(n, center_policy) or '中'}"

    out["八将"] = [
        {"将": "太乙", "别名": "监将", "位": _label_gua(taiyi_gua), "类": "宫"},
        {"将": "文昌", "别名": "主上将/主目/天目", "位": _label(wc_k), "类": _pos(wc_k)[2]},
        {"将": "始击", "别名": "客上将/客目", "位": _label(sj_k), "类": _pos(sj_k)[2]},
        {"将": "主大将", "别名": "太白(金)", "位": _gw(zg), "类": "宫",
         "宫": _gua_of_num(zg, center_policy) or "中"},
        {"将": "主参将", "别名": "—", "位": _gw(zc), "类": "宫",
         "宫": _gua_of_num(zc, center_policy) or "中"},
        {"将": "客大将", "别名": "辰星(水)", "位": _gw(kg), "类": "宫",
         "宫": _gua_of_num(kg, center_policy) or "中"},
        {"将": "客参将", "别名": "—", "位": _gw(kc), "类": "宫",
         "宫": _gua_of_num(kc, center_policy) or "中"},
        {"将": "计神", "别名": "—", "位": ZHI[zs], "类": "支"},
    ]

    # ---- 十六神落位表 --------------------------------------------------
    occupants: dict[int, list[str]] = {}
    for name, k in (("文昌", wc_k), ("始击", sj_k)):
        occupants.setdefault(k, []).append(name)
    cells = []
    for k, wei, shen, typ, gua in SHILIUSHEN:
        cells.append({
            "序": k, "位": wei, "神": shen, "类": typ,
            "卦": gua, "太乙宫数": GUA_NUM[gua] if gua else None,
            "载将": occupants.get(k, []),
        })
    out["十六神"] = cells

    # ---- 八门 ----------------------------------------------------------
    gates = gates_year(base, taiyi_gua)
    out["八门"] = gates

    # ---- 位置关系 ------------------------------------------------------
    rel = relations(taiyi_gua, wc_k, sj_k,
                    {"主大将": zg, "主参将": zc, "客大将": kg, "客参将": kc},
                    center_policy, gates, zhu_calc, ke_calc)
    out["位置关系"] = rel
    out["主客数齐"] = zhu_calc == ke_calc

    # ---- 骨架：未实现 / 待核实 -----------------------------------------
    out["未实现"] = {
        "十神太一": {
            "名称": ["五福", "大游", "小游", "君基", "臣基", "民基",
                     "四神", "天乙", "地乙", "直符"],
            "说明": "仅存名称与源流（《梦溪笔谈》「十神太一，一曰太一…」、"
                    "《古今圖書集成》藝術典 697–699 卷）。起局、周法、行宫各本互异，"
                    "未取得一致原文，本库**不实现、不给任何数值**。",
            "状态": "骨架·资料不足",
        },
        "三基五福": {
            "名称": ["君基太乙", "臣基太乙", "民基太乙", "五福太乙"],
            "说明": "同上；三基与五福的推法在《古今圖書集成》中零散且与十神混称，资料不足。",
            "状态": "骨架·资料不足",
        },
        "十二运/十二神": {
            "候选所指": [
                "四计（岁/月/日/时）之误称",
                "大游/小游太乙之十二运",
                "十二辰神（计神所行十二辰）",
            ],
            "说明": "在所查《景祐太乙福應經》全帙篇目与《武備志》卷 169 中均未见"
                    "「十二运」的算法定义。三说不足以定论，本库只提供十二支环枚举"
                    "（见十六神表的 12 支位），**不实现十二运**。",
            "状态": "骨架·资料不足",
        },
        "日计": {
            "说明": "原文用「閏月法三十二分五十七秒」「日平會法二十九日五十一分零六秒」"
                    "推积日，含古历分数，本库无法可靠复原，只给公式骨架。",
            "状态": "骨架·待核实",
        },
        "月计": {
            "说明": "月实 = (积年 − 1) × 12，再 % 3600 → % 360 → % 72；"
                    "但原文的局数口径存在刻误（「七入丙子元第三局」一句自相矛盾），"
                    "本库只给公式骨架。",
            "状态": "骨架·待核实",
        },
    }
    out["待核实"] = warnings or ["无"]
    out["待核实"] = list(dict.fromkeys(
        [w for w in out["待核实"] if w != "无"] + [
            "积年起算：本库默认 epoch_offset=1（K=10153917，合《武備志》五组演算）；"
            "《景祐》三组明载年份合 K=10153916，差 1 算，见 docs/08 §4.1",
            "八将口径：定计目/定计大将是否计入八将各本不一，本库八将取"
            "「太乙/文昌/始击/主大将/主参将/客大将/客参将/计神」，定计另列为派生",
            "数不和口径 B（二目位阴阳）所据「张良说」所列阳位七宫漏巽，见 docs/08 §8",
        ]))

    # ---- 周期分解 / 时计附加信息 ---------------------------------------
    out["节"] = split_period(base)
    if scope == "hour":
        out["时计"] = {
            "积时": base,
            "season阳局": season_yang,
            "采用阳局": yang_ju,
            "公式": "积时 = (日计积 − 1) × 12 + 时数；再 % 360 → % 60 得纪、"
                    "% 72 得局、% 24 得太乙宫、% 18 得文昌",
        }
        out["待核实"] = list(out["待核实"]) + [
            "时计计神/文昌的阴局（夏至后）之说与本库主锚点演算冲突，"
            "默认 ju_rule='standard' 不启用，见 docs/08 §4.4",
        ]
        out["八门"]["说明"] = ("时计八门的原文口径未见明载，此处按岁计公式以积时代入，"
                              "⚠️待核实")
    else:
        out["时计"] = None

    out["待核实"] = list(dict.fromkeys(out["待核实"]))
    return out


__all__ = [
    "taiyi", "accumulated_year", "split_period", "taiyi_palace",
    "ji_shen_sui", "ji_shen_shi", "wen_chang", "liu_he", "rotate_to",
    "suan", "general_palace", "vice_palace", "suan_struct",
    "gates_year", "relations",
    "SHILIUSHEN", "TAIYI_XINGGONG", "GATE8", "ORBIT8", "GUA_NUM",
    "PERIOD", "YUAN", "JI", "EPOCH_K_BASE",
]
