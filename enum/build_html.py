# -*- coding: utf-8 -*-
"""把枚举结果打成单文件可筛选网页。

- 小空间（≤ 9000 条）整表内嵌，可搜索 / 下拉筛选 / 分页；
- 八字、紫微（51.8 万 / 25.9 万）只内嵌统计与前 200 行样本，全量指向 CSV。
"""

from __future__ import annotations

import csv
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

ORDER = ["bazi", "ziwei", "liuyao", "meihua", "qimen", "liuren", "taiyi", "xuankong", "almanac"]
TITLE = {"bazi": "八字四柱", "ziwei": "紫微斗数", "liuyao": "六爻纳甲", "meihua": "梅花易数",
         "qimen": "奇门遁甲", "liuren": "大六壬", "taiyi": "太乙神数", "xuankong": "玄空飞星",
         "almanac": "黄历日家"}
BIG = {"bazi", "ziwei"}


def load_csv(name: str, limit: int | None = None):
    p = os.path.join(OUT, f"{name}.csv")
    with io.open(p, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        head = next(r)
        rows = []
        for i, row in enumerate(r):
            if limit is not None and i >= limit:
                break
            rows.append(row)
    return head, rows


def build() -> str:
    summary = json.load(io.open(os.path.join(OUT, "summary.json"), encoding="utf-8"))
    data = {}
    for k in ORDER:
        if k in BIG:
            head, rows = load_csv(k, 200)
            data[k] = {"head": head, "rows": rows, "partial": True}
        else:
            head, rows = load_csv(k)
            data[k] = {"head": head, "rows": rows, "partial": False}

    payload = json.dumps({"summary": summary, "data": data}, ensure_ascii=False)
    total = sum(v["实列条数"] for k, v in summary.items()
                if isinstance(v, dict) and "实列条数" in v)

    return HTML_TMPL.replace("__PAYLOAD__", payload).replace("__TOTAL__", f"{total:,}")


HTML_TMPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>八术全组合 · 穷举枚举结果</title>
<style>
:root{
  --bg:#0d1014; --bg2:#141920; --bg3:#1b222b; --line:#252d38;
  --tx:#d8dee7; --tx2:#8e9aab; --tx3:#5d6878;
  --acc:#c9a227; --acc2:#e8c35a; --ok:#4a9e73; --warn:#c26a4a; --blue:#5b8bbf;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tx);
  font:14px/1.65 "Songti SC","Noto Serif CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--blue);text-decoration:none}
header{padding:30px 26px 14px;border-bottom:1px solid var(--line);
  background:linear-gradient(180deg,#141a22,#0d1014)}
h1{margin:0 0 6px;font-size:29px;letter-spacing:.06em;font-weight:600}
h1 em{font-style:normal;color:var(--acc2);font-size:15px;letter-spacing:0;margin-left:10px;
  vertical-align:middle;border:1px solid #3a3320;background:#1e1a10;padding:2px 8px;border-radius:3px}
.sub{color:var(--tx2);font-size:13px;max-width:1100px}
.sub b{color:var(--acc2);font-weight:600}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 0}
.st{background:var(--bg2);border:1px solid var(--line);border-radius:5px;padding:8px 13px;min-width:118px}
.st i{display:block;color:var(--tx3);font-size:11px;font-style:normal;letter-spacing:.08em}
.st b{font-size:18px;color:var(--acc2);font-weight:600;font-variant-numeric:tabular-nums}
nav{display:flex;flex-wrap:wrap;gap:2px;padding:0 20px;background:var(--bg2);
  border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}
nav button{background:none;border:0;border-bottom:2px solid transparent;color:var(--tx2);
  padding:11px 14px;cursor:pointer;font:inherit;font-size:13.5px}
nav button:hover{color:var(--tx)}
nav button.on{color:var(--acc2);border-bottom-color:var(--acc)}
main{padding:22px 26px 60px;max-width:1600px}
.panel{display:none}.panel.on{display:block}
.row{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-start}
.card{background:var(--bg2);border:1px solid var(--line);border-radius:6px;padding:14px 16px}
.card h3{margin:0 0 8px;font-size:14px;color:var(--acc2);letter-spacing:.04em;font-weight:600}
.card p{margin:4px 0;color:var(--tx2);font-size:12.5px}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th,td{padding:5px 8px;border-bottom:1px solid #1e242c;text-align:left;white-space:nowrap}
th{color:var(--tx3);font-weight:500;background:#11161d;position:sticky;top:0;z-index:5;
  border-bottom:1px solid var(--line)}
tbody tr:hover{background:#151b23}
td.wrap{white-space:normal;max-width:460px}
.tools{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px;align-items:center}
input[type=text],select{background:#111720;border:1px solid var(--line);color:var(--tx);
  padding:6px 9px;border-radius:4px;font:inherit;font-size:12.5px;outline:none}
input[type=text]:focus,select:focus{border-color:#3d4b5e}
.tools span.cnt{color:var(--tx3);font-size:12px;margin-left:auto}
.pager{display:flex;gap:6px;align-items:center;margin:12px 0 0;color:var(--tx2);font-size:12.5px}
.pager button{background:#111720;border:1px solid var(--line);color:var(--tx2);
  padding:4px 10px;border-radius:3px;cursor:pointer;font:inherit}
.pager button:disabled{opacity:.35;cursor:default}
.pager b{color:var(--acc2)}
.bars{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:4px 16px}
.bar{display:flex;align-items:center;gap:8px;font-size:12px}
.bar span:first-child{width:64px;color:var(--tx2);text-align:right;flex:none}
.bar .track{flex:1;height:9px;background:#1a2029;border-radius:2px;overflow:hidden}
.bar .fill{height:100%;background:linear-gradient(90deg,#6b5a1e,#c9a227)}
.bar span:last-child{width:56px;color:var(--tx3);text-align:right;font-variant-numeric:tabular-nums}
.note{border-left:2px solid #3a3320;background:#15130d;padding:9px 13px;color:#c9b98a;
  font-size:12.5px;border-radius:0 4px 4px 0;margin:12px 0}
.tag{display:inline-block;padding:1px 6px;border-radius:3px;font-size:11px;
  background:#1d2a22;color:#7fbf9a;border:1px solid #2b3d32}
.tag.w{background:#2a1e18;color:#d08a63;border-color:#3d2a20}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media(max-width:900px){.grid2{grid-template-columns:1fr}}
code{background:#111720;padding:1px 5px;border-radius:3px;font-size:12px;color:#a8b6c8}
.tblwrap{overflow:auto;max-height:66vh;border:1px solid var(--line);border-radius:5px}
</style>
</head>
<body>
<header>
  <h1>八术全组合 <em>穷举枚举 · __TOTAL__ 张盘</em></h1>
  <div class="sub">按 <code>ALGORITHM.md</code> 的确定性规则，把每术的盘面自由参数走一遍笛卡尔积。
  所有盘一律调用 <code>src/wushu</code> 既有实现，未复制任何排盘公式；
  凡靠真实日历才能取到的组合，用 60 年逐时辰扫描验证可达性。</div>
  <div class="stats" id="stats"></div>
</header>
<nav id="nav"></nav>
<main id="main"></main>

<script>
const PAYLOAD = __PAYLOAD__;
const S = PAYLOAD.summary, D = PAYLOAD.data;
const ORDER = ["bazi","ziwei","liuyao","meihua","qimen","liuren","taiyi","xuankong","almanac"];
const TITLE = {bazi:"八字四柱",ziwei:"紫微斗数",liuyao:"六爻纳甲",meihua:"梅花易数",
  qimen:"奇门遁甲",liuren:"大六壬",taiyi:"太乙神数",xuankong:"玄空飞星",almanac:"黄历日家"};
const BIG = new Set(["bazi","ziwei"]);
const fmt = n => (n==null? "—" : Number(n).toLocaleString("zh-CN"));

/* ---------- 顶部统计 ---------- */
(function(){
  let total=0, dedup=0;
  ORDER.forEach(k=>{ if(S[k]){ total+=S[k].实列条数; dedup+=S[k].去重后; }});
  const box=document.getElementById("stats");
  const items=[["穷举盘数",fmt(total)],["去重后",fmt(dedup)],["术数",ORDER.length+" 门"],
    ["枚举方式","参数笛卡尔积"],["校验","逐术去重 + 反算"]];
  items.forEach(([k,v])=>box.insertAdjacentHTML("beforeend",
    `<div class="st"><i>${k}</i><b>${v}</b></div>`));
})();

/* ---------- 导航 ---------- */
const nav=document.getElementById("nav"), main=document.getElementById("main");
function panelHTML(k){
  if(k==="overview") return overviewHTML();
  const s=S[k], d=D[k];
  return `<div class="row" style="margin-bottom:14px">
    <div class="card" style="flex:2 1 460px">
      <h3>空间定义</h3>
      <p>${s.空间定义}</p>
      <p>理论 <b style="color:var(--acc2)">${fmt(s.理论条数)}</b> ·
         实列 <b style="color:var(--acc2)">${fmt(s.实列条数)}</b> ·
         去重 <b style="color:var(--acc2)">${fmt(s.去重后)}</b>
         ${s.日历可达!=null? `· 日历可达 <b style="color:var(--acc2)">${fmt(s.日历可达)}</b>`:""}</p>
      <p>${s.说明||""}</p>
    </div>
    <div class="card" style="flex:1 1 260px">
      <h3>口径与文件</h3>
      <p>数据文件 <code>out/${k}.csv</code>${d.partial? "（本页只嵌前 200 行样本）":""}</p>
      <p>耗时 ${s.耗时秒!=null? s.耗时秒+" s":"—"}</p>
    </div>
  </div>` + barsHTML(s) + tableHTML(k,d);
}
function barsHTML(s){
  if(!s.分布) return "";
  let out='<div class="card" style="margin-bottom:14px"><h3>字段分布</h3><div class="grid2">';
  for(const [name,obj] of Object.entries(s.分布)){
    if(typeof obj!=="object"||obj===null) continue;
    const entries=Object.entries(obj).filter(([k,v])=>typeof v==="number").sort((a,b)=>b[1]-a[1]);
    if(!entries.length) continue;
    const max=Math.max(...entries.map(e=>e[1]));
    out+=`<div><p style="color:var(--acc2);margin:0 0 6px;font-size:12.5px">${name}</p>
      <div class="bars">`;
    entries.slice(0,24).forEach(([k,v])=>{
      out+=`<div class="bar"><span>${k}</span><span class="track">
        <span class="fill" style="width:${(v/max*100).toFixed(1)}%"></span></span>
        <span>${fmt(v)}</span></div>`;
    });
    out+="</div></div>";
  }
  return out+"</div></div>";
}
function tableHTML(k,d){
  const id="t_"+k;
  return `<div class="card"><h3>${TITLE[k]} 盘面${d.partial?"（样本）":""}</h3>
    <div class="tools" id="tools_${k}"></div>
    <div class="tblwrap"><table id="${id}"><thead><tr>${
      d.head.map(h=>`<th>${h}</th>`).join("")}</tr></thead><tbody></tbody></table></div>
    <div class="pager" id="pager_${k}"></div></div>`;
}
function overviewHTML(){
  let rows=ORDER.filter(k=>S[k]).map(k=>{
    const s=S[k];
    return `<tr><td>${TITLE[k]}</td><td class="wrap">${s.空间定义}</td>
      <td>${fmt(s.理论条数)}</td><td>${fmt(s.实列条数)}</td>
      <td>${fmt(s.去重后)}</td><td>${s.日历可达!=null?fmt(s.日历可达):"—"}</td>
      <td>${s.耗时秒!=null?s.耗时秒+"s":"—"}</td></tr>`;
  }).join("");
  const total=ORDER.reduce((a,k)=>a+(S[k]?S[k].实列条数:0),0);
  const q=S.qimen&&S.qimen.坍缩?S.qimen.坍缩["72局→18类"]:null;
  let collapse="";
  if(q){
    collapse=`<div class="card" style="margin-top:14px"><h3>奇门：72 局 → 18 类（盘面坍缩）</h3>
      <p>节气×三元共 72 格，但盘面只由 (遁, 局, 时柱) 决定，同一 (遁,局) 在多个节气重复出现。
      72 格实际映射到 18 个类，总盘数 = 18 × 60 = <b style="color:var(--acc2)">1,080</b>，
      而不是 72 × 60 = 4,320。</p>
      <div class="bars">` + Object.entries(q).map(([k,v])=>
        `<div class="bar"><span>${k}</span><span class="track">
          <span class="fill" style="width:${v/4*100}%"></span></span><span>${v} 格</span></div>`).join("")
      + `</div></div>`;
  }
  return `<div class="card"><h3>空间总表</h3>
    <div class="tblwrap" style="max-height:none"><table><thead><tr>
      <th>术</th><th>自由参数</th><th>理论条数</th><th>实列</th><th>去重</th>
      <th>日历可达</th><th>耗时</th></tr></thead><tbody>${rows}
      <tr style="border-top:2px solid var(--line)"><td><b>合计</b></td><td></td>
      <td></td><td><b style="color:var(--acc2)">${fmt(total)}</b></td><td></td><td></td><td></td></tr>
      </tbody></table></div></div>${collapse}
  <div class="note">日历可达 = 在 60 年甲子周期（1984-03-01 起 21,915 日 × 12 时辰 = 262,980 个时刻）
  里真实出现过的组合数。它小于理论条数的地方，正是"形式空间里有、日历上永远排不出来"的组合。</div>`;
}

/* ---------- 表格：搜索 + 下拉筛选 + 分页 ---------- */
const PAGE=60;
const state={};
function mountTable(k){
  const d=D[k], head=d.head, id="t_"+k;
  const tb=document.querySelector("#"+id+" tbody");
  const tools=document.getElementById("tools_"+k);
  const pager=document.getElementById("pager_"+k);
  if(!tb) return;
  const cols=head.map((h,i)=>[h,i,i===0]);
  const selects={};
  let q="", page=0;
  // 低基数列做下拉
  const idxs=head.map((h,i)=>i).filter(i=>i>0);
  idxs.forEach(i=>{
    const set=new Set(d.rows.map(r=>r[i]));
    if(set.size>1 && set.size<=30){
      const sel=document.createElement("select");
      sel.innerHTML=`<option value="">${head[i]}：全部</option>`+
        [...set].sort().map(v=>`<option>${v}</option>`).join("");
      sel.onchange=()=>{selects[i]=sel.value; page=0; render();};
      tools.appendChild(sel);
    }
  });
  const inp=document.createElement("input");
  inp.type="text"; inp.placeholder="搜索全部字段…"; inp.style.minWidth="230px";
  inp.oninput=()=>{q=inp.value.trim(); page=0; render();};
  tools.insertBefore(inp, tools.firstChild);
  const cnt=document.createElement("span"); cnt.className="cnt"; tools.appendChild(cnt);

  let view=[];
  function render(){
    view=d.rows.filter(r=>{
      for(const [i,v] of Object.entries(selects)) if(v && r[i]!==v) return false;
      if(q){ return r.some(c=>c.includes(q)); }
      return true;
    });
    const pages=Math.max(1,Math.ceil(view.length/PAGE));
    if(page>=pages) page=pages-1;
    const slice=view.slice(page*PAGE,(page+1)*PAGE);
    tb.innerHTML=slice.map(r=>"<tr>"+r.map((c,i)=>
      `<td class="${i>2&&c.length>26?"wrap":""}">${c}</td>`).join("")+"</tr>").join("");
    cnt.textContent=`筛出 ${fmt(view.length)} / ${fmt(d.rows.length)} 条${d.partial?"（样本）":""}`;
    pager.innerHTML=`<button ${page===0?"disabled":""} data-d="-1">← 上页</button>
      <b>${page+1}</b> / ${pages}
      <button ${page>=pages-1?"disabled":""} data-d="1">下页 →</button>`;
    pager.querySelectorAll("button").forEach(b=>b.onclick=()=>{page+=+b.dataset.d;render();});
  }
  render();
}

/* ---------- 装配 ---------- */
const tabs=[["overview","总览"],...ORDER.map(k=>[k,TITLE[k]])];
tabs.forEach(([k,label],i)=>{
  const b=document.createElement("button");
  b.textContent=label; b.dataset.k=k; if(i===0) b.className="on";
  b.onclick=()=>{
    document.querySelectorAll("nav button").forEach(x=>x.classList.remove("on"));
    b.classList.add("on");
    document.querySelectorAll(".panel").forEach(p=>p.classList.remove("on"));
    document.getElementById("p_"+k).classList.add("on");
  };
  nav.appendChild(b);
  const div=document.createElement("div");
  div.className="panel"+(i===0?" on":""); div.id="p_"+k;
  div.innerHTML = k==="overview"? overviewHTML() : panelHTML(k);
  main.appendChild(div);
});
ORDER.forEach(k=>mountTable(k));
/* 支持 #锚点 直达某术页 */
(function(){ const h=location.hash.slice(1);
  if(h){ const b=document.querySelector('nav button[data-k="'+h+'"]');
    if(b) b.click(); } })();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    html = build()
    p = os.path.join(HERE, "全组合浏览器.html")
    io.open(p, "w", encoding="utf-8").write(html)
    print(f"写出 {p}  {len(html)/1024/1024:.1f} MB")
