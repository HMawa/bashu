#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""五术同盘 · 本地 Web 服务（零第三方依赖）。

只用 Python 标准库 + 仓库自带的 ``wushu`` 包（``../src``），不需要 pip、不联网。

用法::

    python web/serve.py --port 8765
    python web/serve.py --port 8765 --host 127.0.0.1

路由::

    GET /                        → index.html（静态：app.js / style.css）
    GET /api/pan?dt=…&lon=…      → wushu.unified() 的 JSON

``/api/pan`` 参数（除 dt 外均可省略）：

======  ==========================================  ==================
参数     含义                                        默认
======  ==========================================  ==================
dt       时刻，``2026-11-01T16:27`` 或 ``2026-11-01 16:27``  必填
lon      经度（真太阳时用）                            120
tz       时区小时数                                  8
gender   ``male`` / ``female``（仅八字大运、紫微小限用）  male
nums     报数起卦（梅花），``7,5``                     无
ju       强制奇门局数 1–9                             无
moving   指定六爻动爻 1–6，``2,5``                     无
yao      手动摇卦六爻值，初爻在前，``6,7,7,8,8,9``       无
         （6 老阴 7 少阳 8 少阴 9 老阳；动爻由 6/9 自动定，
          给值后六爻改用手动起卦，其余七术仍按时刻算）
gua      手动指定六爻本卦名，如 ``山地剥``（配合 moving） 无
true_solar  ``1`` 启用真太阳时                         0
no_eot   ``1`` 真太阳时只做经度差、不修正均时差         0
day_divide  ``zi23`` 晚子归次日 / ``zi00`` 分早晚子时   zi23
year_divide ``lichun`` 立春换年 / ``zheng`` 正月初一换年  lichun
mutagen  四化表 ``quanshu`` / ``tianfu_ke`` / ``tianxiang_ji``  quanshu
doujun   流年斗君 ``B`` / ``A``                          B
qimen    定局法 ``chaibu`` 拆补 / ``zhirun`` 置闰          chaibu
threshold 置闰阈值 1–15（仅 qimen=zhirun 有意义）          9
======  ==========================================  ==================

输入非法时返回 HTTP 400 + ``{"error": "输入错误：…"}``；本服务不吞异常、不静默修正。
口径参数的非法值由 ``wushu.options.Options`` 抛 ``ValueError``，这里原样透传给前端。
"""
from __future__ import annotations

import argparse
import errno
import json
import mimetypes
import os
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WEB_DIR)
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from wushu.options import Options  # noqa: E402
from wushu.unified import Moment, to_json, unified  # noqa: E402

#: 允许直接访问的静态文件（白名单，避免把 serve.py 自身或仓库其他文件暴露出去）
STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/app.js": "app.js",
    "/style.css": "style.css",
    # 吉凶专页：只展示吉凶，与主页面共用 /api/pan
    "/jixiong": "jixiong.html",
    "/jixiong.html": "jixiong.html",
    "/jixiong.js": "jixiong.js",
    "/jixiong.css": "jixiong.css",
    "/README.md": "README.md",
}

#: 静态文件强制不走缓存，改了 CSS/JS 刷新即可见
NO_CACHE = {"index.html", "app.js", "style.css",
            "jixiong.html", "jixiong.js", "jixiong.css"}

_TRUE = {"1", "true", "on", "yes", "y", "t"}


# ------------------------------------------------------------------ 参数解析
def _get(qs: dict, key: str, default: str | None = None) -> str | None:
    vals = qs.get(key)
    if not vals:
        return default
    s = vals[0].strip()
    return s if s else default


def _as_float(qs: dict, key: str, label: str, default: float | None = None) -> float | None:
    raw = _get(qs, key)
    if raw is None:
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{label}格式非法：{raw!r}")


def _as_bool(qs: dict, key: str) -> bool:
    raw = _get(qs, key)
    if raw is None:
        return False
    return raw.lower() in _TRUE


def _as_int_list(qs: dict, key: str, label: str) -> list[int] | None:
    raw = _get(qs, key)
    if raw is None:
        return None
    items = [p for p in re.split(r"[,;\s]+", raw) if p]
    out: list[int] = []
    for p in items:
        try:
            out.append(int(p))
        except ValueError:
            raise ValueError(f"{label}必须是整数，收到：{p!r}")
    return out or None


def build_moment(qs: dict):
    """把 query string 解析成 ``Moment``（所有非法输入都抛 ValueError）。"""
    dt = _get(qs, "dt") or _get(qs, "datetime") or _get(qs, "date")
    if not dt:
        raise ValueError("缺少 dt 参数，例如 dt=2026-11-01T16:27")

    lon = _as_float(qs, "lon", "经度", 120.0)
    tz = _as_float(qs, "tz", "时区", 8.0)
    gender = (_get(qs, "gender", "male") or "male").lower()
    if gender in ("男", "m"):
        gender = "male"
    elif gender in ("女", "f"):
        gender = "female"
    if gender not in ("male", "female"):
        raise ValueError("性别只能是 male / female（或 男 / 女）")

    day_divide = _get(qs, "day_divide", "zi23") or "zi23"
    if day_divide not in ("zi23", "zi00"):
        raise ValueError("day_divide 只能是 zi23 / zi00")
    year_divide = _get(qs, "year_divide", "lichun") or "lichun"
    if year_divide not in ("lichun", "zheng"):
        raise ValueError("year_divide 只能是 lichun / zheng")

    return Moment.parse(
        dt,
        tz=tz,
        lon=lon,
        gender=gender,
        true_solar=_as_bool(qs, "true_solar"),
        apply_eot=not _as_bool(qs, "no_eot"),
        day_divide=day_divide,
        year_divide=year_divide,
    )


def build_options(qs: dict) -> dict:
    """解析排盘选项（报数 / 强制局数 / 指定动爻 / 口径包）。"""
    nums = _as_int_list(qs, "nums", "报数")
    if nums:
        bad = [n for n in nums if n < 1]
        if bad:
            raise ValueError(f"报数必须是正整数，收到：{bad}")

    moving = _as_int_list(qs, "moving", "动爻")
    if moving:
        bad = [n for n in moving if not 1 <= n <= 6]
        if bad:
            raise ValueError(f"动爻只能是 1–6，收到：{bad}")

    ju_raw = _get(qs, "ju")
    ju = None
    if ju_raw is not None:
        try:
            ju = int(ju_raw)
        except ValueError:
            raise ValueError(f"局数格式非法：{ju_raw!r}")
        if not 1 <= ju <= 9:
            raise ValueError(f"局数只能是 1–9，收到：{ju}")

    # 六爻手动摇卦：yao=6,7,7,8,8,9（初爻在前，6 老阴 / 7 少阳 / 8 少阴 / 9 老阳）
    yao = _as_int_list(qs, "yao", "六爻值")
    if yao:
        if len(yao) != 6:
            raise ValueError(f"六爻必须给 6 个值（初爻在前），收到 {len(yao)} 个")
        bad = [v for v in yao if v not in (6, 7, 8, 9)]
        if bad:
            raise ValueError(f"六爻值只能是 6/7/8/9（老阴/少阳/少阴/老阳），收到：{bad}")

    # 六爻手动指定卦名（配合 moving）
    gua = _get(qs, "gua") or None

    return {"nums": nums, "moving": moving, "force_ju": ju,
            "yao": yao, "gua": gua, "options": build_caliber(qs)}


def build_caliber(qs: dict):
    """把 query string 里的口径开关解析成 ``Options``。

    非法值交给 ``Options`` 自己校验，``ValueError`` 原文向上抛（不静默降级）。
    """
    kwargs = {}
    for param, field in (("mutagen", "mutagen_table"), ("doujun", "doujun_scheme"),
                         ("qimen", "qimen_method"), ("shan", "shan"), ("xiang", "xiang")):
        raw = _get(qs, param)
        if raw:
            kwargs[field] = raw

    thr_raw = _get(qs, "threshold")
    if thr_raw:
        try:
            kwargs["zhirun_threshold"] = int(thr_raw)
        except ValueError:
            raise ValueError(f"置闰阈值必须是整数（单位：日），收到：{thr_raw!r}")

    day_divide = _get(qs, "day_divide")
    if day_divide:
        kwargs["day_divide"] = day_divide
    year_divide = _get(qs, "year_divide")
    if year_divide:
        kwargs["year_divide"] = year_divide

    return Options(**kwargs) if kwargs else None


def pan_json(qs: dict) -> bytes:
    """核心：query → JSON bytes。"""
    moment = build_moment(qs)
    opts = build_options(qs)
    result = unified(
        moment,
        nums=opts["nums"],
        moving=opts["moving"],
        force_ju=opts["force_ju"],
        options=opts["options"],
        yao=opts["yao"],
        gua=opts["gua"],
    )
    return to_json(result).encode("utf-8")


# ------------------------------------------------------------------ HTTP 层
class Handler(BaseHTTPRequestHandler):
    server_version = "wushu-unified/1.0"
    protocol_version = "HTTP/1.1"

    # 让日志只打一行、不用反查域名
    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    # ---------------- 响应工具 ----------------
    def _send(self, code: int, body: bytes, ctype: str, cache: bool = False) -> None:
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store" if not cache else "max-age=300")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # 浏览器提前断开：不是错误

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def _text(self, code: int, text: str, ctype: str = "text/plain; charset=utf-8") -> None:
        self._send(code, text.encode("utf-8"), ctype)

    # ---------------- 路由 ----------------
    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/api/pan":
            return self._handle_api(parse_qs(parsed.query, keep_blank_values=True))

        fname = STATIC_FILES.get(path)
        if fname:
            return self._handle_static(fname)

        # 兼容 /pan?… 之类的别名，避免手输网址时 404
        if path.rstrip("/") in ("/api", "/pan"):
            return self._handle_api(parse_qs(parsed.query, keep_blank_values=True))

        self._json(404, {"error": f"未找到：{path}"})

    def _handle_api(self, qs: dict) -> None:
        try:
            body = pan_json(qs)
        except ValueError as exc:
            # 输入类错误：原样把中文错误交给前端（前端直接显示，不再加工）
            return self._json(400, {"error": f"输入错误：{exc}"})
        except Exception as exc:  # noqa: BLE001 - 兜底，避免把 500 变成断连
            traceback.print_exc()
            return self._json(500, {"error": f"内部错误：{exc}"})
        self._send(200, body, "application/json; charset=utf-8")

    def _handle_static(self, fname: str) -> None:
        full = os.path.join(WEB_DIR, fname)
        if not os.path.isfile(full):
            return self._json(404, {"error": f"静态文件缺失：{fname}"})
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "application/javascript"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as fh:
            body = fh.read()
        self._send(200, body, ctype, cache=fname not in NO_CACHE)


# ------------------------------------------------------------------ 启动
class PanServer(ThreadingHTTPServer):
    """在 Windows 上必须关掉 SO_REUSEADDR。

    Windows 的 SO_REUSEADDR 语义与 POSIX 不同：它允许**第二个进程绑同一个端口**，
    于是"端口占用自动顺延"会静默失效（两个服务抢一个端口）。关掉后 bind 会正常
    抛 EADDRINUSE，顺延逻辑才生效。
    """

    daemon_threads = True
    allow_reuse_address = os.name != "nt"


def serve(host: str, port: int, tries: int = 20) -> int:
    httpd = None
    chosen = port
    for candidate in range(port, port + tries):
        try:
            httpd = PanServer((host, candidate), Handler)
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, errno.EACCES, errno.EADDRNOTAVAIL):
                raise
            sys.stderr.write(f"端口 {candidate} 不可用（{exc.strerror}），尝试下一个…\n")
            continue
        chosen = candidate
        break

    if httpd is None:
        sys.stderr.write(f"连续 {tries} 个端口都被占用，放弃。可用 --port 指定其他端口。\n")
        return 2

    base = f"http://{host}:{chosen}"
    print("五术同盘 · 本地服务已启动", flush=True)
    print(f"  页面    {base}/", flush=True)
    print(f"  接口    {base}/api/pan?dt=2026-11-01T16:27&lon=116.4&gender=male", flush=True)
    print("  停止    Ctrl+C", flush=True)
    if chosen != port:
        print(f"  注意    端口 {port} 被占用，已自动顺延到 {chosen}", flush=True)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。", flush=True)
    finally:
        httpd.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    # 输出被重定向到文件/管道时，Windows 默认按 GBK 写，日志里中文会乱码；
    # 真控制台不要动（Python 走 Unicode API，改了反而乱码）。
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream is not None and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - 老环境没有 reconfigure
            pass

    parser = argparse.ArgumentParser(
        prog="serve.py",
        description="五术同盘 Web 服务（Python 标准库，零依赖）",
        epilog="示例：python web/serve.py --port 8765",
    )
    parser.add_argument("--port", type=int, default=8765, help="监听端口，默认 8765；被占用时自动顺延")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    parser.add_argument("--tries", type=int, default=20, help="端口顺延尝试次数，默认 20")
    args = parser.parse_args(argv)

    if not os.path.isdir(SRC):
        sys.stderr.write(f"找不到 {SRC}，请在仓库根目录下运行。\n")
        return 2
    return serve(args.host, args.port, args.tries)


if __name__ == "__main__":
    raise SystemExit(main())
