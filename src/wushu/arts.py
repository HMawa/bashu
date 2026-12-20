"""五术各自的排盘函数。每个函数只依赖 ``wushu.core``，互不调用 —— 这是"统一内核"的前提：
五术共享同一份历法与数据表，但各自的结构层彼此独立，融合留给 ``wushu.unified``。

返回结构统一为 dict（可直接 JSON 序列化），键名与 docs/01–05 的字段名对齐。
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterable, Sequence

from .core import (  # noqa: E402
    BEI_KE, BEI_SHENG, CANG_GAN, CHANGSHENG, GAN, GUA64, GUA_WX, HOUR_ZHI_NAMES,
    KE, LIUSHEN, LIUSHEN_START, PALACE_DIR, PALACE_GUA, PALACE_WX, SHENG,
    SHENG12, SHENGXIAO, SHI_BY_SEQ, TERMS24, TRI, WX, WX_GAN, WX_ZHI, XIANG,
    XIANG_INV, XIANTIAN, XIANTIAN_INV, ZHI, ZHI2PAL, Instant, bian_gua, bits_of,
    changsheng, cuo_gua, fix, gong_info, gua_name, gua_of, gz_index, gz_of, name_to_tri,
    gz_str, hu_gua, jdn, liuqin, najia_lines, nayin, shi_ying, shishen,
    solar_term_jd, tri_of, wrap9, wuhu_dun, xun_kong, xun_name, ymd_from_jdn,
    zong_gua,
)
from .options import DEFAULT_OPTIONS, MUTAGEN_TABLES, Options

# =====================================================================
# 公共小工具
# =====================================================================

WANG_STATE = ["旺", "相", "休", "囚", "死"]
#: 旺衰权重（docs/04 §5）：断卦得分必须乘权重，否则会得出与原文相反的结论
W_COEF = {"旺": 1.4, "相": 1.2, "休": 0.8, "囚": 0.6, "死": 0.4}


def wangshuai(wx: str, month_wx: str) -> str:
    """五行在某月令下的旺相休囚死：当令者旺，令生者相，生令者休，克令者囚，令克者死。"""
    if wx == month_wx:
        return "旺"
    if SHENG[month_wx] == wx:
        return "相"
    if SHENG[wx] == month_wx:
        return "休"
    if KE[wx] == month_wx:
        return "囚"
    return "死"


def _relation(me: str, other: str) -> str:
    """五行关系短语（以 ``me`` 为主体看 ``other``）。"""
    if me == other:
        return "比和"
    if SHENG[me] == other:
        return "我生"
    if SHENG[other] == me:
        return "生我"
    if KE[me] == other:
        return "我克"
    return "克我"


# =====================================================================
# 一、八字
# =====================================================================

#: 十二节（月建边界）对应的黄经
JIE_DEGS = [315, 345, 15, 45, 75, 105, 135, 165, 195, 225, 255, 285]
JIE_NAMES = ["立春", "惊蛰", "清明", "立夏", "芒种", "小暑",
             "立秋", "白露", "寒露", "立冬", "大雪", "小寒"]


def _jie_times(year: int, tz: float) -> list[float]:
    """某公历年 12 个「节」的本地 JD，按时间升序。"""
    out = []
    for deg in JIE_DEGS:
        jt = solar_term_jd(year, deg) + tz / 24.0
        # 小寒/大寒 落在次年 1 月：solar_term_jd(y, 285) 即当年 1 月
        out.append(jt)
    return sorted(out)


def bazi(inst: Instant) -> dict:
    """四柱排盘（含藏干十神、纳音、十二长生、旬空、旺衰、大运）。"""
    pillars = inst.pillars()
    gz = {k: gz_index(v[0], v[1]) for k, v in pillars.items()}
    day_gan = pillars["日柱"][0]
    month_wx = WX_ZHI[inst.month_zhi]

    canggan = {}
    shishen_map = {}
    for pos, zhi in ((1, pillars["年柱"][1]), (2, pillars["月柱"][1]),
                     (3, pillars["日柱"][1]), (4, pillars["时柱"][1])):
        canggan[f"{pos}柱"] = CANG_GAN[zhi]
        shishen_map[f"{pos}柱"] = [shishen(day_gan, g) for g in CANG_GAN[zhi]]
    # 天干十神（日干本身为「我」）
    gan_shishen = {"年干": shishen(day_gan, pillars["年柱"][0]),
                   "月干": shishen(day_gan, pillars["月柱"][0]),
                   "日干": "日主",
                   "时干": shishen(day_gan, pillars["时柱"][0])}

    kong = {"年柱": xun_kong(gz["年柱"]), "日柱": xun_kong(gz["日柱"])}
    nayin_map = {k: nayin(v) for k, v in gz.items()}
    sheng12 = {
        "年支": changsheng(day_gan, pillars["年柱"][1]),
        "月支": changsheng(day_gan, pillars["月柱"][1]),
        "日支": changsheng(day_gan, pillars["日柱"][1]),
        "时支": changsheng(day_gan, pillars["时柱"][1]),
    }
    # 五行统计（天干 + 地支本气），用于 unified 的五行天平
    counts = {w: 0 for w in "木火土金水"}
    for st in ("年柱", "月柱", "日柱", "时柱"):
        counts[WX_GAN[pillars[st][0]]] += 1
        counts[WX_ZHI[pillars[st][1]]] += 1

    return {
        "术": "八字",
        "四柱": pillars,
        "日主": day_gan,
        "日主五行": WX_GAN[day_gan],
        "月令": inst.month_zhi,
        "月令五行": month_wx,
        "天干十神": gan_shishen,
        "藏干": canggan,
        "藏干十神": shishen_map,
        "纳音": nayin_map,
        "十二长生": sheng12,
        "旬空": kong,
        "旺衰": {w: wangshuai(w, month_wx) for w in "木火土金水"},
        "五行计数": counts,
        "大运": dayun(inst),
        "说明": "节气月建；立春换年；日柱 (JDN+49)%60",
    }


def dayun(inst: Instant) -> dict:
    """大运：阳男阴女顺行、阴男阳女逆行；起运 = 距节天数 ÷ 3。"""
    ygan = gz_of(inst.year_gz)[0]
    yang = GAN.index(ygan) % 2 == 0
    gender = getattr(inst, "gender", "male")
    forward = (gender == "male") == yang
    jies = (_jie_times(inst.y - 1, inst.tz) + _jie_times(inst.y, inst.tz)
            + _jie_times(inst.y + 1, inst.tz))
    now = inst.jd_local
    if forward:
        nxt = next(j for j in jies if j > now)
        days = nxt - now
    else:
        prev = max(j for j in jies if j <= now)
        days = now - prev
    years = days / 3.0
    start_age = math.floor(years)
    row = []
    mgz = inst.month_gz
    step = 1 if forward else -1
    for k in range(1, 9):
        n = (mgz + step * k) % 60
        row.append({"序": k, "起止虚岁": (start_age + 10 * (k - 1), start_age + 10 * k - 1),
                    "干支": gz_str(n)})
    return {"起运虚岁": start_age, "起运年": inst.y + start_age,
            "方向": "顺行" if forward else "逆行",
            "距节天数": round(days, 2), "大运": row}


# =====================================================================
# 二、梅花易数
# =====================================================================

def _mod(n: int, m: int) -> int:
    """余 0 取 m（梅花/六爻的「取数」口径）。"""
    r = n % m
    return r if r != 0 else m


def meihua_time(inst: Instant) -> dict:
    """时间起卦：上卦=(年支序+月+日) mod 8，下卦=+时支序 mod 8，动爻=总和 mod 6。"""
    lun = inst.lunar
    year_zhi_seq = ZHI.index(gz_of(inst.year_gz)[1]) + 1     # 子=1
    hour_seq = ZHI.index(inst.hour_zhi) + 1                  # 子=1
    s1 = year_zhi_seq + lun.month + lun.day
    up = _mod(s1, 8)
    s2 = s1 + hour_seq
    lo = _mod(s2, 8)
    moving = _mod(s2, 6)
    upper, lower = XIANTIAN_INV[up], XIANTIAN_INV[lo]
    return _meihua_assemble(inst, upper, lower, moving,
                            basis=f"年支序{year_zhi_seq}+月{lun.month}+日{lun.day}={s1}；"
                                  f"+时支序{hour_seq}={s2}")


def meihua_numbers(inst: Instant, *nums: int) -> dict:
    """报数起卦：第一个数定上卦、第二个定下卦、两数之和定动爻。"""
    if len(nums) < 2:
        raise ValueError("报数起卦至少需要两个数")
    up = _mod(nums[0] % 8 or 8, 8)
    lo = _mod(nums[1] % 8 or 8, 8)
    moving = _mod((nums[0] + nums[1]) % 6 or 6, 6)
    return _meihua_assemble(inst, XIANTIAN_INV[up], XIANTIAN_INV[lo], moving,
                            basis=f"报数 {list(nums)}")


def _meihua_assemble(inst: Instant, upper: str, lower: str, moving: int,
                     basis: str) -> dict:
    b = bits_of(upper, lower)
    name = gua_name(upper, lower)
    hu = hu_gua(b)
    bian = bian_gua(b, [moving])
    cuo = cuo_gua(b)
    zong = zong_gua(b)
    if moving <= 3:                 # 动爻在下卦 → 下卦为用、上卦为体
        ti, yong = upper, lower
    else:
        ti, yong = lower, upper
    month_wx = WX_ZHI[inst.month_zhi]
    ti_wx, yong_wx = GUA_WX[ti], GUA_WX[yong]
    hu_ti, hu_yong = hu[0], hu[1]    # 互卦上=内卦体，下=外卦用（沿用同一口径）
    bian_up, bian_lo, bian_name = bian
    scores = {
        "体用": _relation(ti_wx, yong_wx),
        "体互": _relation(ti_wx, GUA_WX[hu_ti]),
        "体变": _relation(ti_wx, GUA_WX[bian_lo if moving <= 3 else bian_up]),
    }
    total = 0.0
    for rel, wx in ((scores["体用"], yong_wx), (scores["体互"], GUA_WX[hu_ti]),
                    (scores["体变"], GUA_WX[bian_lo if moving <= 3 else bian_up])):
        s = W_COEF[wangshuai(wx, month_wx)]
        if rel == "生我":
            total += 1.0 * s
        elif rel == "比和":
            total += 0.6 * s
        elif rel == "我克":
            total += 0.3 * s
        elif rel == "我生":
            total -= 0.3 * s
        else:                      # 克我
            total -= 1.0 * s
    return {
        "术": "梅花易数",
        "起卦依据": basis,
        "值年干支": gz_str(inst.year_gz),
        "农历": inst.lunar.text,
        "时辰": inst.hour_zhi + "时",
        "上卦": upper, "下卦": lower, "卦名": name,
        "卦象六爻": b,
        "体卦": ti, "用卦": yong, "体五行": ti_wx, "用五行": yong_wx,
        "体用关系": scores["体用"],
        "互卦": hu[2], "互卦上下": (hu[0], hu[1]),
        "变卦": bian_name, "错卦": cuo[2], "综卦": zong[2],
        "动爻": moving,
        "旺衰": {w: wangshuai(w, month_wx) for w in "木火土金水"},
        "评分": scores, "体用净分": round(total, 3),
        "应期候选": _yingqi_candidates(inst, upper, lower, moving),
        "说明": "先天数取卦；余 0 取 8/6；体用按动爻上下判定",
    }


def _yingqi_candidates(inst: Instant, upper: str, lower: str, moving: int) -> list[dict]:
    """应期候选（只列候选与推算依据，不做预测）。docs/04 §6"""
    ti = upper if moving <= 3 else lower
    ti_wx = GUA_WX[ti]
    num = XIANTIAN[ti] + XIANTIAN[lower]
    return [
        {"法": "卦数", "值": num, "依据": "体卦数+用卦数"},
        {"法": "动爻数", "值": moving, "依据": "动爻位序"},
        {"法": "五行成数", "值": {"水": 1, "火": 2, "木": 3, "金": 4, "土": 5}[ti_wx],
         "依据": "体卦五行河图成数"},
        {"法": "旺衰月数", "值": {"旺": 1, "相": 2, "休": 3, "囚": 4, "死": 5}[
            wangshuai(ti_wx, WX_ZHI[inst.month_zhi])], "依据": "体卦旺衰取期"},
        {"法": "变卦数", "值": XIANTIAN[guan_of_bian(upper, lower, moving)[0]],
         "依据": "变卦上卦先天数"},
    ]


def guan_of_bian(upper: str, lower: str, moving: int) -> tuple[str, str, str]:
    return bian_gua(bits_of(upper, lower), [moving])


# =====================================================================
# 三、六爻纳甲
# =====================================================================

def liuyao(inst: Instant, moving: Sequence[int] | None = None,
           bit_source: str = "time",
           lines: Sequence[int] | None = None,
           gua: str | None = None) -> dict:
    """六爻装卦。

    ``moving`` 为动爻位（1–6），缺省时按时间法起卦取动爻。

    三种起卦来源（优先级从高到低）：

    * ``lines``：手动摇卦的六爻值，初爻在前，取值 6/7/8/9
      （6 老阴、7 少阳、8 少阴、9 老阳）。阴阳由奇偶定，动爻由 6/9 定；
      若显式给了 ``moving`` 则以 ``moving`` 为准。
    * ``gua``：直接报卦名（如 ``"山地剥"``），动爻只由 ``moving`` 给。
    * 都不给：时间法（与梅花同源，便于交叉核对）。

    无法识别的输入一律 ``ValueError``，不静默退回时间法。
    """
    basis = "时间法（与梅花同源，便于交叉核对）"
    yao_values: list[int] | None = None
    if lines is not None:
        vals = [int(v) for v in lines]
        if len(vals) != 6:
            raise ValueError(f"六爻必须给 6 个值（初爻在前），收到 {len(vals)} 个")
        bad = [v for v in vals if v not in (6, 7, 8, 9)]
        if bad:
            raise ValueError("六爻值只能是 6/7/8/9（老阴/少阳/少阴/老阳），收到："
                             + "、".join(map(str, bad)))
        b = [1 if v in (7, 9) else 0 for v in vals]
        upper, lower, _nm = gua_of(b)
        moving = list(moving) if moving else [i + 1 for i, v in enumerate(vals) if v in (6, 9)]
        yao_values = vals
        basis = "手动摇卦（六爻值 " + ",".join(map(str, vals)) + "）"
    elif gua is not None:
        upper, lower = name_to_tri(gua)
        moving = list(moving or [])
        basis = f"手动指定卦名（{gua}）"
    elif bit_source == "time":
        mh = meihua_time(inst)
        upper, lower = mh["上卦"], mh["下卦"]
        moving = list(moving) if moving else [mh["动爻"]]
    else:
        raise ValueError("仅支持时间法、手动六爻值（lines）或卦名（gua）三种起卦来源")
    if lines is None:
        b = bits_of(upper, lower)
    name = gua_name(upper, lower)
    gong, seq = gong_info(upper, lower)
    gong_wx = GUA_WX[gong]
    shi, ying = shi_ying(seq)
    najia = najia_lines(upper, lower)
    day_gan = gz_of(inst.day_gz)[0]
    day_zhi = ZHI[inst.day_gz % 12]
    kong = xun_kong(inst.day_gz)
    ls_start = LIUSHEN_START[day_gan]
    rows = []
    for i, (gan, zhi) in enumerate(najia, start=1):
        wx = WX_ZHI[zhi]
        rows.append({
            "位": i, "爻": "阳" if b[i - 1] else "阴", "干支": gan + zhi,
            "五行": wx, "六亲": liuqin(gong_wx, wx),
            "世应": "世" if i == shi else ("应" if i == ying else ""),
            "六神": LIUSHEN[(ls_start + i - 1) % 6],
            "动": i in moving,
            "旬空": zhi in kong,
            "旺衰": wangshuai(wx, WX_ZHI[inst.month_zhi]),
            "日辰生克": _relation(wx, WX_ZHI[day_zhi]),
        })
    bian = None
    if moving:
        bu, bl, bname = bian_gua(b, moving)
        bian = {"上卦": bu, "下卦": bl, "卦名": bname,
                "纳甲": ["".join(x) for x in najia_lines(bu, bl)]}
    # 伏神：本宫首卦（八纯）中、本卦所缺的六亲
    present = {ln["六亲"] for ln in rows}
    ben_gong = gua_name(gong, gong)
    fu = []
    for i, (gan, zhi) in enumerate(najia_lines(gong, gong), start=1):
        q = liuqin(gong_wx, WX_ZHI[zhi])
        if q not in present:
            fu.append({"位": i, "六亲": q, "干支": gan + zhi, "五行": WX_ZHI[zhi],
                       "飞神": rows[i - 1]["干支"], "飞神六亲": rows[i - 1]["六亲"]})
    hu = hu_gua(b)
    return {
        "术": "六爻纳甲",
        "起卦": basis,
        "起卦方式": ("手动" if (yao_values is not None or gua is not None) else "时间法"),
        "爻值": yao_values,
        "本卦": name, "宫": f"{gong}宫（{gong_wx}）", "宫内序": seq,
        "世爻": shi, "应爻": ying, "动爻": list(moving),
        "变卦": bian,
        "互卦": hu[2],
        "月建": inst.month_zhi, "日辰": gz_str(inst.day_gz), "旬空": list(kong),
        "六神起": f"{day_gan}日 → 初爻{LIUSHEN[ls_start]}",
        "六爻": rows,
        "伏神": fu,
        "说明": "月建用节气月；日柱 (JDN+49)%60；晚子时按 zi23 换日",
    }


# =====================================================================
# 四、紫微斗数
# =====================================================================

PALACE_NAMES = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄",
                "迁移", "交友", "官禄", "田宅", "福德", "父母"]
#: 紫微系偏移（自紫微宫逆行）
ZIWEI_OFF = {"紫微": 0, "天机": -1, "太阳": -3, "武曲": -4, "天同": -5, "廉贞": -8}
#: 天府系偏移（自天府宫顺行）
TIANFU_OFF = {"天府": 0, "太阴": 1, "贪狼": 2, "巨门": 3,
              "天相": 4, "天梁": 5, "七杀": 6, "破军": 10}
#: 十天干四化（禄 权 科 忌），docs/02 §10.1。三口径见 ``wushu.options.MUTAGEN_TABLES``；
#: 这里的 ``MUTAGEN`` 保留为默认《全书》系表，等价于 ``Options(mutagen_table="quanshu")``。
MUTAGEN = MUTAGEN_TABLES["quanshu"]
KUI_YUE = {"甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
           "乙": ("子", "申"), "己": ("子", "申"), "辛": ("午", "寅"),
           "丙": ("亥", "酉"), "丁": ("亥", "酉"), "壬": ("卯", "巳"), "癸": ("卯", "巳")}
LUCUN = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
         "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
SANHE = {"寅": 0, "午": 0, "戌": 0, "申": 1, "子": 1, "辰": 1,
         "巳": 2, "酉": 2, "丑": 2, "亥": 3, "卯": 3, "未": 3}
TIANMA = ["申", "寅", "亥", "巳"]
HUO_LING = [("丑", "卯"), ("寅", "戌"), ("卯", "戌"), ("酉", "戌")]
SOUL_MASTER = {"子": "贪狼", "丑": "巨门", "寅": "禄存", "卯": "文曲", "辰": "廉贞",
               "巳": "武曲", "午": "破军", "未": "武曲", "申": "廉贞", "酉": "文曲",
               "戌": "禄存", "亥": "巨门"}
BODY_MASTER = {"子": "火星", "丑": "天相", "寅": "天梁", "卯": "天同", "辰": "文昌",
               "巳": "天机", "午": "火星", "未": "天相", "申": "天梁", "酉": "天同",
               "戌": "文昌", "亥": "天机"}
SUIQIAN12 = ["岁建", "晦气", "丧门", "贯索", "官符", "小耗",
             "大耗", "龙德", "白虎", "天德", "吊客", "病符"]
BOSHI12 = ["博士", "力士", "青龙", "小耗", "将军", "奏书",
           "飞廉", "喜神", "病符", "大耗", "伏兵", "官府"]
CHANGSHENG12 = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰",
                "病", "死", "墓", "绝", "胎", "养"]

#: P 索引：0=寅 … 11=丑
def pb(p: int) -> str:
    return ZHI[(fix(p) + 2) % 12]


def pi(b: str) -> int:
    return (ZHI.index(b) - 2) % 12


def palace_stem(p: int, tiger: str) -> str:
    return GAN[(GAN.index(tiger) + fix(p)) % 10]


JU_MAP = {1: ("木", 3, "木三局"), 2: ("金", 4, "金四局"), 3: ("水", 2, "水二局"),
          4: ("火", 6, "火六局"), 5: ("土", 5, "土五局")}


def five_elements_class(gz: int) -> tuple[str, int, str]:
    """纳音定五行局（O(1) 快速算法，与 60 甲子定局表逐条一致）。"""
    s = (gz % 10) // 2 + 1 + ((gz % 12) % 6) // 2 + 1
    while s > 5:
        s -= 5
    return JU_MAP[s]


def ziwei_index(ju: int, day: int) -> int:
    """安紫微：补数商余算法。返回 P 索引。"""
    offset = 0
    while (day + offset) % ju != 0:
        offset += 1
    q = (day + offset) // ju
    step = offset if offset % 2 == 0 else -offset
    return fix((q % 12) - 1 + step)


def tianfu_index(z: int) -> int:
    return fix(-z)


def doujun_index(liunian_zhi: str, month_index: int, lunar_month: int,
                 hour_zhi: str, scheme: str = "B") -> int:
    """流年斗君落宫（P 索引）。

    * ``A`` = ``fix(pi(流年支) − month_index)``：只数到生月，**缺时项**
    * ``B`` = ``fix(pi(流年支) − 农历月 + bri(生时支) + 1)``：含时项，与口诀逐字重建 C 等价

    闭式：``B − A ≡ bri(生时支) (mod 12)``（docs/10 §3.4，2304 组穷举验证）。
    所以"两版差 1 宫"只在生时支=丑时成立，子时完全一致、亥时差 11 宫。
    """
    li = pi(liunian_zhi)
    if scheme == "A":
        return fix(li - month_index)
    if scheme == "B":
        return fix(li - lunar_month + ZHI.index(hour_zhi) + 1)
    raise ValueError(f"doujun scheme 只能是 'A' 或 'B'，收到：{scheme!r}")


def ziwei(inst: Instant, options: Options | None = None) -> dict:
    """紫微斗数排盘（本命盘 + 四化 + 斗君 + 大限小限）。

    ``options.mutagen_table`` 选四化表（庚干三口径），``options.doujun_scheme`` 选斗君方案。
    """
    opts = options or DEFAULT_OPTIONS
    lun = inst.lunar
    ygan, yzhi = gz_of(inst.year_gz)
    t = inst.time_index % 12
    leap_adj = 1 if (lun.is_leap and lun.day > 15 and inst.time_index != 12) else 0
    m_idx = fix(lun.month - 1 + leap_adj)
    soul = fix(m_idx - t)
    body = fix(m_idx + t)
    tiger = wuhu_dun(ygan)
    soul_gan = palace_stem(soul, tiger)
    soul_zhi = pb(soul)
    ju_wx, ju, ju_name = five_elements_class(gz_index(soul_gan, soul_zhi))
    z = ziwei_index(ju, lun.day)
    f = tianfu_index(z)
    major = {n: fix(z + o) for n, o in ZIWEI_OFF.items()}
    major.update({n: fix(f + o) for n, o in TIANFU_OFF.items()})
    lc = pi(LUCUN[ygan])
    kui, yue = KUI_YUE[ygan]
    ma = TIANMA[SANHE[yzhi]]
    huo_start, ling_start = HUO_LING[SANHE[yzhi]]
    minor = {
        "左辅": fix(2 + m_idx), "右弼": fix(8 - m_idx),
        "文昌": fix(8 - t), "文曲": fix(2 + t),
        "地空": fix(9 - t), "地劫": fix(9 + t),
        "天魁": pi(kui), "天钺": pi(yue),
        "禄存": lc, "擎羊": fix(lc + 1), "陀罗": fix(lc - 1),
        "火星": fix(pi(huo_start) + t), "铃星": fix(pi(ling_start) + t),
        "天马": pi(ma),
    }
    # 杂曜（示例用的固定子集）
    left, right = minor["左辅"], minor["右弼"]
    wc, wq = minor["文昌"], minor["文曲"]
    byi = ZHI.index(yzhi)
    misc = {
        "三台": fix(left + lun.day - 1), "八座": fix(right - lun.day + 1),
        "恩光": fix(wc + lun.day - 2), "天贵": fix(wq + lun.day - 2),
        "红鸾": fix(1 - byi), "天喜": fix(1 - byi + 6),
        "天哭": fix(4 - byi), "天虚": fix(4 + byi),
        "龙池": fix(2 + byi), "凤阁": fix(8 - byi),
        "天德": fix(7 + byi), "月德": fix(3 + byi),
        "天伤": fix(soul - PALACE_NAMES.index("交友")),
        "天使": fix(soul - PALACE_NAMES.index("疾厄")),
    }
    mut = opts.mutagen(ygan)
    mutagen = {"化禄": mut[0], "化权": mut[1], "化科": mut[2], "化忌": mut[3]}
    # 流年斗君（两版并列 + 闭式自检，docs/10 §3）
    liunian_zhi = ZHI[inst.year_gz % 12]
    dj_a = doujun_index(liunian_zhi, m_idx, lun.month, inst.hour_zhi, "A")
    dj_b = doujun_index(liunian_zhi, m_idx, lun.month, inst.hour_zhi, "B")
    dj_sel = dj_a if opts.doujun_scheme == "A" else dj_b
    dj_diff = fix(dj_b - dj_a)
    dj_expect = fix(ZHI.index(inst.hour_zhi) + leap_adj)
    # 星曜 → 宫
    star_pos: dict[str, list[int]] = {}
    for nm, p in list(major.items()) + list(minor.items()) + list(misc.items()):
        star_pos.setdefault(p, []).append(nm)
    forward = (getattr(inst, "gender", "male") == "male") == (ZHI.index(yzhi) % 2 == 0)
    d = 1 if forward else -1
    xiao_start = pi(["辰", "戌", "未", "丑"][SANHE[yzhi]])
    palaces = []
    for p in range(12):
        ku, kp = palace_stem(p, tiger), pb(p)
        # 宫名自命宫起按地支**逆行**排列（docs/02 §4.3：父母 = s+1、兄弟 = s−1）。
        # 注意与"大限顺逆"是两条独立的轴：宫名恒逆行，大限才分阳男阴女的顺逆。
        idx = (soul - p) % 12
        palaces.append({
            "P": p, "宫支": kp, "宫干": ku,
            "宫名": PALACE_NAMES[idx],
            "身宫": p == body,
            "主星": [n for n, q in major.items() if q == p],
            "辅星": [n for n, q in minor.items() if q == p],
            "杂曜": [n for n, q in misc.items() if q == p],
            "四化": [f"{k}{v}" for k, v in mutagen.items()
                     if major.get(v) == p or minor.get(v) == p],
            "大限": (ju + 10 * ((p - soul) * d % 12), ju + 10 * ((p - soul) * d % 12) + 9),
            "小限岁": [a for a in range(1, 121)
                       if fix(xiao_start + (1 if getattr(inst, "gender", "male") == "male" else -1)
                              * (a - 1)) == p],
        })
    return {
        "术": "紫微斗数",
        "年干支": gz_str(inst.year_gz),
        "农历": lun.text, "时辰": HOUR_ZHI_NAMES[inst.time_index % 12] + "时",
        "月建序": m_idx, "命宫": pb(soul), "身宫": pb(body),
        "命宫干支": soul_gan + soul_zhi, "五行局": ju_name, "局数": ju,
        "紫微": pb(z), "天府": pb(f),
        "命主": SOUL_MASTER[soul_zhi], "身主": BODY_MASTER[yzhi],
        "四化": mutagen, "十二宫": palaces,
        "斗君": {
            "流年支": liunian_zhi,
            "A": pb(dj_a), "B": pb(dj_b),
            "采取": pb(dj_sel), "方案": opts.doujun_scheme,
            "B−A": dj_diff, "期望差": dj_expect,
            "自检": dj_diff == dj_expect,
            "说明": "B−A ≡ bri(生时支) (mod 12)；自检=False 即为实现 bug",
        },
        "口径": {"四化表": opts.mutagen_table, "斗君方案": opts.doujun_scheme},
        "说明": "月建用农历朔望月；命宫=寅起正月顺数至生月再逆数生时；商余法安紫微",
    }


# =====================================================================
# 五、奇门遁甲（时家转盘）
# =====================================================================

QIMEN_TERMS = ["春分", "清明", "谷雨", "立夏", "小满", "芒种",
               "夏至", "小暑", "大暑", "立秋", "处暑", "白露",
               "秋分", "寒露", "霜降", "立冬", "小雪", "大雪",
               "冬至", "小寒", "大寒", "立春", "雨水", "惊蛰"]
YUAN_JU = [[3, 9, 6], [4, 1, 7], [5, 2, 8], [4, 1, 7], [5, 2, 8], [6, 3, 9],
           [9, 3, 6], [8, 2, 5], [7, 1, 4], [2, 5, 8], [1, 4, 7], [9, 3, 6],
           [7, 1, 4], [6, 9, 3], [5, 8, 2], [6, 9, 3], [5, 8, 2], [4, 7, 1],
           [1, 7, 4], [2, 8, 5], [3, 9, 6], [8, 5, 2], [9, 6, 3], [1, 7, 4]]
ORBIT = [1, 8, 3, 4, 9, 2, 7, 6]
STAR_BY_PALACE = {1: "天蓬", 2: "天芮", 3: "天冲", 4: "天辅", 5: "天禽",
                  6: "天心", 7: "天柱", 8: "天任", 9: "天英"}
GATE_ORBIT = ["休门", "生门", "伤门", "杜门", "景门", "死门", "惊门", "开门"]
GOD_ORBIT = ["值符", "螣蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]
STEM_SEQ = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]
XUN_YI = {"甲子": "戊", "甲戌": "己", "甲申": "庚", "甲午": "辛",
          "甲辰": "壬", "甲寅": "癸"}
MA_BRANCH = {2: 8, 6: 8, 10: 8, 8: 2, 0: 2, 4: 2, 11: 5, 3: 5, 7: 5, 5: 11, 9: 11, 1: 11}


def is_yang_dun(i: int) -> bool:
    return i >= 18 or i <= 5


def lodged(p: int) -> int:
    """中宫寄宫：5 → 2（天禽寄天芮）。"""
    return 2 if p == 5 else p


def oi(p: int) -> int:
    return ORBIT.index(lodged(p))


def qimen_yuan(day_gz: int) -> int:
    """三元：符头地支 % 3 → 0 上元 / 2 中元 / 1 下元。"""
    back = (day_gz % 10) % 5
    futou = (day_gz - back) % 60
    return {0: 0, 2: 1, 1: 2}[futou % 12 % 3]


def qimen_jieqi_index(lam: float) -> int:
    return int(lam // 15) % 24


#: 阳遁末（芒种）/ 阴遁末（大雪）—— 置闰的插入点
_ZHIRUN_YANG_LAST = QIMEN_TERMS.index("芒种")   # 5
_ZHIRUN_YIN_LAST = QIMEN_TERMS.index("大雪")    # 17
_ZHIRUN_TERM_DONGZHI = QIMEN_TERMS.index("冬至")  # 18


def _qimen_term_day(term_idx: int, near_jdn: int) -> int:
    """视黄经 = term_idx*15° 的那一天（东八区日期 JDN），取离 near_jdn 最近者。"""
    y0 = ymd_from_jdn(near_jdn)[0]
    best: int | None = None
    for y in (y0 - 1, y0, y0 + 1):
        d = int(solar_term_jd(y, term_idx * 15.0) + 8.0 / 24.0 + 0.5)
        if best is None or abs(d - near_jdn) < abs(best - near_jdn):
            best = d
    return int(best)  # type: ignore[arg-type]


@lru_cache(maxsize=8192)
def zhirun_label(jdn_target: int, epoch: int, threshold: int) -> tuple[int, bool, int]:
    """置闰法：返回 (节气索引, 是否落在闰元, 三元首日漂移天数)。

    漂移 = 三元首日 − 实际交节日：**>0 接气**（标签偏晚）、**<0 超神**（标签偏早）。
    在芒种/大雪处若 `漂移 < −threshold`，则重复当前节气三元（置闰），再继续。

    唯一需要跨年状态的流派：从 ``epoch``（默认 1984-12-11，冬至前最近上元符头）逐三元推进。
    早于 ``epoch`` 的日期返回 ``(−1, False, 0)``，由调用方回退到拆补法。
    """
    if jdn_target < epoch:
        return -1, False, 0
    cur = _ZHIRUN_TERM_DONGZHI
    day = epoch
    guard = 0
    while guard < 200000:                     # 防死循环：约 8000 年
        guard += 1
        drift = day - _qimen_term_day(cur, day)
        # 先定"这一段是 15 日还是 30 日（含闰元）"，再看 target 是否落在其中——
        # 顺序不能反：否则不置闰时也会把"下一节气的三元"错判成闰元。
        is_leap = cur in (_ZHIRUN_YANG_LAST, _ZHIRUN_YIN_LAST) and drift < -threshold
        span = 30 if is_leap else 15
        if day <= jdn_target < day + span:
            return cur, is_leap and jdn_target >= day + 15, drift
        day += span
        cur = (cur + 1) % 24
    raise RuntimeError("zhirun_label 未能收敛，请检查 epoch/threshold")


def zhirun_segments(epoch: int, end_jdn: int, threshold: int = 9) -> list[tuple[int, int, int, bool, int]]:
    """一次遍历产出全部三元段：``[(起JDN, 止JDN(含), 节气索引, 是否闰元, 漂移)]``。

    逐日查 ``zhirun_label`` 是 O(n²)（每天都要从原点重走），批量对照必须用这个。
    """
    segs: list[tuple[int, int, int, bool, int]] = []
    cur = _ZHIRUN_TERM_DONGZHI
    day = epoch
    while day <= end_jdn:
        drift = day - _qimen_term_day(cur, day)
        is_leap = cur in (_ZHIRUN_YANG_LAST, _ZHIRUN_YIN_LAST) and drift < -threshold
        span = 30 if is_leap else 15
        if is_leap:
            segs.append((day, day + 14, cur, False, drift))
            segs.append((day + 15, day + 29, cur, True, drift))
        else:
            segs.append((day, day + 14, cur, False, drift))
        day += span
        cur = (cur + 1) % 24
    return segs


def qimen(inst: Instant, force_ju: int | None = None,
          options: Options | None = None) -> dict:
    """时家奇门转盘排局。

    ``options.qimen_method``：``chaibu``（默认，节气看实际交节）/ ``zhirun``（符头连续排三元，
    超神过阈值在芒种/大雪后置闰）。
    """
    opts = options or DEFAULT_OPTIONS
    lam = inst.solar_longitude
    ti_actual = qimen_jieqi_index(lam)
    zhirun_note: dict = {"定局法": opts.qimen_method}
    if opts.qimen_method == "zhirun":
        ti_label, is_leap, drift = zhirun_label(
            int(inst.day_jdn), opts.zhirun_epoch, opts.zhirun_threshold)
        if ti_label < 0:                      # 早于原点：显式回退，不静默
            ti = ti_actual
            zhirun_note.update({"回退": "日期早于置闰原点，已回退拆补法"})
        else:
            ti = ti_label
            zhirun_note.update({
                "置闰": is_leap,
                "漂移日": drift,
                "漂移方向": "接气（标签偏晚）" if drift > 0 else
                            ("超神（标签偏早）" if drift < 0 else "同步"),
                "实际节气": QIMEN_TERMS[ti_actual],
            })
    else:
        ti = ti_actual
    yuan = qimen_yuan(inst.day_gz)
    yang = is_yang_dun(ti)
    ju = YUAN_JU[ti][yuan] if force_ju is None else force_ju
    # 地盘三奇六仪
    earth = {}
    start = ju
    for k, st in enumerate(STEM_SEQ):
        p = wrap9(start + (k if yang else -k))
        earth[p] = st
    inv_earth = {v: k for k, v in earth.items()}
    # 旬首 → 值符 / 值使
    hb = ZHI.index(inst.hour_zhi)
    hg = inst.hour_gz % 10
    xb = (hb - hg) % 12
    xun = "甲" + ZHI[xb]
    xun_yi = XUN_YI[xun]
    xun_palace = inv_earth[xun_yi]
    zhi_fu_star = STAR_BY_PALACE[xun_palace]
    zhi_fu_stem = xun_yi if hg == 0 else GAN[hg]
    zhi_fu_palace = inv_earth[zhi_fu_stem]
    zhi_shi_gate = GATE_ORBIT[oi(xun_palace)]
    # 天盘九星 + 天盘干（随星走，刚体旋转）
    frm, to = oi(xun_palace), oi(zhi_fu_palace)
    shift = (to - frm) % 8
    star, sky = {}, {}
    for i, tgt in enumerate(ORBIT):
        src = ORBIT[(i - shift) % 8]
        star[tgt] = STAR_BY_PALACE[src]
        sky[tgt] = earth[src]
    center_palace = ORBIT[(oi(2) + shift) % 8]
    sky[center_palace] = (sky[center_palace], earth[5])
    # 八门
    steps = (hb - xb) % 12
    from_p = lodged(xun_palace)
    landed = (from_p - 1 + (steps if yang else -steps)) % 9 + 1
    zhi_shi_palace = lodged(landed)
    gshift = (oi(zhi_shi_palace) - oi(from_p)) % 8
    gate = {ORBIT[i]: GATE_ORBIT[(i - gshift) % 8] for i in range(8)}
    # 八神（值符宫起，阳顺阴逆）
    st = oi(zhi_fu_palace)
    god = {}
    for k in range(8):
        idx = (st + k) % 8 if yang else (st - k) % 8
        god[ORBIT[idx]] = GOD_ORBIT[k]
    kong = [ZHI[(xb + 10) % 12], ZHI[(xb + 11) % 12]]
    kong_palaces = {ZHI2PAL[ZHI.index(k)] for k in kong}
    ma_branch_idx = MA_BRANCH[hb]        # 值是「马」的支索引：申子辰→寅、寅午戌→申…
    ma_palace = ZHI2PAL[ma_branch_idx]   # 再落宫
    ma = ma_palace
    cells = []
    for p in range(1, 10):
        if p == 5:                     # 中宫：只留地盘干，天禽寄坤2
            cells.append({"宫": 5, "卦": "中", "方位": "中", "地盘干": earth[5],
                          "天盘干": "—", "九星": "天禽(寄坤2)", "八门": "—",
                          "八神": "—", "空": False, "马": False})
            continue
        cells.append({
            "宫": p, "卦": PALACE_GUA[p], "方位": PALACE_DIR[p],
            "地盘干": earth[p],
            "天盘干": sky.get(p),
            "九星": star.get(p),
            "八门": gate.get(p),
            "八神": god.get(p),
            "空": p in kong_palaces,
            "马": p == ma,
        })
    return {
        "术": "奇门遁甲",
        "局": f"{'阳' if yang else '阴'}遁{ju}局",
        "节气": QIMEN_TERMS[ti], "三元": ["上元", "中元", "下元"][yuan],
        "时干支": gz_str(inst.hour_gz), "旬首": xun, "遁仪": xun_yi,
        "值符星": zhi_fu_star, "值符宫": zhi_fu_palace,
        "值符天盘干": zhi_fu_stem, "值使门": zhi_shi_gate,
        "值使落宫": zhi_shi_palace,
        "旬空": kong, "驿马支": ZHI[ma_branch_idx], "驿马宫": ma,
        "驿马方位": PALACE_DIR[ma],
        "九宫": cells,
        "中宫": {"地盘干": earth[5], "寄宫": center_palace,
                 "天盘干": sky[center_palace]},
        "口径": zhirun_note,
        "说明": "时家转盘；定局用气（节气+三元）；值使走宫用 mod 9、星门布宫用 mod 8",
    }
