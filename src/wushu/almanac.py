#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""黄历（日家）引擎 —— 把「某一天」排成一张可逐条复算的日家盘。

承 L0 内核（:mod:`wushu.core`）的干支、农历、节气与视黄经，只输出
「结构化的宜忌条目」，不作吉凶预测，不含健康、寿命、法律、投资类断语。

对外入口::

    from wushu.core import Instant
    from wushu.almanac import almanac
    d = almanac(Instant(2024, 1, 1))

数据表与起法逐条写在 ``docs/12-黄历与日家吉凶.md``；本模块里每个表后面紧跟
一段 docstring 说明口诀、锚点与被实测核对过的日期。凡是尚未取得原书逐字核对
的条目，一律带 ``待核实`` 标记，并会出现在输出 ``口径["待核实"]`` 里。

口径（options）::

    {"建除流派": "节气月" | "农历月",          # 默认 节气月
     "宿锚点":   "2024-02-01房" | "1900-01-01角",  # 默认 2024-02-01房
     "宜忌严格度": "宽" | "严"}                  # 默认 宽

非法键或非法值一律抛 ``ValueError``（不静默降级）。
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from .core import GAN, ZHI, WX, fix, gz_of, gz_str, jdn, solar_term_jd, ymd_from_jdn

__all__ = ["almanac", "format_text", "DISCLAIMER"]

#: 统一免责声明，任何对外呈现（文档、界面、导出）都必须原样带上这一句。
DISCLAIMER = "传统断语，非预测；黄历宜忌属民俗算法，不构成任何专业建议。"

# ---------------------------------------------------------------------------
# 0. 基础常量
# ---------------------------------------------------------------------------

SHENGXIAO = "鼠牛虎兔龙蛇马羊猴鸡狗猪"          # 与地支同序：子鼠 … 亥猪
XIU28_NAMES = (
    "角", "亢", "氐", "房", "心", "尾", "箕",
    "斗", "牛", "女", "虚", "危", "室", "壁",
    "奎", "娄", "胃", "昴", "毕", "觜", "参",
    "井", "鬼", "柳", "星", "张", "翼", "轸",
)
JIANCHU_NAMES = "建除满平定执破危成收开闭"
JIANCHU_HUANG = {1, 7, 4, 5, 8, 10}             # 除危定执成开 为黄道（建除版）
HUANGDAO_NAMES = ("青龙", "明堂", "天刑", "朱雀", "金匮", "天德",
                  "白虎", "玉堂", "天牢", "玄武", "司命", "勾陈")
HUANGDAO_SET = {0, 1, 4, 5, 7, 10}              # 六黄道：青龙明堂金匮天德玉堂司命
SHI_GOD_NAMES = ("青龙", "明堂", "天刑", "朱雀", "金匮", "宝光",
                 "白虎", "玉堂", "天牢", "玄武", "司命", "勾陈")

#: 六冲：日支 + 6 即冲支（子午、丑未、寅申、卯酉、辰戌、巳亥）。
CHONG_OFFSET = 6

#: 六害表：子未、丑午、寅巳、卯辰、申亥、酉戌（每一支唯一的害支）。
HAI_MAP = {0: 7, 1: 6, 2: 5, 3: 4, 4: 3, 5: 2, 6: 1, 7: 0,
           8: 11, 9: 10, 10: 9, 11: 8}

#: 三刑表（月建所刑）：寅刑巳、巳刑申、申刑寅；丑刑戌、戌刑未、未刑丑；
#: 子刑卯、卯刑子；辰午酉亥自刑。
XING_MAP = {2: 5, 5: 8, 8: 2, 1: 10, 10: 7, 7: 1, 0: 3, 3: 0,
            4: 4, 6: 6, 9: 9, 11: 11}

#: 六合表（子丑、寅亥、卯戌、辰酉、巳申、午未）。
LIUHE_MAP = {0: 1, 1: 0, 2: 11, 11: 2, 3: 10, 10: 3,
             4: 9, 9: 4, 5: 8, 8: 5, 6: 7, 7: 6}

#: 三合局长生支：按「支序 % 4」分组（申子辰→申、巳酉丑→巳、寅午戌→寅、亥卯未→亥）。
JU_LONG = {0: 8, 1: 5, 2: 2, 3: 11}

#: 干支五合（天干相合）。
GAN_HE = {0: 5, 5: 0, 1: 6, 6: 1, 2: 7, 7: 2, 3: 8, 8: 3, 4: 9, 9: 4}

#: 十二时辰名（子 … 亥）。
SHICHEN = tuple(ZHI)


# ---------------------------------------------------------------------------
# 1. 二十八宿全表
# ---------------------------------------------------------------------------
# 值日循环：见 xiu_of()。宿序 角0 … 轸27。
# 四象：东方青龙(角亢氐房心尾箕)、北方玄武(斗牛女虚危室壁)、
#       西方白虎(奎娄胃昴毕觜参)、南方朱雀(井鬼柳星张翼轸)。
# 五行取宿名中的字（日/月按「日火月水」的传统折算），与「角木蛟」这类
# 全名一一对应，可直接核对。
# 吉凶：14 吉宿 = 角房尾箕斗室壁娄胃毕参井张轸；14 凶宿 = 亢氐心牛女虚危奎昴觜鬼柳星翼。
# 宜忌为「宿级粗粒度」词条（每宿 2–4 条），供宜忌合成时投票，非逐事断语。
# 备注：宿级宜忌的细目各家通书出入较大，本文只取能相互印证的共同项，标 待核实。

XIUXIU_TABLE: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("角", "东方青龙", "角木蛟", "木", "吉"),
    ("亢", "东方青龙", "亢金龙", "金", "凶"),
    ("氐", "东方青龙", "氐土貉", "土", "凶"),
    ("房", "东方青龙", "房日兔", "火", "吉"),
    ("心", "东方青龙", "心月狐", "水", "凶"),
    ("尾", "东方青龙", "尾火虎", "火", "吉"),
    ("箕", "东方青龙", "箕水豹", "水", "吉"),
    ("斗", "北方玄武", "斗木獬", "木", "吉"),
    ("牛", "北方玄武", "牛金牛", "金", "凶"),
    ("女", "北方玄武", "女土蝠", "土", "凶"),
    ("虚", "北方玄武", "虚日鼠", "火", "凶"),
    ("危", "北方玄武", "危月燕", "水", "凶"),
    ("室", "北方玄武", "室火猪", "火", "吉"),
    ("壁", "北方玄武", "壁水貐", "水", "吉"),
    ("奎", "西方白虎", "奎木狼", "木", "凶"),
    ("娄", "西方白虎", "娄金狗", "金", "吉"),
    ("胃", "西方白虎", "胃土雉", "土", "吉"),
    ("昴", "西方白虎", "昴日鸡", "火", "凶"),
    ("毕", "西方白虎", "毕月乌", "水", "吉"),
    ("觜", "西方白虎", "觜火猴", "火", "凶"),
    ("参", "西方白虎", "参水猿", "水", "吉"),
    ("井", "南方朱雀", "井木犴", "木", "吉"),
    ("鬼", "南方朱雀", "鬼金羊", "金", "凶"),
    ("柳", "南方朱雀", "柳土獐", "土", "凶"),
    ("星", "南方朱雀", "星日马", "火", "凶"),
    ("张", "南方朱雀", "张月鹿", "水", "吉"),
    ("翼", "南方朱雀", "翼火蛇", "火", "凶"),
    ("轸", "南方朱雀", "轸水蚓", "水", "吉"),
)

XIU_YIJI: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "角": (("嫁娶", "开市", "出行", "安葬"), ("修造", "动土")),
    "亢": (("祭祀", "求医"), ("嫁娶", "开市", "动土")),
    "氐": (("祭祀", "解除"), ("嫁娶", "安葬", "造屋")),
    "房": (("祭祀", "嫁娶", "修造", "入宅"), ("安葬",)),
    "心": (("祭祀", "解除"), ("嫁娶", "修造", "安葬")),
    "尾": (("嫁娶", "开市", "安葬", "修造"), ("出行",)),
    "箕": (("开市", "出行", "嫁娶"), ("安葬",)),
    "斗": (("祭祀", "修造", "开市", "安葬"), ("出行",)),
    "牛": (("祭祀",), ("嫁娶", "开市", "安葬")),
    "女": (("祭祀", "栽种"), ("嫁娶", "开市", "安葬")),
    "虚": (("祭祀", "解除"), ("嫁娶", "开市", "出行", "安葬")),
    "危": (("祭祀", "安床"), ("登高", "出行", "嫁娶")),
    "室": (("祭祀", "嫁娶", "修造", "入宅"), ("出行",)),
    "壁": (("修造", "嫁娶", "开市", "安葬"), ("出行",)),
    "奎": (("祭祀", "修造"), ("嫁娶", "开市", "出行")),
    "娄": (("嫁娶", "修造", "安葬", "祭祀"), ("开市",)),
    "胃": (("嫁娶", "开市", "修造", "安葬"), ("动土",)),
    "昴": (("祭祀", "解除"), ("嫁娶", "开市", "安葬", "出行")),
    "毕": (("嫁娶", "修造", "安葬", "开市"), ("出行",)),
    "觜": (("祭祀", "安葬"), ("嫁娶", "开市", "出行")),
    "参": (("嫁娶", "修造", "开市", "安葬"), ("动土",)),
    "井": (("祭祀", "嫁娶", "修造", "安葬"), ("开市",)),
    "鬼": (("祭祀", "解除"), ("嫁娶", "开市", "安葬")),
    "柳": (("祭祀", "栽种"), ("嫁娶", "开市", "安葬")),
    "星": (("祭祀", "修造"), ("嫁娶", "开市", "出行")),
    "张": (("嫁娶", "开市", "修造", "安葬"), ("动土",)),
    "翼": (("祭祀", "修造"), ("嫁娶", "开市", "安葬")),
    "轸": (("嫁娶", "修造", "安葬", "出行"), ("动土",)),
}


# ---------------------------------------------------------------------------
# 2. 建除十二神
# ---------------------------------------------------------------------------
# 起法：index = (日支序 - 月支序) % 12，日支与月建同支者为「建」。
# 月建取「节气月」（= Instant.month_zhi）为主口径，农历月为可切口径。
# 实测核对（便民查询 2024 年 1–2 月逐日）：
#   01-01 甲子日·子月 → 建；01-03 丙寅 → 满；01-08 辛未·丑月 → 破；
#   01-17 庚辰·丑月 → 平；01-20 癸未 → 破；01-30 癸巳 → 定；
#   02-01 乙未·丑月 → 破；02-02 丙申 → 危；02-03 丁酉 → 成；
#   02-04 戊戌·立春后寅月 → 成（若误用丑月则得「收」，此点可判别月份口径）；
#   02-05 己亥 → 收；02-10 甲辰·寅月 → 满。
# 黄道/黑道（建除版）：除危定执成开 黄道；建满平收闭破 黑道。

JIANCHU_YIJI: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("出行", "上任", "见贵", "祈福"), ("动土", "掘井", "开仓")),
    (("解除", "沐浴", "疗病", "扫舍", "除服"), ("嫁娶", "开市", "求财")),
    (("祭祀", "祈福", "安床", "造仓", "纳财"), ("安葬", "服药", "赴任")),
    (("平治道涂", "修饰垣墙", "修造"), ("祈福", "求嗣", "开渠")),
    (("嫁娶", "订盟", "修造", "入宅", "安床"), ("词讼", "出行", "移徙")),
    (("祭祀", "祈福", "捕捉", "修造", "造屋"), ("移徙", "入宅", "开市")),
    (("破屋", "坏垣", "求医", "治病"), ("嫁娶", "开市", "安葬", "动土")),
    (("安床", "祭祀", "祈福"), ("登高", "乘船", "出行")),
    (("嫁娶", "开市", "修造", "入宅", "安葬"), ("词讼", "诉讼")),
    (("纳财", "收账", "入宅", "纳畜"), ("安葬", "开市", "出行")),
    (("开市", "出行", "入学", "嫁娶", "修造"), ("安葬", "动土")),
    (("筑堤", "塞穴", "安葬", "修坟"), ("开市", "出行", "针灸")),
)


# ---------------------------------------------------------------------------
# 3. 日家 / 时家 黄黑道十二神
# ---------------------------------------------------------------------------
# 日家（值神）：god = (日支序 - 2 * 月支序 + 4) % 12
#   推导：青龙起日逐月顺行二支，即 青龙起支 = (2*月支 - 4) % 12。
#   实测核对：子月甲子日（2024-01-01）= 金匮（两站均标「值神 金匮／黄道日」）；
#             寅月甲辰日（2024-02-10）= 金匮（d5168 明标「值日 金匮(黄道日)」）；
#             逐月还原出的黄道日与《星历考原》黄道日歌吻合：
#             正月子丑辰巳未戌、二月寅卯午未酉子、三月辰巳申酉亥寅、四月午未戌亥丑辰。
# 时家（吉时）：god = (时支序 - 日支序 + 4) % 12
#   实测核对（甲子日 12 时辰，两站交叉）：子金匮、丑宝光、卯玉堂、巳玄武、
#   未勾陈、申青龙、酉明堂、戌天刑、亥朱雀；甲辰日（02-10）12 时辰全部吻合。
#   注：时家第五位名「宝光」，日家同名位称「天德」，二者同神异名。

HUANGDAO_YIJI: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...]], ...] = (
    (("祭祀", "祈福", "出行", "开市"), ()),
    (("祭祀", "上梁", "嫁娶", "入宅"), ()),
    ((), ("修造", "词讼", "出行")),
    ((), ("出行", "词讼", "嫁娶")),
    (("嫁娶", "开市", "纳财", "安葬"), ()),
    (("祭祀", "祈福", "嫁娶", "修造"), ()),
    ((), ("安葬", "出行", "动土")),
    (("修造", "嫁娶", "入宅", "安床"), ()),
    ((), ("入宅", "移徙", "出行")),
    ((), ("出行", "开市", "安葬")),
    (("祭祀", "祈福", "嫁娶", "修造"), ()),
    ((), ("修造", "动土", "词讼")),
)


# ---------------------------------------------------------------------------
# 4. 彭祖百忌（22 条）
# ---------------------------------------------------------------------------
# 天干条 10 + 地支条 12，当日干支各取一条。原文按通行本录入，逐字核对过
# 甲、乙、丙、丁、戊、己、庚、子、丑、寅、辰、未、申、酉、戌、亥 16 条
# （2024-01-01 ~ 02-10 逐日万年历页），余 6 条按通行本。

PENGZU_GAN: Tuple[str, ...] = (
    "甲不开仓财物耗散",
    "乙不栽植千株不长",
    "丙不修灶必见灾殃",
    "丁不剃头头必生疮",
    "戊不受田田主不祥",
    "己不破券二比并亡",
    "庚不经络织机虚张",
    "辛不合酱主人不尝",
    "壬不汲水更难提防",
    "癸不词讼理弱敌强",
)

PENGZU_ZHI: Tuple[str, ...] = (
    "子不问卜自惹祸殃",
    "丑不冠带主不还乡",
    "寅不祭祀神鬼不尝",
    "卯不穿井水泉不香",
    "辰不哭泣必主重丧",
    "巳不远行财物伏藏",
    "午不苫盖屋主更张",
    "未不服药毒气入肠",
    "申不安床鬼祟入房",
    "酉不宴客醉坐颠狂",
    "戌不吃犬作怪上床",
    "亥不嫁娶不利新郎",
)


# ---------------------------------------------------------------------------
# 5. 神煞表（吉神 / 凶煞）
# ---------------------------------------------------------------------------
# 每条 = (名称, 类, 起法, 宜tuple, 忌tuple, 待核实bool)
# 起法字段只作说明；实际判定在 _jishen_hits() / _xiongsha_hits() 里逐条实现。

TIANDE: Dict[int, Tuple[str, int]] = {
    # 月支 → (类别, 序号)。类别 "干" 比对日干，"支" 比对日支。
    2: ("干", 3), 3: ("支", 8), 4: ("干", 8), 5: ("干", 7),
    6: ("支", 11), 7: ("干", 0), 8: ("干", 9), 9: ("支", 2),
    10: ("干", 2), 11: ("干", 1), 0: ("支", 5), 1: ("干", 6),
}

YUEDE: Dict[int, int] = {2: 2, 6: 2, 10: 2, 8: 8, 0: 8, 4: 8,
                         11: 0, 3: 0, 7: 0, 5: 6, 9: 6, 1: 6}
# 寅午戌月（火局）月德丙；申子辰月（水局）月德壬；
# 亥卯未月（木局）月德甲；巳酉丑月（金局）月德庚。

TIANSHE: Tuple[Tuple[int, int], ...] = (
    (4, 2),      # 春（寅卯辰月）：戊寅日
    (0, 6),      # 夏（巳午未月）：甲午日
    (4, 8),      # 秋（申酉戌月）：戊申日
    (0, 0),      # 冬（亥子丑月）：甲子日
)

MUCAANG: Tuple[Tuple[int, ...], ...] = (
    (11, 0),             # 春 → 亥子
    (2, 3),              # 夏 → 寅卯
    (4, 10, 1, 7),       # 秋 → 辰戌丑未
    (8, 9),              # 冬 → 申酉
)

TIANEN_GZ: frozenset = frozenset(
    list(range(0, 5)) + list(range(15, 20)) + list(range(45, 50))
)
# 天恩十五日：甲子…戊辰、己卯…癸未、己酉…癸丑。

YANGGONG: frozenset = frozenset({
    (1, 13), (2, 11), (3, 9), (4, 7), (5, 5), (6, 3), (7, 1), (7, 29),
    (8, 27), (9, 25), (10, 23), (11, 21), (12, 19),
})
# 杨公忌十三日（农历月日）：正月十三、二月十一、三月初九、四月初七、五月初五、
# 六月初三、七月初一、七月廿九、八月廿七、九月廿五、十月廿三、十一月廿一、十二月十九。

SHIE_DABAI: frozenset = frozenset({40, 41, 32, 23, 34, 25, 16, 17, 8, 59})
# 十恶大败日：甲辰 乙巳 丙申 丁亥 戊戌 己丑 庚辰 辛巳 壬申 癸亥。

SHOUSI: Dict[int, int] = {2: 10, 3: 4, 4: 11, 5: 5, 6: 0, 7: 6,
                          8: 1, 9: 7, 10: 2, 11: 8, 0: 3, 1: 9}
# 受死日支（月支 → 日支）：正月戌、二月辰、三月亥、四月巳、五月子、六月午、
# 七月丑、八月未、九月寅、十月申、十一月卯、十二月酉。待核实。

WANGWANG: Dict[int, int] = {2: 2, 3: 5, 4: 8, 5: 11, 6: 3, 7: 6,
                            8: 9, 9: 0, 10: 4, 11: 7, 0: 10, 1: 1}
# 往亡日支：正月寅、二月巳、三月申、四月亥、五月卯、六月午、七月酉、八月子、
# 九月辰、十月未、十一月戌、十二月丑。待核实。

GUIJI: Dict[int, int] = {}
# 归忌：孟月（寅巳申亥）丑、仲月（卯午酉子）寅、季月（辰未戌丑）子。待核实。
for _m in (2, 5, 8, 11):
    GUIJI[_m] = 1
for _m in (3, 6, 9, 0):
    GUIJI[_m] = 2
for _m in (4, 7, 10, 1):
    GUIJI[_m] = 0

JISHEN_YIJI: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "天德": (("祭祀", "祈福", "嫁娶", "修造"), ()),
    "天德合": (("祭祀", "祈福", "嫁娶"), ()),
    "月德": (("祭祀", "祈福", "嫁娶", "修造"), ()),
    "月德合": (("祭祀", "祈福", "嫁娶"), ()),
    "天赦": (("祭祀", "祈福", "解除", "嫁娶"), ("诉讼",)),
    "月恩": (("祭祀", "祈福", "安床"), ()),
    "母仓": (("栽种", "牧养", "纳财"), ()),
    "三合": (("嫁娶", "开市", "修造", "入宅"), ()),
    "六合": (("嫁娶", "订盟", "开市", "入宅"), ()),
    "驿马": (("出行", "移徙", "赴任"), ()),
    "天恩": (("祭祀", "祈福", "开市", "纳财"), ()),
    "岁德": (("祭祀", "祈福", "修造"), ()),
    "岁德合": (("祭祀", "祈福"), ()),
    "天医": (("求医", "针灸"), ()),          # 传统宜忌条目，非医疗建议；见 §6 免责
    "月空": (("上表章",), ()),
    "黄道日": ((), ()),
    "建除黄道": ((), ()),
    "吉宿值日": ((), ()),
}

XIONGSHA_YIJI: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...]]] = {
    "月建": ((), ("动土", "掘井", "开仓")),
    "月破": ((), ("嫁娶", "开市", "动土", "安葬", "出行")),
    "月厌": ((), ("嫁娶", "出行", "移徙", "远行")),
    "月刑": ((), ("词讼", "动土")),
    "月害": ((), ("嫁娶", "开市", "出行")),
    "月煞": ((), ("嫁娶", "开市", "安葬")),
    "灾煞": ((), ("出行", "移徙", "赴任")),
    "劫煞": ((), ("出行", "开市", "赴任")),
    "四离": ((), ("嫁娶", "出行", "赴任", "移徙")),
    "四绝": ((), ("嫁娶", "出行", "赴任", "移徙", "开市")),
    "杨公忌": ((), ("嫁娶", "出行", "开市", "赴任")),
    "十恶大败": ((), ("开市", "交易", "立券", "纳财")),
    "受死": ((), ("嫁娶", "安葬", "出行")),
    "往亡": ((), ("出行", "赴任", "嫁娶")),
    "归忌": ((), ("出行", "移徙", "归家")),
}

DABAI_NAMES = ("甲辰", "乙巳", "丙申", "丁亥", "戊戌",
               "己丑", "庚辰", "辛巳", "壬申", "癸亥")


# ---------------------------------------------------------------------------
# 6. 内部工具
# ---------------------------------------------------------------------------

def _weekday_cn(jd: int) -> str:
    """按儒略日数取星期（0=星期一 … 6=星期日）。儒略日 +1 後 mod 7 的经典式。"""
    return "星期" + "一二三四五六日"[(jd + 1) % 7]


def _hour_gan_idx(day_gan: int, hour_zhi: int) -> int:
    """五鼠遁：甲己日起甲子时。hour_gan = (日干序 % 5 * 2 + 时支序) % 10。"""
    return (day_gan % 5 * 2 + hour_zhi) % 10


def _season(month_zhi: int) -> int:
    """节气月支 → 季序号：0 春（寅卯辰）1 夏（巳午未）2 秋（申酉戌）3 冬（亥子丑）。"""
    return ((month_zhi - 2) % 12) // 3


def _ju_long(month_zhi: int) -> int:
    """月支所属三合局的长生支：申子辰→申、巳酉丑→巳、寅午戌→寅、亥卯未→亥。"""
    return JU_LONG[month_zhi % 4]


def _xiu_index(jd: int, anchor: str = "2024-02-01房") -> int:
    """二十八宿值日序（0=角 … 27=轸）。

    实测锚点：2024-02-01（乙未日）房宿(3)，2024-02-10（甲辰日）室宿(12)，
    且 02-01 → 02-06 连续六日给出 房心尾箕斗女，与便民查询万年历逐日一致。
    通用公式：index = (宿锚序 + (jdn - 锚jdn)) % 28。
    """
    base_jd, base_idx = XIU_ANCHORS[anchor]
    return (base_idx + (jd - base_jd)) % 28


XIU_ANCHORS: Dict[str, Tuple[int, int]] = {
    "2024-02-01房": (jdn(2024, 2, 1), 3),
    "1900-01-01角": (jdn(1900, 1, 1), 0),
}


def _term_day_jdn(year: int, deg: int) -> int:
    """某公历年内视黄经 = deg 的节气日（北京时区日期）的儒略日数。"""
    return int(solar_term_jd(year, deg) + 8.0 / 24.0 + 0.5)


_SI_LI_DEGS = (0, 90, 180, 270)       # 春分 夏至 秋分 冬至（气）→ 四离
_SI_JUE_DEGS = (315, 45, 135, 225)    # 立春 立夏 立秋 立冬（节）→ 四绝
_SI_LI_NAMES = {0: "春分", 90: "夏至", 180: "秋分", 270: "冬至"}
_SI_JUE_NAMES = {315: "立春", 45: "立夏", 135: "立秋", 225: "立冬"}


def _jieqi_adjacent(jd: int) -> Tuple[Optional[str], Optional[str]]:
    """返回 (四离所属节气, 四绝所属节气)；当日是某节气前一日时命中。"""
    y = ymd_from_jdn(jd)[0]
    li = jue = None
    for deg in _SI_LI_DEGS:
        for yy in (y - 1, y, y + 1):
            if _term_day_jdn(yy, deg) == jd + 1:
                li = _SI_LI_NAMES[deg]
    for deg in _SI_JUE_DEGS:
        for yy in (y - 1, y, y + 1):
            if _term_day_jdn(yy, deg) == jd + 1:
                jue = _SI_JUE_NAMES[deg]
    return li, jue


_NZ = "〇一二三四五六七八九"


def _nz(n: int) -> str:
    """整数 → 汉字数字：1–99 用「十一／二十」式，>=100 逐位读（年份用，如 二〇二四）。"""
    n = int(n)
    if n >= 100:
        return "".join(_NZ[int(ch)] for ch in str(n))
    if n < 10:
        return _NZ[n]
    if n < 20:
        return "十" + (_NZ[n % 10] if n % 10 else "")
    return _NZ[n // 10] + "十" + (_NZ[n % 10] if n % 10 else "")


def _ctx(inst, month_zhi: int) -> Dict[str, object]:
    """把一次排盘要用到的标量先算好，供各子算法共用。

    ``Instant.day_gz`` / ``year_gz`` 是六十甲子序号（int），故干序 = %10、支序 = %12。
    """
    jd = int(inst.day_jdn)
    gz = int(inst.day_gz) % 60
    dg = gz % 10
    dz = gz % 12
    yg = int(inst.year_gz) % 10
    try:
        lunar = inst.lunar
        lun_key = (int(lunar.month), int(lunar.day))
        lun_ok = True
        lun_text = "%s年%s月%s日" % (
            _nz(int(lunar.year)),
            ("闰" if bool(lunar.is_leap) else "") + _nz(int(lunar.month)),
            _nz(int(lunar.day)),
        )
    except Exception:                      # 内核 lunar_from_jdn 已知缺陷兜底
        lun_key = None
        lun_ok = False
        lun_text = ""
    return {
        "inst": inst, "jd": jd, "day_gan": dg, "day_zhi": dz,
        "year_gan": yg, "month_zhi": month_zhi, "lunar": lun_key,
        "lunar_ok": lun_ok, "lunar_text": lun_text,
        "day_gz": gz,
    }



# ---------------------------------------------------------------------------
# 7. 各项判定
# ---------------------------------------------------------------------------

def jianchu_of(month_zhi: int, day_zhi: int) -> Dict[str, object]:
    """建除十二神：index = (日支 - 月支) % 12。"""
    idx = (day_zhi - month_zhi) % 12
    yi, ji = JIANCHU_YIJI[idx]
    return {
        "神": JIANCHU_NAMES[idx],
        "序": idx,
        "黄道": idx in JIANCHU_HUANG,
        "吉凶": "吉" if idx in JIANCHU_HUANG else "凶",
        "宜": list(yi),
        "忌": list(ji),
    }


def zhishen_of(month_zhi: int, day_zhi: int) -> Dict[str, object]:
    """日家黄黑道十二神（值神）：god = (日支 - 2*月支 + 4) % 12。"""
    idx = (day_zhi - 2 * month_zhi + 4) % 12
    yi, ji = HUANGDAO_YIJI[idx]
    return {
        "神": HUANGDAO_NAMES[idx],
        "序": idx,
        "黄道": idx in HUANGDAO_SET,
        "吉凶": "吉" if idx in HUANGDAO_SET else "凶",
        "宜": list(yi),
        "忌": list(ji),
    }


def xiu_of(jd: int, anchor: str = "2024-02-01房") -> Dict[str, object]:
    """二十八宿值日。"""
    idx = _xiu_index(jd, anchor)
    name, xiang, full, wx, jx = XIUXIU_TABLE[idx]
    yi, ji = XIU_YIJI[name]
    return {
        "宿": name + "宿",
        "全名": full,
        "四象": xiang,
        "动物": full[-1],
        "五行": wx,
        "吉凶": jx,
        "序": idx,
        "宜": list(yi),
        "忌": list(ji),
    }


def chongsha_of(day_zhi: int) -> Dict[str, str]:
    """冲煞：日支六冲 → 冲生肖；三合局 → 煞方（申子辰南、巳酉丑东、寅午戌北、亥卯未西）。"""
    chong = (day_zhi + CHONG_OFFSET) % 12
    sha = ("南", "东", "北", "西")[day_zhi % 4]
    return {"冲": SHENGXIAO[chong], "冲支": ZHI[chong], "煞方": sha}


def pengzu_of(day_gan: int, day_zhi: int) -> Dict[str, str]:
    return {"干": PENGZU_GAN[day_gan], "支": PENGZU_ZHI[day_zhi]}


def _jishen_hits(c: Dict[str, object], zs: Dict[str, object]) -> List[str]:
    """吉神命中列表（按 JISHEN_YIJI 的键序，便于复算）。"""
    m = int(c["month_zhi"])
    dg = int(c["day_gan"])
    dz = int(c["day_zhi"])
    hits: List[str] = []

    # 天德 / 天德合
    kind, val = TIANDE[m]
    if (kind == "干" and dg == val) or (kind == "支" and dz == val):
        hits.append("天德")
    if kind == "干" and dg == GAN_HE[val]:
        hits.append("天德合")
    if kind == "支" and dz == LIUHE_MAP[val]:
        hits.append("天德合")
    # 月德 / 月德合（月德合 = 月德之干六合，是另一日）
    yd = YUEDE[m]
    if dg == yd:
        hits.append("月德")
    if dg == GAN_HE[yd]:
        hits.append("月德合")
    # 天赦
    if (dg, dz) == TIANSHE[_season(m)]:
        hits.append("天赦")
    # 月恩：月建所生之干，阴阳与月支同
    yy = (m % 2 == 0)                 # 阳支：子寅辰午申戌（支序偶数）
    base = WX.index(_WX_OF_ZHI[m])
    child = (base + 1) % 5
    gan = _YANG_GAN[child] if yy else _YIN_GAN[child]
    if dg == gan:
        hits.append("月恩")
    # 母仓
    if dz in MUCAANG[_season(m)]:
        hits.append("母仓")
    # 三合 / 六合
    if dz != m and (dz % 4) == (m % 4):
        hits.append("三合")
    if LIUHE_MAP[m] == dz:
        hits.append("六合")
    # 驿马
    if (_ju_long(m) + 6) % 12 == dz:
        hits.append("驿马")
    # 月空：月德之干的对冲干（正月月德丙、月空壬；⚠️待核实）
    if dg == (yd + 6) % 10:
        hits.append("月空")
    # 天医：正月起丑，顺行十二辰（= 月支前一辰）
    if dz == (m - 1) % 12:
        hits.append("天医")
    # 天恩：甲子–戊辰、己卯–癸未、己酉–癸丑 共 15 日
    if int(c["day_gz"]) in TIANEN_GZ:
        hits.append("天恩")
    # 岁德 / 岁德合
    yg = int(c["year_gan"])
    sd = yg if yg % 2 == 0 else (yg + 5) % 10
    if dg == sd:
        hits.append("岁德")
    if dg == GAN_HE[sd]:
        hits.append("岁德合")
    # 值神黄道 / 建除黄道 / 吉宿值日
    if bool(zs["黄道"]):
        hits.append("黄道日")
    return hits


_WX_OF_ZHI: Dict[int, str] = {
    0: "水", 1: "土", 2: "木", 3: "木", 4: "土", 5: "火",
    6: "火", 7: "土", 8: "金", 9: "金", 10: "土", 11: "水",
}
_YANG_GAN: Tuple[int, ...] = (0, 2, 4, 6, 8)      # 甲乙丙丁戊己庚辛壬癸 的阳干序
_YIN_GAN: Tuple[int, ...] = (1, 3, 5, 7, 9)


def _xiongsha_hits(c: Dict[str, object]) -> List[str]:
    """凶煞命中列表。"""
    m = int(c["month_zhi"])
    dz = int(c["day_zhi"])
    jd = int(c["jd"])
    hits: List[str] = []
    if dz == m:
        hits.append("月建")
    if dz == (m + 6) % 12:
        hits.append("月破")
    if dz == (-m) % 12:
        hits.append("月厌")
    if XING_MAP[m] == dz:
        hits.append("月刑")
    if HAI_MAP[m] == dz:
        hits.append("月害")
    if (_ju_long(m) + 8) % 12 == dz:
        hits.append("月煞")
    if (_ju_long(m) + 10) % 12 == dz:
        hits.append("灾煞")
    if (_ju_long(m) + 9) % 12 == dz:
        hits.append("劫煞")
    li, jue = _jieqi_adjacent(jd)
    if li:
        hits.append("四离")
    if jue:
        hits.append("四绝")
    lun = c.get("lunar")
    if lun is not None and tuple(lun) in YANGGONG:
        hits.append("杨公忌")
    if int(c["day_gz"]) in SHIE_DABAI:
        hits.append("十恶大败")
    if SHOUSI[m] == dz:
        hits.append("受死")
    if WANGWANG[m] == dz:
        hits.append("往亡")
    if GUIJI[m] == dz:
        hits.append("归忌")
    return hits


def jishi_of(day_zhi: int, day_gan: int) -> List[Dict[str, str]]:
    """12 吉时：时家黄黑道，god = (时支 - 日支 + 4) % 12。"""
    out: List[Dict[str, str]] = []
    for hz in range(12):
        god = (hz - day_zhi + 4) % 12
        out.append({
            "时辰": ZHI[hz],
            "干支": GAN[_hour_gan_idx(day_gan, hz)] + ZHI[hz],
            "神": SHI_GOD_NAMES[god],
            "吉凶": "吉" if god in HUANGDAO_SET else "凶",
        })
    return out


# ---------------------------------------------------------------------------
# 8. 宜忌合成
# ---------------------------------------------------------------------------
# 三源投票：神煞层（吉神＋凶煞＋值神，layer 0）> 建除层（layer 1）> 宿层（layer 2）。
# 冲突裁决：同一条目若出现「忌」票，且该忌票层级 <= 任一宜票层级 → 判为忌；
# 反之若最强（层级最小）的票是宜 → 判为宜。同层内「忌」优先于「宜」。
# 严格度：
#   宽：三层全参与，宜/忌各取前 8 条；
#   严：只取 layer 0–1，且任一条目只要出现过对立票就整体剔除（宁缺勿滥）。

def _compose(c: Dict[str, object], jianchu, zhishen, xiu, js_hits, xs_hits,
             strict: str) -> Dict[str, object]:
    votes: List[Tuple[str, str, int, str]] = []   # (条目, 宜/忌, 层, 来源)
    for name in js_hits:
        yi, ji = JISHEN_YIJI[name]
        for it in yi:
            votes.append((it, "宜", 0, name))
        for it in ji:
            votes.append((it, "忌", 0, name))
    for name in xs_hits:
        yi, ji = XIONGSHA_YIJI[name]
        for it in yi:
            votes.append((it, "宜", 0, name))
        for it in ji:
            votes.append((it, "忌", 0, name))
    for it in zhishen["宜"]:
        votes.append((it, "宜", 0, "值神·" + str(zhishen["神"])))
    for it in zhishen["忌"]:
        votes.append((it, "忌", 0, "值神·" + str(zhishen["神"])))
    for it in jianchu["宜"]:
        votes.append((it, "宜", 1, "建除·" + str(jianchu["神"])))
    for it in jianchu["忌"]:
        votes.append((it, "忌", 1, "建除·" + str(jianchu["神"])))
    for it in xiu["宜"]:
        votes.append((it, "宜", 2, "宿·" + str(xiu["宿"])))
    for it in xiu["忌"]:
        votes.append((it, "忌", 2, "宿·" + str(xiu["宿"])))

    allowed = (0, 1, 2) if strict == "宽" else (0, 1)
    votes = [v for v in votes if v[2] in allowed]

    # 归并：条目 → 票
    bucket: Dict[str, List[Tuple[str, int, str]]] = {}
    for item, kind, layer, src in votes:
        bucket.setdefault(item, []).append((kind, layer, src))

    yi_out: List[Tuple[int, str]] = []
    ji_out: List[Tuple[int, str]] = []
    basis: Dict[str, Dict[str, object]] = {}
    for item, vs in bucket.items():
        kinds = {k for k, _, _ in vs}
        if strict == "严" and len(kinds) > 1:
            continue
        vs_sorted = sorted(vs, key=lambda x: (x[1], 0 if x[0] == "忌" else 1))
        kind, layer, _ = vs_sorted[0]
        first = min(v[1] for v in vs)
        basis[item] = {"层": first,
                       "源": sorted({s for _, _, s in vs})}
        if kind == "宜":
            yi_out.append((first, item))
        else:
            ji_out.append((first, item))

    yi_out.sort(key=lambda x: (x[0], x[1]))
    ji_out.sort(key=lambda x: (x[0], x[1]))
    return {
        "宜": [i for _, i in yi_out[:8]],
        "忌": [i for _, i in ji_out[:8]],
        "依据": {i: basis[i] for _, i in yi_out[:8] + ji_out[:8]},
    }


# ---------------------------------------------------------------------------
# 9. 对外入口
# ---------------------------------------------------------------------------

_DEFAULT_OPTIONS = {"建除流派": "节气月", "宿锚点": "2024-02-01房", "宜忌严格度": "宽"}
_ALLOWED = {
    "建除流派": ("节气月", "农历月"),
    "宿锚点": ("2024-02-01房", "1900-01-01角"),
    "宜忌严格度": ("宽", "严"),
}


def _resolve_options(options: Optional[Dict[str, str]]) -> Dict[str, str]:
    opt = dict(_DEFAULT_OPTIONS)
    if options:
        if not isinstance(options, dict):
            raise ValueError("options 必须是 dict 或 None")
        for k, v in options.items():
            if k not in _ALLOWED:
                raise ValueError("未知 options 键: %r（允许: %s）" % (k, list(_ALLOWED)))
            if v not in _ALLOWED[k]:
                raise ValueError("options[%r] 取值非法: %r（允许: %s）"
                                 % (k, v, list(_ALLOWED[k])))
            opt[k] = v
    return opt


def almanac(inst, options: Optional[Dict[str, str]] = None) -> Dict[str, object]:
    """排出某一天的日家盘。

    参数
    ----
    inst : wushu.core.Instant
        需带日期；``hh/mi`` 只影响「吉时」之外无影响（本盘是日级盘）。
    options : dict | None
        ``{"建除流派": "节气月"|"农历月", "宿锚点": "2024-02-01房"|"1900-01-01角",
        "宜忌严格度": "宽"|"严"}``，非法键/值抛 ``ValueError``。

    返回
    ----
    dict，键见文档 §1.2：日期 / 农历 / 日干支 / 月建 / 值神 / 建除 / 二十八宿 /
    吉神 / 凶煞 / 宜 / 忌 / 依据 / 冲煞 / 彭祖百忌 / 吉时 / 说明 / 口径。
    """
    opt = _resolve_options(options)
    y, mo, d = int(inst.y), int(inst.m), int(inst.d)

    # 建除用的月支：节气月（默认）或农历月
    if opt["建除流派"] == "农历月":
        try:
            mm = int(inst.lunar.month)
            month_zhi = (mm + 1) % 12
        except Exception:
            month_zhi = int(ZHI.index(inst.month_zhi))
    else:
        month_zhi = int(ZHI.index(inst.month_zhi))

    c = _ctx(inst, month_zhi)
    dz = int(c["day_zhi"])
    dg = int(c["day_gan"])

    jc = jianchu_of(month_zhi, dz)
    zs = zhishen_of(month_zhi, dz)
    xiu = xiu_of(int(c["jd"]), opt["宿锚点"])
    js = _jishen_hits(c, zs)
    xs = _xiongsha_hits(c)

    # 建除/值神 的黄道属性归入神煞层，便于使用者一眼看出黄道日
    if bool(jc["黄道"]) and "建除黄道" not in js:
        js.append("建除黄道")
    if xiu["吉凶"] == "吉":
        js.append("吉宿值日")

    mix = _compose(c, jc, zs, xiu, js, xs, opt["宜忌严格度"])

    # 口径回显
    show = dict(opt)
    show["月建口径"] = ("节气月（Instant.month_zhi=%s）" % ZHI[month_zhi])
    show["待核实"] = ["宿值日锚点", "建除用节气月还是农历月", "日家黄道神起法",
                      "受死/往亡/归忌起例", "月煞起例", "宿级宜忌细目"]
    if not c["lunar_ok"]:
        show["农历告警"] = "内核 lunar_from_jdn 当日不可用（2015–2030 年 12 月下旬已知缺陷）"

    lunar_text = c["lunar_text"]
    if not lunar_text:
        lunar_text = "（内核农历数据当日缺失）"

    return {
        "日期": "%04d-%02d-%02d %s" % (y, mo, d, _weekday_cn(int(c["jd"]))),
        "农历": "农历%s（%s年）" % (lunar_text, gz_str(int(inst.year_gz))),
        "日干支": GAN[dg] + ZHI[dz],
        "月建": {
            "支": ZHI[month_zhi],
            "月柱": str(inst.month_gz),
            "节气": str(inst.current_term),
            "口径": opt["建除流派"],
        },
        "值神": zs,
        "建除": jc,
        "二十八宿": xiu,
        "吉神": sorted(set(js), key=lambda s: (s not in JISHEN_YIJI, s)),
        "凶煞": xs,
        "宜": mix["宜"],
        "忌": mix["忌"],
        "依据": mix["依据"],
        "冲煞": chongsha_of(dz),
        "彭祖百忌": pengzu_of(dg, dz),
        "吉时": jishi_of(dz, dg),
        "说明": DISCLAIMER,
        "口径": show,
    }


def format_text(d: Dict[str, object]) -> str:
    """把 ``almanac()`` 的结果渲染成一段可粘贴的中文文本（示例、终端输出用）。"""
    lines: List[str] = []
    lines.append("%s（%s）" % (d["日期"], d["农历"]))
    lines.append("日干支 %s｜月建 %s（%s）｜值神 %s（%s）｜建除 %s（%s）"
                 % (d["日干支"], d["月建"]["支"], d["月建"]["节气"],
                    d["值神"]["神"], d["值神"]["吉凶"],
                    d["建除"]["神"], d["建除"]["吉凶"]))
    x = d["二十八宿"]
    lines.append("二十八宿 %s（%s·%s·%s）"
                 % (x["宿"], x["全名"], x["五行"], x["吉凶"]))
    lines.append("吉神 %s" % " ".join(d["吉神"]))
    lines.append("凶煞 %s" % (" ".join(d["凶煞"]) if d["凶煞"] else "（无）"))
    lines.append("宜 %s" % " ".join(d["宜"]))
    lines.append("忌 %s" % " ".join(d["忌"]))
    lines.append("冲煞 冲%s(%s) 煞%s"
                 % (d["冲煞"]["冲"], d["冲煞"]["冲支"], d["冲煞"]["煞方"]))
    lines.append("彭祖百忌 %s／%s" % (d["彭祖百忌"]["干"], d["彭祖百忌"]["支"]))
    ji = [h for h in d["吉时"] if h["吉凶"] == "吉"]
    lines.append("吉时 %s" % "、".join("%s时%s" % (h["时辰"], h["神"]) for h in ji))
    lines.append("说明 %s" % d["说明"])
    return "\n".join(lines)
