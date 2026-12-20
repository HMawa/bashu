# 交接文档 · 玄学八术排盘内核 + 一屏多盘网页

> **版本** `wushu 1.0.0` ｜ **交接日** 2026-11-01 ｜ **状态** 全绿（580 项测试 + 12 个校验脚本 exit 0）
>
> 本文写给**接手运维/开发的人**：怎么装、怎么起、接口长什么样、哪些地方不能信、坏了先查哪里。
> 面向使用者的说明在 [README.md](README.md)；算法细节在 [docs/](docs/)（14 份规格书，12 742 行）。

---

## 0 一句话

一个**纯 Python 标准库**实现的玄学八术排盘内核（八字 / 梅花 / 六爻 / 紫微 / 奇门 / 大六壬 / 太乙 / 玄空飞星 + 黄历），
外挂一个**零依赖**的 HTTP 服务与单文件网页，同一个时刻一次算完八术，并给出**规则化的传统吉凶档位**。

```
时刻 + 经度 + 性别 + 口径  ──►  /api/pan  ──►  八术盘面 + 黄历 + 解读 + 交叉校验 + 共振 + 五行画像
```

---

## 1 能做什么 / 不做什么（先划边界，免得预期错位）

| 能做 | 不能做 |
|---|---|
| 给定时刻排出八术盘面，**规则确定、可复算、可穷举验证** | 预测未来、给概率、说"必然发生" |
| 每术给一个档位（大吉/吉/平/凶/大凶/无评估）+ −100…+100 分值，**每条带 `docs/` 依据锚点** | 疾病、寿命、法律、投资、婚配的必然性判断 |
| 黄历：建除、值神、二十八宿、冲煞、彭祖百忌、宜/忌、吉时 | 通书全量"逐日吉神凶煞"（只实现了三源合成，见 §10） |
| 八术并列对照：众数、同向、分歧（**不加权投票、不出综合分**） | 把八术折算成一个"总吉凶分" |
| 流派分歧做成**代码开关**（四化表三口径、斗君 A/B、拆补/置闰、换日换年、五黄寄宫…） | 假装"只有一个正统算法" |

**合规口径（对外文案请照抄）**：
> 传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。

---

## 2 交付清单

```
wushu/                          仓库根目录
├── README.md                   总索引：八术速览、口径包、Web、校验体系、13 个"通行说法是错的"
├── ALGORITHM.md                八术算法总纲（单文件 2302 行 / 94 表）：要照着写代码就看这份
├── HANDOVER.md                 ← 本文件
├── run_all.py                  一键回归（单元测试 + 12 个校验脚本，约 20 s，退出码 0/1）
├── docs/                       14 份算法规格书（输入输出 → 数据表 → 步骤+伪代码 → 流派 → 示例 → 陷阱 → 待核实）
│   ├── 00-历法与干支基础.md        599 行 / 20 表   ← 公共底座，唯一定义源
│   ├── 01-六爻纳甲.md             686 / 17
│   ├── 02-紫微斗数排盘.md         1327 / 59
│   ├── 03-四柱八字.md            1478 / 35
│   ├── 04-梅花易数.md             496 / 11
│   ├── 05-奇门遁甲.md             816 / 15
│   ├── 06-五术统一内核与融合.md     533 / 13   ← 四层架构与融合契约
│   ├── 07-大六壬.md              1684 / 62
│   ├── 08-太乙神数.md            1464 / 33
│   ├── 09-玄空飞星.md            1793 / 66
│   ├── 10-流派口径差异实验.md      507 / 22   ← 5844 天全量实验：置闰 vs 拆补差 33.66%
│   ├── 11-界面设计与动效规范.md     360 / 16
│   ├── 12-黄历与日家吉凶.md        728 / 24
│   └── 13-吉凶评估口径与免责.md     271 / 5    ← L3 解读层的契约与红线
├── src/
│   ├── wushu/                  10 621 行 / 17 文件（全部标准库）
│   │   ├── core.py             历法内核：JDN/节气/朔望/农历含闰月/干支/旬空/纳音/藏干/十神/十二长生/八卦/纳甲/Instant
│   │   ├── arts.py             八术排盘：bazi / meihua / liuyao / ziwei / qimen / dayun（+ 三扩展术在各自模块）
│   │   ├── options.py          口径包 Options（四化表/斗君/定局法/换日换年/坐向/置闰阈值）
│   │   ├── unified.py          融合层：Moment / five_arts / cross_checks / resonance / timeline / 黄历 / 解读 / render
│   │   ├── almanac.py          黄历：建除、值神、二十八宿、冲煞、彭祖百忌、宜忌、吉时
│   │   ├── interp.py           L3 解读：内建梅花/六爻/奇门评估 + _normalize + evaluate_all + summary（众数/一致性）
│   │   ├── interp_bazi.py / interp_ziwei.py / interp_liuren.py / interp_taiyi.py / interp_fengshui.py
│   │   ├── liuren.py / taiyi.py / fengshui.py   三扩展术排盘
│   │   └── cli.py / __main__.py 命令行入口（python -m wushu）
│   ├── tests/                  5 374 行 / 13 文件 / **580 项断言**
│   └── ...
├── verify/                     3 619 行 / 12 个校验脚本 + _stats.py（统计）
└── web/                        7 654 行 / 7 文件（零依赖前端）
    ├── serve.py                HTTP 服务（静态白名单 + /api/pan）
    ├── index.html / app.js / style.css
    ├── build_single.py         把 css+js 打成一个自包含 html（不内联任何盘面数据）
    └── 五术同盘.html            单文件便携版（174.8 KB，外链 0，双击即用）
```

**不要上传**：`.tmp/`（截图与临时 profile）、`__pycache__/`、`*.pyc`。

---

## 3 运行环境

| 项 | 要求 |
|---|---|
| Python | **≥ 3.11 建议**；本机实测 **3.12.10**（代码用了 `str \| None` PEP 604 注解与 `dataclass(frozen=True)`） |
| 第三方包 | **无**。全部 `import` 均来自标准库（已扫描：`argparse/dataclasses/json/math/re/tempfile/http.server/unittest/…`），`pip install` 不需要 |
| 数据库 | 无 |
| 外网 | 不调用任何外部 API（节气/天文全是解析式现算） |
| 磁盘写入 | **服务进程不写盘**（唯一的持久层是浏览器 `localStorage` 与生成物 `web/五术同盘.html`） |
| Node | 仅可选（`node --check web/app.js` 语法自检）；不装不影响运行 |

---

## 4 三条起步命令

```bash
cd /srv/wushu

# ① 命令行：给一个时刻，看八术 + 黄历 + 解读的纯文本
cd src && python3 -m wushu "2026-11-01 16:27" --lon 116.4
cd src && python3 -m wushu "2026-11-01 16:27" --lon 116.4 --json | head -c 400

# ② 网页服务（默认 127.0.0.1:8765）
python3 web/serve.py --host 0.0.0.0 --port 8765
# 浏览器打开 http://<server>:8765/

# ③ 单文件便携版（打进一个 html，可离线双击）
python3 web/build_single.py     # → web/五术同盘.html
```

**CLI 常用参数**

| 参数 | 说明 |
|---|---|
| `"YYYY-MM-DD HH:MM"` | 位置参数，本地时刻（十进制） |
| `--lon 116.4` | 经度，默认 120（东八区中央经线） |
| `--tz 8` | 时区偏移，默认 8 |
| `--gender male\|female` | 性别，影响八字大运顺逆 |
| `--true-solar` | 用真太阳时（经度改正 + 均时差） |
| `--no-eot` | 不做均时差改正 |
| `--day-divide zi23\|zi00` | 23:00 换日 / 00:00 换日 |
| `--year-divide lichun\|zheng` | 立春换年 / 正月初一换年（内部归一为 `lunar`） |
| `--nums 7 5` | 梅花报数起卦 |
| `--moving 1-6` | 指定动爻 |
| `--ju 1-9` | 强制奇门局数 |
| `--mutagen` `--doujun` `--qimen-method` `--zhirun-threshold` `--shan` `--xiang` | 口径开关（见 §6） |
| `--no-reading` | 不算解读层（黄历仍算，因为黄历只描述日期） |
| `--json` | 输出 JSON 而不是文本 |

---

## 5 服务器部署

### 5.1 上传与环境探活

```bash
# 本地（Windows）→ 服务器
rsync -av --exclude '.tmp' --exclude '__pycache__' ./  user@server:/srv/wushu/

# 服务器
cd /srv/wushu
python3 -V                                     # 期望 ≥3.11
cd src && python3 -m unittest discover -s tests   # 期望 Ran 580 tests ... OK
cd /srv/wushu && python3 -c "import sys; sys.path.insert(0,'src'); import wushu; print(wushu.__version__)"
```

### 5.2 systemd（推荐）

`/etc/systemd/system/wushu.service`

```ini
[Unit]
Description=Wushu Pan (玄学八术排盘) HTTP service
After=network.target

[Service]
Type=simple
User=wushu
Group=wushu
WorkingDirectory=/srv/wushu
ExecStart=/usr/bin/python3 /srv/wushu/web/serve.py --host 127.0.0.1 --port 8765
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=3
# 服务不写盘，可用严格沙箱
NoNewPrivileges=true
PrivateTmp=true
ProtectHome=true
ProtectSystem=strict

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wushu
sudo systemctl status wushu --no-pager
curl -s 'http://127.0.0.1:8765/api/pan?dt=2026-11-01T16:27' | head -c 200; echo
```

> 只绑 `127.0.0.1`，对外一律走 nginx —— 服务本身**没有鉴权**。

### 5.3 nginx 反代（含 gzip、超时、可选鉴权与限速）

```nginx
server {
    listen 443 ssl http2;
    server_name pan.example.com;

    ssl_certificate     /etc/letsencrypt/live/pan.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/pan.example.com/privkey.pem;

    gzip on;
    gzip_min_length 1024;
    gzip_types application/json text/css application/javascript text/html text/plain;

    # 单请求约 66 ms / 95 KB：公网建议限速，防止被当算力端点
    limit_req_zone $binary_remote_addr zone=wushu:10m rate=10r/s;

    location / {
        limit_req zone=wushu burst=20 nodelay;
        proxy_pass http://127.0.0.1:8765;
        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 30s;
    }

    # 需要最小门槛时打开
    # auth_basic "wushu";
    # auth_basic_user_file /etc/nginx/.htpasswd;
}
```

**必须知道的暴露面**：`/api/pan` 是**无状态纯计算**（不写盘、不外呼、不读用户数据），所以"被打"的代价是 CPU，不是数据泄露；
静态侧只有 5 个文件的白名单（`/`、`/index.html`、`/app.js`、`/style.css`、`/README.md`），
`/serve.py` 等一律 404。风险主要是**CPU 被刷**与**免责文案被截断**，前者用 `limit_req`/内网白名单，后者别改前端免责区。

### 5.4 Windows 上运行

```powershell
$env:PYTHONIOENCODING='utf-8'          # 建议：传统 GBK 控制台可能把部分符号显示为替换字符
python web\serve.py --host 127.0.0.1 --port 8765
```

`serve.py` 在 Windows 上已处理 `allow_reuse_address`（否则两个进程会抢同一端口）；端口被占用时会**自动顺延**并在启动行提示。

`run_all.py` 已把标准输出的编码错误处理设为 `replace`，在 GBK 控制台也能跑完总结行；如果仍遇到显示问题，可使用 Windows Terminal 或设置 `PYTHONIOENCODING=utf-8`。

本仓库不包含也不要求特定的线上服务器配置；需要公网部署时，按 §5.1–5.3 的通用示例配置，并自行补上 HTTPS、访问控制与日志轮转。不要把私钥、token、真实服务器地址或客户数据提交进仓库。

---
## 6 HTTP 接口手册

### 6.1 `GET /api/pan`（别名 `/api`、`/pan`）

**请求参数**（query string，除 `dt` 外全部可省）

| 参数 | 取值 | 默认 | 说明 |
|---|---|---|---|
| `dt` | `2026-11-01T16:27`（也接受空格、`20261101 1627`、`2026-11-01`） | **必填** | 本地时刻；缺省返回 400 |
| `lon` | 浮点 | `120` | 经度，用于真太阳时与地方时 |
| `tz` | 浮点 | `8` | 时区偏移 |
| `gender` | `male`/`female`/`男`/`女`/`m`/`f` | `male` | 八字大运顺逆 |
| `true_solar` | `1`/`0` | `0` | 用真太阳时 |
| `no_eot` | `1`/`0` | `0` | 不做均时差改正 |
| `day_divide` | `zi23`/`zi00` | `zi23` | 23:00 还是 00:00 换日 |
| `year_divide` | `lichun`/`zheng` | `lichun` | 立春还是正月初一换年 |
| `nums` | `7,5` 或 `7 5` | — | 梅花**报数起卦**（只作用于梅花） |
| `moving` | `1`…`6`（可多个） | — | 指定动爻 |
| `ju` | `1`…`9` | — | 强制奇门局数（对拍古盘用） |
| `mutagen` | `quanshu`/`tianfu_ke`/`tianxiang_ji` | `quanshu` | 紫微四化表（只庚干不同） |
| `doujun` | `B`/`A` | `B` | 流年斗君两解（差 `bri(生时支)` 宫） |
| `qimen` | `chaibu`/`zhirun` | `chaibu` | 奇门定局：拆补法 / 置闰法 |
| `threshold` | `1`…`15` | `9` | 置闰阈值（日）；只有 `qimen=zhirun` 时才有意义 |
| `shan` / `xiang` | 二十四山（`乾`/`乾山`/`巽向`…） | — | 玄空宅盘坐向；**不给则玄空返回 `无评估`** |

例：

```bash
curl -s 'http://127.0.0.1:8765/api/pan?dt=2026-11-01T16:27&lon=116.4&shan=乾&xiang=巽' -o pan.json
```

**响应顶层键**（JSON，UTF-8，约 95 KB）

| 键 | 内容 |
|---|---|
| `版本` | `wushu` 版本 |
| `输入` | 归一化后的输入（时刻/经度/性别/口径） |
| `口径` | 生效口径回显（14 项：四化表/斗君/定局法/置闰阈值/换日/换年/坐山/朝向…） |
| `内核` | L0 投影：四柱、节气、农历、生肖、日旬空/时旬空、均时差、太阳黄经 |
| `黄历` | 建除、值神、二十八宿、冲煞、彭祖百忌、宜/忌、吉时 12 格（缺引擎时是 `{"说明": …}`） |
| `五术` | 八术盘面（键名：八字/梅花/六爻/紫微/奇门/大六壬/太乙/玄空飞星） |
| `交叉校验` | 必须相等的项（年柱/月柱/日柱/时柱/起卦）与"允许不同"的项（日旬空 vs 时旬空） |
| `五行画像` | 八术各自的五行加权计数（**只展示，不合并**） |
| `共振` | 跨术命中的点（五行/卦/宫位/干支） |
| `时间尺度` | 八术各自的"一局管多久" |
| `解读` | `{各术:[{术,档位,分值,条目[],依据[],口径{},说明}], 汇总:{档位,分布,一致性{同向,分歧},说明}, 说明}` |
| `免责` | 免责原文（前端必须原文展示、不可折叠） |

**错误约定**

| 状态码 | 场景 | Body |
|---|---|---|
| `400` | 参数非法（时刻格式/经度/性别/口径取值/局数/动爻…） | `{"error": "输入错误：<中文原文>"}` |
| `404` | 未知路径 / 静态文件缺失 | `{"error": "未找到：<path>"}` |
| `500` | 兜底（不该出现；出现即 bug，请附 `dt` 与日志） | `{"error": "内部错误：<exc>"}` |

**不会静默降级**：非法口径一律 400 + 原文，绝不"悄悄用默认值算出一个盘"。这是刻意的设计（见 §12 排障第 3 条）。

### 6.2 静态路由

`/` → `index.html`、`/app.js`、`/style.css`、`/README.md`（其余 404；`index/app/style` 强制 `no-store`，改完刷新即见）。

---

## 7 架构：四层，改哪层要清楚

| 层 | 职责 | 落点 | 红线 |
|---|---|---|---|
| **L0 数据层** | 历法与基础表（JDN、24 节气、朔望、干支、旬空、纳音、藏干、十神、十二长生、洛书九宫、八卦/64 卦、72 局…） | `core.py` | 全库**唯一**时间源；任何术不许自己再算一遍节气 |
| **L1 结构层** | 八术排盘（只出结构：宫位、星曜、四课三传、九宫、五行生克） | `arts.py`、`liuren.py`、`taiyi.py`、`fengshui.py` | **不许出现吉凶**。`arts.qimen()` 里写"死门凶"就是把 L3 混进 L1 |
| **L2 融合层** | 同盘对照：交叉校验、共振、五行画像、时间尺度 | `unified.py` | 只做**并列与一致性**，不做加权投票 |
| **L3 解读层** | 传统断语打分（档位/分值/条目/依据）+ 黄历宜忌 | `interp.py`、`interp_*.py`、`almanac.py` | 每条带 `docs/` 锚点；不给概率；六项禁区；`--no-reading` 可关 |

数据流（一次请求）：

```
Moment（校验+归一）
  └─ Instant（L0 时间链：真太阳时 → JDN → 节气 → 四柱 → 农历）
       ├─ arts.bazi / meihua / liuyao / ziwei / qimen
       ├─ liuren / taiyi / fengshui（Optional，模块缺失静默跳过）
       ├─ almanac（Optional，缺失→黄历返回"未安装"说明）
       ├─ interp.evaluate_all（八术各 evaluate()，缺失→"无评估"）
       └─ unified：cross_checks / resonance / wuxing_profile / timeline → JSON
```

---

## 8 校验与回归（改完必须跑）

### 8.1 一条命令（推荐）

```bash
cd /srv/wushu && python3 run_all.py          # 全绿时耗时约 20 s、退出码 0
python3 run_all.py --quiet                   # 只报失败与总结
```

它会自动处理两条 cwd 规则（`unittest` 必须在 `src/` 下跑，校验脚本必须在仓库根跑），
失败时打印最后一屏输出并以退出码 1 结束 —— 直接接到 CI / 部署钩子里。

### 8.2 分开跑（排查用）

```bash
# ① 主回归：580 项断言（约 10 s）
cd /srv/wushu/src && python3 -m unittest discover -s tests

# ② 校验脚本：11 个，逐个 exit 0
cd /srv/wushu
for f in verify/check_calendar.py verify/check_solar_terms.py verify/check_ziwei.py \
         verify/check_qimen.py verify/check_liuren.py verify/check_taiyi.py \
         verify/check_fengshui.py verify/check_options.py verify/ref_liuyao.py \
         verify/divergence_experiments.py verify/inventory.py; do
  python3 "$f" >/dev/null 2>&1 && echo "OK   $f" || echo "FAIL $f"
done

# ③ 冒烟：CLI + 接口
cd /srv/wushu/src && python3 -m wushu "2026-11-01 16:27" --lon 116.4 | head -30
curl -s 'http://127.0.0.1:8765/api/pan?dt=2026-11-01T16:27&qimen=zhirun&shan=乾' | head -c 300

# ④ 前端语法 + 单文件重建（改了 web/ 才需要）
node --check web/app.js
python3 web/build_single.py
```

**这些脚本各自的"外部锚点"**（不是自证，是跟古籍/公开数据对拍 —— 这是本项目的核心方法论）：

| 脚本 | 对拍对象 | 关键数字 |
|---|---|---|
| `check_calendar.py` | 两个独立黄历锚点 | 1949-10-01 **甲子**、2000-01-01 **戊午**（双锚点互证 `(JDN+49)%60`） |
| `check_solar_terms.py` | 公开节气时刻 | 2025 立春 22:07:32 vs 公开 22:10:13（系统性偏早 2.5–11 分钟） |
| `check_ziwei.py` | 商余算法独立重生成 | 150 格全等 + 8 个起局锚点 + 四化 40 格 |
| `check_qimen.py` | 定局歌诀三源对拍 | 72 局 + 三条不变量 + 8 神盘签名 |
| `check_liuren.py` | 《六壬大全》原文课例 | **608 项**；九宗门 9/9；17 个(宗门,格) 在 8640 盘全可达 |
| `check_taiyi.py` | 《武備志》卷169「太乙廟算」 | 五组演算全中（积年常数、行宫、主客算 33/10/16/15/34） |
| `check_fengshui.py` | 《五要奇書》四篇白星起例 | **141 项**；`fei(5)==洛书本位` 反推九运盘全表 |
| `check_options.py` | 闭式 + 穷举 + 锚点盘 | 47 项；斗君闭式 1728 组；置闰锚点阳6局 |
| `ref_liuyao.py` | 与我另一份独立实现交叉 | 64 卦宫/世/应 + 384 爻纳甲六亲 **0 处不符** |
| `divergence_experiments.py` | 全量扫描 | 置闰 vs 拆补：**5844 天中 1967 天分歧 = 33.66%** |

> **别被"零差异"骗了**：校验脚本只证明"和它选定的锚点一致"。这个项目历史上三次假绿灯：
> ① 统计脚本用 PowerShell `Get-Content .Count` 数中文行数，**少算约 20%**（后改 `python splitlines()` 权威统计）；
> ② 布局体检用 `grid-auto-rows:min-content` 把卡压到 86px，**"溢出 0" 但内容不可读**；
> ③ 某次测试断言把「孤辰寡宿」按三合而非三会分组，**断言本身错了**、文档是对的。
> 所以改断言时先问一句："它失败过吗？它凭什么会失败？"

---

## 9 性能与容量（本机实测，i7 / Windows）

| 指标 | 数值 |
|---|---|
| `/api/pan` 单请求（暖） | **66 ms**（首次含导入约 105 ms），响应 **94 750 B** |
| CLI 一次 `--json` | ~140 ms（含解释器启动） |
| 并发模型 | `ThreadingHTTPServer`，每连接一线程；**纯 CPU、无锁、无共享状态** |
| 内存 | 进程常驻约 40–60 MB；置闰法用 `lru_cache(maxsize=8192)` 缓存"日→(节气, 闰元, 漂移)" |
| 水平扩展 | 直接多副本 + nginx `upstream`；无需会话粘滞 |
| 缓存策略 | 接口 `Cache-Control: no-store`（同一参数结果确定，可自行在 nginx 加 `proxy_cache`，key 用完整 query） |
| 注意 | 单次请求会算 8 术 + 黄历 + 解读（各自含数千次历法调用），**不要在高并发下关掉限速** |

---

## 10 已知边界与「不要信」的地方

> 全集在每份文档末尾的 `⚠️待核实` 清单；这里是**上线必须知道的 8 条**。

| # | 边界 | 影响 | 处置建议 |
|---|---|---|---|
| 1 | **节气精度** ±0.01° ≈ ±15 分钟（实测系统性偏早 2.5–11 分钟） | 出生时刻落在节气前后 ~15 分钟内时，年柱/月柱可能差一位 | 前端已提示；要求高精度时内置 1900–2100 离线节气表（3.6 万条）对拍 |
| 2 | **置闰法阈值**（原点 1984-12-11、阈值 9 日）是标定值 | 改阈值会改 33% 日子的奇门局 | 已做成 `threshold` 参数，默认不改；要定论需 ≥3 年逐年对拍 |
| 3 | **太乙月计/日计**未实现 | `scope="month"/"day"` 直接抛 `ValueError`；`scope="hour"` 缺 `hour_ji` 也抛 | 接口只出年计；要日计需先解决古历分数复原 |
| 4 | **黄历**：二十八宿锚点、建除用"节气月 vs 农历月"有分歧；通书逐日吉神凶煞未实现 | 宜/忌只在建除/值神/宿 三源上合成，比通书"薄" | 文档已标；不要对外宣称"通书级黄历" |
| 5 | **玄空断吉凶必须给坐向** | 无坐向 → `无评估`（分值 0、条目为参考） | 保持这个行为，不要"猜一个坐向" |
| 6 | **L3 权重是工程标定**（八字 `SCALE=40`、奇门值使落宫星权重减半、太乙掩迫囚击权重、玄空双星 36 组表自设） | 换权重必改分值；不同实现之间分值不可比 | 文档已标 `⚠️待核实`；对外只说"本实现的档位"，别说"标准答案" |
| 7 | **紫微「刑囚夹印」**按字面判据几何不可达（廉贞=紫微−8、天相=−紫微+4 恒隔偶数宫） | 实现改为"廉贞天相同宫且擎羊会照"（主动偏离古籍字面） | 已在 docs/02 §18.9 记录；下游若用字面判据，该格恒不成立 |
| 8 | **六冲卦口径**：本库取 **10 个**（八纯 + 天雷无妄 + 雷天大壮），有的流派算 8 个 | 影响六爻个别卦的"冲"标注 | 文档写明口径；产品层若要 8 个，改 `arts.liuyao` 一处判断 |

**三条"历史 bug 教训"**（改坏了会重犯）：

1. 日柱常数改成 `+9/+50/+14` 会整体偏一位，且**循环位移后仍自洽** —— 只有外部黄历对拍能发现。
2. `JDN`（整数日）对应 **12:00 UT**，`JD = JDN − 0.5` 才是 00:00 UT；混用会让节气差 12 小时。
3. 示例盘必须**由代码打印**再写进文档，不许手抄 —— 奇门例 4 曾手抄错两个八神；校验脚本自己的断言也会错（曾断言"14 主星永不同宫"，而紫微天府可同宫于寅申）。

---

## 11 维护手册

### 11.1 改了内核之后（最小动作集）

```bash
cd /srv/wushu/src && python3 -m unittest discover -s tests     # 必须 OK
cd /srv/wushu && python3 verify/check_calendar.py && python3 verify/check_options.py
python3 web/build_single.py        # 单文件是构建产物，不重建就是旧盘
```

### 11.2 加一术（"四件套"约定）

1. `docs/0X-<术名>.md`：输入输出 → 数据表（**完整，不许"略"**）→ 编号步骤 + Python 伪代码 → 流派开关 → 3–5 个完整示例 → 陷阱 → `⚠️待核实`
2. `src/wushu/<name>.py`：暴露 `<name>(inst, **opts) -> dict`，只出结构（L1），不写吉凶
3. `src/tests/test_<name>.py`：至少覆盖示例盘、边界、异常
4. `verify/check_<name>.py`：**外部锚点**对拍（古籍课例 / 公开数据），不许自证
5. 注册：`src/wushu/unified.py` 的 `_EXT_ARTS`（`importlib` 懒加载，**模块缺失静默跳过**，所以扩展没做完仓库也能跑）
6. 若要断吉凶，再写 `src/wushu/interp_<name>.py` 并加进 `interp._EXT_EVALUATORS`（返回七键，缺数据返 `档位="无评估"`）

### 11.3 加一个口径开关

1. `src/wushu/options.py`：加字段 + 加进 `describe()`（**必须回显**）+ 非法值抛 `ValueError`（**不许静默降级**）
2. 参数用**枚举名**，不要用 bool（`geng_ke_tianfu: bool` 表达不了"天同科天相忌"这种三方差异）
3. 接到 `cli.py`（`--xxx`）、`web/serve.py` 的 `build_caliber()`、`web/app.js` 的口径条、`web/README.md` 参数表
4. 加回归：`src/tests/test_unified.py::TestOptions` + `verify/check_options.py`

### 11.4 前端

- 只改 `web/index.html` / `app.js` / `style.css`，改完 **`python3 web/build_single.py`** 重建单文件
- 设计规范见 [docs/11-界面设计与动效规范.md](docs/11-界面设计与动效规范.md)：五行色只准文字/描边/小色块（**禁铺底**）、只有 `告警` 才红、免责不可折叠、动效可关（`?motion=0`）
- 两个反复踩的坑：①`animation: … both` 会在动画未启动时锁死 `opacity:0`（用 `forwards`）；②init 阶段改写 URL 会吃掉启动参数（先抓 `BOOT_QS` 快照）

---

## 12 排障

| 症状 | 根因 | 处置 |
|---|---|---|
| 打开页面只有一张引导卡 | **正常**（v3 起首屏是空态，不预填盘） | 填时刻回车即可 |
| 页面显示"未连接推演服务" | 服务未起 / 端口不对 / 反向代理 502 | `systemctl status wushu`；`curl 127.0.0.1:8765/` |
| 接口 400「输入错误：…」 | 参数非法（口径取值拼错、`dt` 格式错、`ju` 超 1–9…） | 错误原文已说明非法字段，按原文改；**不要**改代码"容错" |
| 500「内部错误」 | 真 bug | 记下 `dt` + query + 服务日志，回报 |
| 中文乱码 / `UnicodeEncodeError` | Windows GBK 控制台 | `$env:PYTHONIOENCODING='utf-8'` |
| `ModuleNotFoundError: No module named 'wushu'` | 没在 `src/` 下跑测试 | `cd src && python -m unittest discover -s tests`（`web/serve.py` 会自己加 `sys.path`，CLI/测试不会） |
| 端口被占用 | 已有实例 | `--port 8766`（或让自动顺延，启动行会提示真实端口） |
| 单文件打不开 / 白屏 | 手改过 `五术同盘.html`，或用了旧构建 | `python3 web/build_single.py` 重建；**不要手改产物** |
| 盘面与别家 App 不一致 | 多半是口径不同（换日/换年/四化表/定局法/五黄寄宫） | 先看响应里的 `口径` 回显，再对照 docs/10 的量化差异表 |
| 节气临界时刻结果"差一天" | ±15 分钟精度边界（§10 #1） | 属已知边界；要求高精度需离线表 |

---

## 13 交接确认清单

- [ ] 服务器上 `python3 -V` ≥ 3.11
- [ ] `cd src && python3 -m unittest discover -s tests` → **580 tests OK**
- [ ] 12 个 `verify/*.py` 全部 `exit 0`
- [ ] 服务已托管（systemd / supervisor），`Restart=on-failure` 生效
- [ ] nginx 反代 + HTTPS + `limit_req` 已配；确认 `/serve.py` 返回 404
- [ ] `GET /api/pan?dt=…` 返回 200 且含 `黄历`、`解读`、`免责` 三键
- [ ] 前端首屏是空态；填入时刻后 14 张卡有数据；`?debug=1` 溢出 0
- [ ] 免责文案在前端**原文**可见且不可折叠
- [ ] `web/五术同盘.html` 已重建（174.8 KB，外链 0）
- [ ] 备份：整个目录 + `docs/`（12 742 行规格书是无价资产）
- [ ] 交付物清单已确认（§2），`.tmp/`、`__pycache__/` 未上传
- [ ] 接手人已读 [docs/13-吉凶评估口径与免责.md](docs/13-吉凶评估口径与免责.md)（L3 红线在那一份）

---

## 14 术语 & 文档索引

**八术一句话**

| 术 | 一句话 | 规格书 |
|---|---|---|
| 八字 | 四柱干支 + 十神 + 大运流年 | [docs/03](docs/03-四柱八字.md) |
| 六爻 | 起卦 → 装卦（纳甲/六亲/世应/六神）→ 变卦互卦 | [docs/01](docs/01-六爻纳甲.md) |
| 梅花 | 时间/报数起卦 → 体用生克 → 互变错综 | [docs/04](docs/04-梅花易数.md) |
| 紫微 | 五行局 → 安星（150 格表）→ 十二宫 → 四化 → 大限 | [docs/02](docs/02-紫微斗数排盘.md) |
| 奇门 | 定局（72 局）→ 地盘布干 → 值符值使 → 九星八门八神 | [docs/05](docs/05-奇门遁甲.md) |
| 大六壬 | 月将加时 → 四课 → 九宗门 → 三传 | [docs/07](docs/07-大六壬.md) |
| 太乙 | 积年 → 太乙行宫 → 主客算 → 十六神八门 | [docs/08](docs/08-太乙神数.md) |
| 玄空飞星 | 三元九运 → 运/年/月/日/时四盘 → 山向双星 | [docs/09](docs/09-玄空飞星.md) |
| 黄历 | 建除/值神/二十八宿/冲煞/彭祖百忌/宜忌/吉时 | [docs/12](docs/12-黄历与日家吉凶.md) |

**四层**：L0 数据（历法）→ L1 结构（排盘）→ L2 融合（对照）→ L3 解读（吉凶）

**推荐阅读顺序**：`README.md` → `ALGORITHM.md`（八术算法总纲，一个文件看全）→ `docs/00-历法与干支基础.md` → `docs/06-五术统一内核与融合.md` → `docs/13-吉凶评估口径与免责.md` → 各术规格书
>
> 分工：`ALGORITHM.md` 是**给写代码的人**看的（公式/表/参考实现/手算示例/陷阱）；`docs/0X` 是**给查证的人**看的（流派溯源、逐项待核实、更长的示例与完整校验记录）。两份内容同源，若冲突以 `ALGORITHM.md` 的附A「文档与代码的已知分歧」为准。

---

*本文件随代码一起维护：改了接口、口径或边界，请同步改这里，别让交接文档变成历史文件。*
