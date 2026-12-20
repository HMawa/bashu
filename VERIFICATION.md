# 校验说明（VERIFICATION）

> 本文件说明**这个仓库里实际能跑什么、核验了什么、没核验什么**。与任何算法/断语是否"灵验"无关——见 [DISCLAIMER.md](DISCLAIMER.md)。

## 一键回归

环境：Windows 11、Python 3.12.10（只用标准库，无需安装依赖），在仓库根目录：

```powershell
$env:PYTHONIOENCODING='utf-8'   # 可选；让中文输出在旧版控制台更稳
python run_all.py               # 全跑；--quiet 只报失败与总结
```

`run_all.py` 会：

1. 切到 `src/` 执行 `python -m unittest discover -s tests`；
2. 回到仓库根目录，依次执行 `verify/` 下的 **12 个校验脚本**，任一失败则最终退出码为 1；
3. 打印总耗时与「全绿 / 失败」总结。

## 本次核验结果（2026-12-20，清理后）

```text
[OK  ] 单元测试（src/tests）           Ran 580 tests — OK（约 11 s）
[OK  ] verify/check_calendar.py
[OK  ] verify/check_solar_terms.py
[OK  ] verify/check_ziwei.py
[OK  ] verify/check_qimen.py
[OK  ] verify/check_liuren.py
[OK  ] verify/check_taiyi.py
[OK  ] verify/check_fengshui.py
[OK  ] verify/check_options.py
[OK  ] verify/check_unified_reading.py
[OK  ] verify/ref_liuyao.py
[OK  ] verify/divergence_experiments.py
[OK  ] verify/inventory.py
结果：全绿（1 组单元测试 + 12 个校验脚本）    耗时约 23 s
```

说明：

- `run_all.py` 已把标准输出的编码错误处理设为 `replace`；Windows 传统 GBK 控制台遇到不可映射字符不会再中断。
- 部分 `verify/*.py` 会写入 `verify/out_*.txt` 作为证据文件；这些是**生成物**，在 `.gitignore` 中排除，不随仓库提交。
- `verify/ref_liuyao_out.txt` 是 `ref_liuyao.py` 的 64 卦固定参考输出（已入库，供 diff）。

## 这些脚本核验的是什么

- 历法与节气：儒略日、干支、纳音、节气黄经与公开值对拍（`check_calendar.py`、`check_solar_terms.py`）。
- 各术排盘：紫微 150 格、奇门 72 局与不变量、大六壬九宗门全分支与古籍课例、太乙三源互证、玄空四盘起例等等。
- 口径差异：四化表 / 斗君 / 定局 / 换日换年等流派开关在 `divergence_experiments.py` 中全量扫描并量化。
- 解读层与黄历：条目权重、五档阈值、可关闭、不给概率；以及黄历各表的算术不变量（`check_options.py`、`check_unified_reading.py`）。
- 确认的是**实现一致性与可复算性**：同一输入、同一口径下结果确定，文档锚点、参考表与实现不互相矛盾。

## 没有核验、也无法用软件核验的

- 传统术数体系本身的"预测有效性"：这不是软件测试能证明的命题。本项目不声称、也不提供任何概率或科学有效性背书（见 [DISCLAIMER.md](DISCLAIMER.md)）。
- 少数冷门口诀、异文与出处仍在各文档「待核实」清单中；拿到可靠版本后欢迎补证。
- 未经人工逐项复核的浏览器/移动端视觉回归、打印版式与所有可能的第三方采集工具行为；这些不在 `run_all.py` 范围内。
- 生产部署安全（HTTPS、访问控制、日志脱敏、限流）不由本仓库负责；本仓库默认只面向本地回环地址运行。

## 手动检查（可选）

```powershell
python -m wushu "2026-11-01 16:27" --qimen-method zhirun   # 在 src/ 下
python web\build_single.py                                  # 重新生成单文件版
python -m py_compile run_all.py web\serve.py               # 语法检查
```

`web/五术同盘.html` 是构建产物（只内联 CSS/JS 壳，不含盘面数据）；离线双击可用。需要浏览器自动化/JS 语法检查时，可另用 `node --check web/app.js`（可选，非必需）。
