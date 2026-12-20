"""五术统一内核（wushu）—— 六爻 / 紫微斗数 / 八字 / 梅花易数 / 奇门遁甲。

用法::

    from wushu import Moment, unified, render

    res = unified(Moment.parse("2026-11-01 16:27", lon=116.4))
    print(render(res))

    # 或命令行：
    #   python -m wushu "2026-11-01 16:27" --lon 116.4

模块划分
--------
- ``wushu.core``   ：历法与共用数据表（唯一时间入口 ``Instant``）
- ``wushu.arts``   ：五术各自的排盘函数（各术只依赖 core）
- ``wushu.unified``：融合层（同盘 / 交叉校验 / 共振 / 时间尺度对齐）
- ``wushu.cli``    ：命令行入口
"""

from .core import Instant, LunarDate, resolve
from .unified import Moment, render, to_json, unified

__all__ = [
    "Instant", "LunarDate", "resolve",
    "Moment", "unified", "render", "to_json",
]
__version__ = "1.0.0"
