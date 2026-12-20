/* ============================================================================
   吉凶专页 · 只展示吉凶（大日历 / 宜忌 / 时辰轮 / 日轮 / 12 时辰条 / 八术档位 / 黄历小宫格）
   - 数据全部来自 /api/pan（与主页面同一契约），页面不自造任何字段
   - 不 require 主页面的渲染函数，独立一套
   ========================================================================== */
(function () {
  'use strict';

  var API = (location.protocol === 'file:') ? 'http://127.0.0.1:8765/' : '';
  var ZHI = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥'];
  var GAN = ['甲', '乙', '丙', '丁', '戊', '己', '庚', '辛', '壬', '癸'];
  var SHAN = ['子', '癸', '丑', '艮', '寅', '甲', '卯', '乙', '辰', '巽', '巳', '丙',
    '午', '丁', '未', '坤', '申', '庚', '酉', '辛', '戌', '乾', '亥', '壬'];
  var WEEK = ['日', '一', '二', '三', '四', '五', '六'];
  var TZ = 8;
  var LON = 116.4;

  var S = {
    cur: null,
    sel: null,        // 点选的时辰序号（null = 跟随当前时刻）
    follow: true,
    timer: null,
    dt: '',
    shan: '',
    xiang: '',
    yao: '',          // 手动起卦六爻值（'6,7,7,8,8,9'），空 = 时间法
    gua: '',          // 或直接指定卦名（与本页 UI 无关，仅透传深链）
    debug: false
  };

  /* ------------------------------------------------------------- 小工具 */
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function S_(v, d) {
    if (v == null) return d == null ? '' : d;
    var s = String(v);
    return s === '' ? (d == null ? '' : d) : s;
  }
  function arr(v) { return Array.isArray(v) ? v : []; }
  function obj(v) { return (v && typeof v === 'object' && !Array.isArray(v)) ? v : {}; }
  function dig(o, path, d) {
    var cur = o, i;
    for (i = 0; i < path.length; i++) {
      if (cur == null || typeof cur !== 'object') return d;
      cur = cur[path[i]];
    }
    return cur == null ? d : cur;
  }
  function num(v, d) {
    var n = Number(v);
    return isFinite(n) ? n : (d == null ? 0 : d);
  }

  /* 北京时间（+8）→ 本地 Date 对应字段，避免机器时区干扰 */
  function tzNow() {
    var d = new Date();
    return new Date(d.getTime() + (TZ * 60 + d.getTimezoneOffset()) * 60000);
  }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function fmtDt(d) {
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) +
      'T' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }
  function fmtHM(d) { return pad(d.getHours()) + ':' + pad(d.getMinutes()); }

  /* ------------------------------------------------------------ 圆上坐标 */
  function pt(r, deg) {
    var a = deg * Math.PI / 180;
    return [100 + r * Math.sin(a), 100 - r * Math.cos(a)];
  }
  function f2(v) { return Math.round(v * 100) / 100; }
  function sectorPath(i, r1, r2) {
    var a0 = i * 30 - 15, a1 = i * 30 + 15;
    var p1 = pt(r2, a0), p2 = pt(r2, a1), p3 = pt(r1, a1), p4 = pt(r1, a0);
    return 'M' + f2(p1[0]) + ',' + f2(p1[1]) +
      'A' + r2 + ',' + r2 + ' 0 0 1 ' + f2(p2[0]) + ',' + f2(p2[1]) +
      'L' + f2(p3[0]) + ',' + f2(p3[1]) +
      'A' + r1 + ',' + r1 + ' 0 0 0 ' + f2(p4[0]) + ',' + f2(p4[1]) + 'Z';
  }

  /* ============================================================ 轮盘：时辰 */
  function hourList(al) {
    var hs = arr(dig(al, ['吉时'], []));
    var out = [], i;
    if (hs.length === 12) {
      for (i = 0; i < 12; i++) {
        var o = obj(hs[i]);
        out.push({
          zhi: S_(o['时辰'], ZHI[i]),
          gz: S_(o['干支'], ''),
          shen: S_(o['神'], ''),
          ji: S_(o['吉凶'], '') === '吉'
        });
      }
      return out;
    }
    for (i = 0; i < 12; i++) out.push({ zhi: ZHI[i], gz: '', shen: '', ji: null });
    return out;
  }

  function buildHourWheel(list, curIdx) {
    var svg = $('jx-hsvg');
    var g = [], i, s;
    g.push('<circle cx="100" cy="100" r="90" fill="none" stroke="#1e242e" stroke-width=".6"/>');
    g.push('<circle cx="100" cy="100" r="44" fill="none" stroke="#2a3240" stroke-width=".8"/>');
    for (i = 0; i < 12; i++) {
      s = list[i] || {};
      var fill = s.ji === true ? 'rgba(79,174,116,.16)'
        : s.ji === false ? 'rgba(207,122,112,.14)' : 'rgba(120,132,148,.10)';
      var stroke = (i === curIdx) ? '#c8a45c' : '#1b212b';
      g.push('<path d="' + sectorPath(i, 46, 88) + '" fill="' + fill +
        '" stroke="' + stroke + '" stroke-width="' + (i === curIdx ? 1.4 : .8) + '"/>');
    }
    /* 刻度 */
    for (i = 0; i < 72; i++) {
      var r1 = 90, r2 = (i % 6 === 0) ? 95 : 92.6;
      var p1 = pt(r1, i * 5), p2 = pt(r2, i * 5);
      g.push('<line x1="' + f2(p1[0]) + '" y1="' + f2(p1[1]) + '" x2="' + f2(p2[0]) +
        '" y2="' + f2(p2[1]) + '" stroke="' + (i % 6 === 0 ? '#2a3240' : '#1b212b') +
        '" stroke-width="' + (i % 6 === 0 ? 1 : .7) + '"/>');
    }
    g.push('<g class="jx-ptr" id="jx-hptr" transform="rotate(0 100 100)">' +
      '<line x1="100" y1="100" x2="100" y2="58" stroke="#c8a45c" stroke-width="2.2" stroke-linecap="round"/>' +
      '<circle cx="100" cy="58" r="2.6" fill="#c8a45c"/></g>');
    svg.innerHTML = g.join('');

    /* 环上文字：地支 + 吉/凶 一字（HTML 层，字号不随 viewBox 缩放） */
    var lab = [], lb;
    for (i = 0; i < 12; i++) {
      s = list[i] || {};
      var lx = 50 + 33.5 * Math.sin(i * 30 * Math.PI / 180);
      var ly = 50 - 33.5 * Math.cos(i * 30 * Math.PI / 180);
      var cls = 'jx-lab' + (s.ji === true ? ' is-ji' : s.ji === false ? ' is-xiong' : '') +
        (i === curIdx ? ' is-cur' : '');
      var mark = s.ji === true ? '吉' : s.ji === false ? '凶' : '·';
      lb = '<div class="' + cls + '" style="left:' + f2(lx) + '%;top:' + f2(ly) + '%"' +
        ' title="' + esc(s.zhi + '时 ' + (s.gz || '') + ' ' + (s.shen || '') + ' ' + (s.ji === true ? '吉' : s.ji === false ? '凶' : '')) + '">' +
        '<b>' + esc(s.zhi) + '</b><em>' + mark + '</em></div>';
      lab.push(lb);
    }
    $('jx-hlabels').innerHTML = lab.join('');
  }

  /* ============================================================ 轮盘：日 */
  function buildDayWheel(dayGan, dayZhi, markIdx60) {
    var svg = $('jx-dsvg');
    var g = [], i, p1, p2, p3, p4;
    /* 60 刻度环 */
    for (i = 0; i < 60; i++) {
      var big = (i % 5 === 0);
      p1 = pt(big ? 90 : 92.4, i * 6);
      p2 = pt(96, i * 6);
      g.push('<line x1="' + f2(p1[0]) + '" y1="' + f2(p1[1]) + '" x2="' + f2(p2[0]) +
        '" y2="' + f2(p2[1]) + '" stroke="' + (big ? '#2a3240' : '#1b212b') +
        '" stroke-width="' + (big ? 1 : .6) + '"/>');
    }
    /* 12 支环 与 10 干环 */
    g.push('<circle cx="100" cy="100" r="84" fill="none" stroke="#1e242e" stroke-width=".8"/>');
    g.push('<circle cx="100" cy="100" r="62" fill="none" stroke="#1e242e" stroke-width=".8"/>');
    for (i = 0; i < 12; i++) {
      p1 = pt(84, i * 30 + 15); p2 = pt(78, i * 30 + 15);
      g.push('<line x1="' + f2(p1[0]) + '" y1="' + f2(p1[1]) + '" x2="' + f2(p2[0]) +
        '" y2="' + f2(p2[1]) + '" stroke="#1b212b" stroke-width=".7"/>');
    }
    /* 内环圆盘 */
    g.push('<circle cx="100" cy="100" r="46" fill="#0c1016" stroke="#2a3240" stroke-width=".8"/>');
    /* 指针：支（长）+ 干（短）+ 今日 60 位标记 */
    var zAng = Math.max(0, ZHI.indexOf(dayZhi)) * 30;
    var gAng = Math.max(0, GAN.indexOf(dayGan)) * 36;
    g.push('<g class="jx-ptr"><line x1="100" y1="100" x2="100" y2="17" stroke="#c8a45c" ' +
      'stroke-width="1.8" stroke-linecap="round" transform="rotate(' + zAng + ' 100 100)"/>' +
      '<circle cx="100" cy="17" r="2.4" fill="#c8a45c"/></g>');
    g.push('<g class="jx-ptr"><line x1="100" y1="100" x2="100" y2="39" stroke="#8b97a6" ' +
      'stroke-width="1.4" stroke-linecap="round" transform="rotate(' + gAng + ' 100 100)"/>' +
      '<circle cx="100" cy="39" r="2" fill="#8b97a6"/></g>');
    if (markIdx60 >= 0) {
      p3 = pt(93, markIdx60 * 6);
      g.push('<circle cx="' + f2(p3[0]) + '" cy="' + f2(p3[1]) + '" r="2.6" fill="#c8a45c" fill-opacity=".9"/>');
    }
    svg.innerHTML = g.join('');

    /* 文字层：外 12 支 + 内 10 干 */
    var lab = [], i2, lx, ly;
    for (i2 = 0; i2 < 12; i2++) {
      lx = 50 + 37.5 * Math.sin(i2 * 30 * Math.PI / 180);
      ly = 50 - 37.5 * Math.cos(i2 * 30 * Math.PI / 180);
      lab.push('<div class="jx-lab jx-dlab' + (ZHI[i2] === dayZhi ? ' is-day' : '') +
        '" style="left:' + f2(lx) + '%;top:' + f2(ly) + '%">' + esc(ZHI[i2]) + '</div>');
    }
    for (i2 = 0; i2 < 10; i2++) {
      lx = 50 + 28.5 * Math.sin(i2 * 36 * Math.PI / 180);
      ly = 50 - 28.5 * Math.cos(i2 * 36 * Math.PI / 180);
      lab.push('<div class="jx-lab jx-dlab' + (GAN[i2] === dayGan ? ' is-day' : '') +
        '" style="left:' + f2(lx) + '%;top:' + f2(ly) + '%">' + esc(GAN[i2]) + '</div>');
    }
    $('jx-dlabels').innerHTML = lab.join('');
  }


  /* 时辰条：窄屏可横滑时，右侧 24px 渐变提示「还有内容」；滑到底自动隐藏 */
  function syncHourScroll() {
    var box = $('jx-hours');
    var wrap = $('jx-hourswrap');
    if (!box || !wrap) return;
    var more = box.scrollWidth - box.clientWidth;
    wrap.classList.toggle('is-more-r', more > 2 && (box.scrollLeft + box.clientWidth) < (box.scrollWidth - 4));
  }
  /* ============================================================ 12 时辰条 */
  function renderHourBar(list, curIdx, selIdx) {
    var h = [], i;
    for (i = 0; i < 12; i++) {
      var s = list[i] || {};
      var cls = 'jx-hcell' + (s.ji === true ? ' is-ji' : s.ji === false ? ' is-xiong' : '') +
        (i === (selIdx == null ? curIdx : selIdx) ? ' is-cur' : '');
      h.push('<button type="button" class="' + cls + '" data-i="' + i + '" title="' +
        esc(s.zhi + '时 ' + (s.gz || '') + ' ' + (s.shen || '')) + '">' +
        '<b>' + esc(s.zhi) + '</b><i>' + (s.ji === true ? '吉' : s.ji === false ? '凶' : '·') + '</i></button>');
    }
    $('jx-hours').innerHTML = h.join('');
    var box = $('jx-hours');
    syncHourScroll();
    var sel = box.querySelector('.jx-hcell.is-cur');
    if (sel && sel.scrollIntoView) {
      try { sel.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (e) {}
    }
  }

  /* ============================================================ 八术吉凶 */
  function pct(v) {
    var a = Math.abs(num(v));
    return Math.max(1.5, Math.min(50, a / 2));
  }

  function renderArts(interp) {
    var list = arr(obj(interp)['各术']);
    var h = [], i, j;
    if (!list.length) {
      $('jx-arts').innerHTML = '<div class="jx-pending">解读数据未接入（内核未返回 `解读`）</div>';
      $('jx-sum').innerHTML = '';
      return;
    }
    for (i = 0; i < list.length; i++) {
      var a = obj(list[i]);
      var grade = S_(a['档位'], '无评估');
      var val = num(a['分值'], 0);
      var items = arr(a['条目']);
      var cls = 'jx-badge g-' + grade;
      var bar = val > 0
        ? '<i class="pos" style="width:' + pct(val) + '%"></i>'
        : val < 0 ? '<i class="neg" style="width:' + pct(val) + '%"></i>'
          : '<i class="zero"></i>';
      h.push('<div class="jx-art">' +
        '<div class="jx-art-name">' + esc(S_(a['术'], '-')) + '<em>' + esc(S_(a['权重合计'], '') === '' ? '' : '权重合计 ' + S_(a['权重合计'])) + '</em></div>' +
        '<span class="' + cls + '">' + esc(grade) + '</span>' +
        '<div class="jx-bar" title="分值 ' + esc(String(val)) + '（-100…100，0 为平）">' + bar + '</div>' +
        '<div class="jx-val">' + (grade === '无评估' ? '—' : (val > 0 ? '+' : '') + val) + '</div>');
      if (items.length) {
        var ii = [];
        for (j = 0; j < items.length; j++) {
          var it = obj(items[j]);
          ii.push('<div class="jx-item"><s class="g-' + esc(S_(it['吉凶'], '平')) + '">' +
            (S_(it['吉凶']) === '吉' ? '＋' : S_(it['吉凶']) === '凶' ? '－' : '·') + '</s>' +
            '<span><span class="k">' + esc(S_(it['项'], '')) + '</span> ' + esc(S_(it['值'], '')) + '</span>' +
            '<span>' + esc(String(it['权重'] == null ? '' : it['权重'])) + '</span></div>');
        }
        var src = arr(a['依据']);
        h.push('<details class="jx-more"><summary>评估依据 ' + items.length + ' 条</summary>' +
          '<div class="jx-items">' + ii.join('') + '</div>' +
          (src.length ? '<div class="jx-src">' + esc(src.join('；')) + '</div>' : '') +
          '</details>');
      } else {
        h.push('<details class="jx-more"><summary>评估依据 0 条</summary>' +
          '<div class="jx-src">' + esc(S_(a['说明'], '该术本次未给出可复算条目')) + '</div></details>');
      }
      h.push('</div>');
    }
    $('jx-arts').innerHTML = h.join('');

    /* 汇总：众数 + 分布 + 一致性（并列聚合，不加权） */
    var sum = obj(obj(interp)['汇总']);
    var dist = obj(sum['分布']);
    var dh = [], k;
    for (k in dist) if (Object.prototype.hasOwnProperty.call(dist, k)) {
      dh.push('<span>' + esc(k) + ' ' + esc(String(dist[k])) + '</span>');
    }
    var cons = obj(sum['一致性']);
    var same = arr(cons['同向']), diff = arr(cons['分歧']);
    $('jx-sum').innerHTML =
      '<div class="jx-sum-line">汇总档位 <b>' + esc(S_(sum['档位'], '—')) + '</b>' +
      '<small style="display:inline;font-size:10.5px;color:var(--dim2)"> · 八术并列，不是加权投票；不提供「综合吉凶总分」</small></div>' +
      (dh.length ? '<div class="jx-sum-dist">' + dh.join('') + '</div>' : '') +
      '<small>' + esc(S_(sum['说明'], '')) + '</small>' +
      '<small>同向：' + esc(same.length ? same.join(' / ') : '—') +
      '　分歧：' + esc(diff.length ? diff.join(' / ') : '无') + '</small>';
  }

  /* ============================================================ 黄历小宫格 */
  function renderCells(al) {
    if (!al || !obj(al)['日期']) {
      $('jx-cells').innerHTML = '';
      return;
    }
    var a = obj(al);
    var cs = S_(a['冲煞'] && a['冲煞']['冲'], '');
    var sha = S_(a['冲煞'] && a['冲煞']['煞方'], '');
    var xiu = obj(a['二十八宿']);
    var zs = obj(a['值神']);
    var jc = obj(a['建除']);
    var pz = obj(a['彭祖百忌']);
    var jishen = arr(a['吉神']);
    var xiong = arr(a['凶煞']);
    var moon = obj(a['月建']);
    var cells = [];

    var chongzhi = S_(a['冲煞'] && a['冲煞']['冲支'], '');
    cells.push(['冲煞', '<b>冲' + esc(cs || '—') + (chongzhi ? '（' + esc(chongzhi) + '）' : '') + '</b>' +
      (sha ? ' <span class="sm">煞' + esc(sha) + '</span>' : '')]);
    cells.push(['二十八宿', '<b>' + esc(S_(xiu['宿'], '—')) + '</b> <span class="sm">' +
      esc(S_(xiu['五行'], '')) + (S_(xiu['吉凶'], '') ? ' · ' : '') +
      '<span class="' + (S_(xiu['吉凶']) === '吉' ? 'ok' : 'bad') + '">' + esc(S_(xiu['吉凶'], '')) + '</span></span>']);
    cells.push(['值神', '<b>' + esc(S_(zs['神'], '—')) + '</b> <span class="sm">' +
      (S_(zs['吉凶'], '') ? '<span class="' + (S_(zs['吉凶']) === '吉' ? 'ok' : 'bad') + '">' + esc(S_(zs['吉凶'])) + '</span>' : '') +
      '</span>']);
    cells.push(['建除', '<b>' + esc(S_(jc['神'], '—')) + '</b> <span class="sm">' +
      (S_(jc['吉凶'], '') ? '<span class="' + (S_(jc['吉凶']) === '吉' ? 'ok' : 'bad') + '">' + esc(S_(jc['吉凶'])) + '</span>' : '') +
      '</span>']);
    cells.push(['干支 · 月建', '<b>' + esc(S_(a['日干支'], '—')) + '日</b> <span class="sm">' +
      esc(S_(moon['支'], '')) + '月' + (S_(moon['节气'], '') ? ' · ' + esc(S_(moon['节气'])) : '') + '</span>']);
    cells.push(['彭祖百忌', '<span class="sm">' + esc(S_(pz['干'], '')) + '<br>' + esc(S_(pz['支'], '')) + '</span>']);
    if (jishen.length) cells.push(['吉神', '<span class="sm">' + esc(jishen.join('、')) + '</span>']);
    if (xiong.length) cells.push(['凶煞', '<span class="sm">' + esc(xiong.join('、')) + '</span>']);

    var h = [], i;
    for (i = 0; i < cells.length; i++) {
      h.push('<div class="jx-cell"><h3>' + esc(cells[i][0]) + '</h3><p>' + cells[i][1] + '</p></div>');
    }
    $('jx-cells').innerHTML = h.join('');
  }

  /* ============================================================ 顶部与日历 */

  /* 黄历.农历 形如「农历二〇二六年九月二十三日（丙午年）」：
     去掉前缀与括号里的年（下一行干支已有），日里 二十/三十 缩成 廿/卅 */
  function lunarLine(raw) {
    var s = String(raw || '').replace(/^农历/, '').replace(/[（(][^）)]*[）)]\s*$/, '').trim();
    var m = /^(.*?)年(.*?)月(.*?)日$/.exec(s);
    var year = '', mon = '', day = '';
    if (m) { year = m[1]; mon = m[2]; day = m[3]; }
    else { return '<span class="ly-m">' + esc(s || '—') + '</span>'; }
    if (mon === '正' || mon === '一') mon = '正';
    day = day.replace(/^二十/, '廿').replace(/^三十/, '卅');
    return '<small class="ly-y">农历 ' + esc(year) + '年</small>' +
      '<span class="ly-m">' + esc(mon) + '月' + esc(day) + '</span>';
  }
  function renderTop(d) {
    var dt = obj(d)['输入'];
    var m = /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/.exec(String(dt || S.dt));
    var y, mo, da, hh, mi;
    if (m) { y = +m[1]; mo = +m[2]; da = +m[3]; hh = +m[4]; mi = +m[5]; }
    else { var t = tzNow(); y = t.getFullYear(); mo = t.getMonth() + 1; da = t.getDate(); hh = t.getHours(); mi = t.getMinutes(); }

    var wd = new Date(y, mo - 1, da).getDay();
    $('jx-date').textContent = y + '年' + mo + '月' + da + '日 星期' + WEEK[wd];
    $('jx-now').textContent = pad(hh) + ':' + pad(mi);
    $('jx-day').textContent = String(da);
    $('jx-lunar').innerHTML = lunarLine(S_(dig(d, ['黄历', '农历'], '')));
    var p = dig(d, ['内核', '四柱'], {});
    $('jx-gz').textContent = S_(p['年柱'], '') + '年 ' + S_(p['月柱'], '') + '月 ' + S_(p['日柱'], '') + '日';
    var chong = S_(dig(d, ['黄历', '冲煞', '冲'], ''));
    var chongz = S_(dig(d, ['黄历', '冲煞', '冲支'], ''));
    var sha = S_(dig(d, ['黄历', '冲煞', '煞方'], ''));
    $('jx-sub').textContent = S_(dig(d, ['内核', '节气'], '')) +
      (chong ? ' · 冲' + chong + (chongz ? '（' + chongz + '）' : '') + (sha ? ' 煞' + sha : '') : '');
    var mv = $('jx-manual');
    if (mv) {
      var man = S_(dig(d, ['五术', '六爻', '起卦方式'], ''), '') === '手动';
      mv.hidden = !man;
      mv.title = man
        ? ('六爻为手动起卦（' + S_(dig(d, ['五术', '六爻', '起卦'], ''), '') + '），其余七术仍按起卦时间；交叉校验「起卦口径」显示差异属正常')
        : '';
    }
    $('jx-disc').textContent = S_(d['免责'], '传统断语，非预测；不做疾病/寿命/法律/投资/婚配必然性判断。') +
      '（宜忌来自黄历规则，与其它 App 不一致是正常的）';
    return { hh: hh, mi: mi, y: y, mo: mo, da: da };
  }

  function renderYJ(al) {
    var yi = arr(obj(al)['宜']), ji = arr(obj(al)['忌']);
    var i, h;
    h = [];
    for (i = 0; i < yi.length; i++) h.push('<span class="jx-tag">' + esc(yi[i]) + '</span>');
    $('jx-yi').innerHTML = h.length ? h.join('') : '<span class="jx-pending">黄历未接入</span>';
    h = [];
    for (i = 0; i < ji.length; i++) h.push('<span class="jx-tag">' + esc(ji[i]) + '</span>');
    $('jx-ji').innerHTML = h.length ? h.join('') : '<span class="jx-pending">黄历未接入</span>';
  }

  /* ============================================================ 轮盘联动 */
  function hourAngle(idx, hh, mi) {
    var t = (((hh - 23) % 24) + 24) % 24 * 60 + mi;
    var frac = (t % 120) / 120;
    return idx * 30 + (frac - 0.5) * 30;
  }

  function paintWheels(d, clock) {
    var al = obj(d['黄历']);
    var list = hourList(al);
    var curIdx = num(dig(d, ['内核', '时支索引'], 0), 0) % 12;
    var showIdx = (S.sel == null) ? curIdx : S.sel;
    buildHourWheel(list, showIdx);
    var ptr = $('jx-hptr');
    var ang = (S.sel == null) ? hourAngle(curIdx, clock.hh, clock.mi) : S.sel * 30;
    if (ptr) ptr.setAttribute('transform', 'rotate(' + f2(ang) + ' 100 100)');

    /* 盘心三行 */
    var p = dig(d, ['内核', '四柱'], {});
    var s = list[showIdx] || {};
    var hub = $('jx-hub');
    if (S.sel == null) {
      hub.innerHTML = '<div class="l1">现在 ' + esc(S_(p['时柱'], '')) + '时</div>' +
        '<div class="l2">' + esc(s.zhi) + '时' + (s.shen ? ' · ' + esc(s.shen) : '') +
        (s.ji === true ? '（吉）' : s.ji === false ? '（凶）' : '') + '</div>' +
        '<div class="l3">现在 ' + pad(clock.hh) + ':' + pad(clock.mi) + '</div>';
      $('jx-hsel').textContent = '';
    } else {
      hub.innerHTML = '<div class="l1">' + esc(s.zhi) + '时</div>' +
        '<div class="l2">' + esc(s.gz || '') + (s.shen ? ' · ' + esc(s.shen) : '') +
        (s.ji === true ? '（吉）' : s.ji === false ? '（凶）' : '') + '</div>' +
        '<div class="l3">点「现在」回到当前</div>';
      $('jx-hsel').textContent = '· 查看 ' + s.zhi + '时';
    }
    $('jx-hcap').textContent = '子时中心在 12 点方向，指针随分钟连续转动';

    renderHourBar(list, curIdx, S.sel);

    /* 日轮 */
    var dg = S_(p['日柱'], '').slice(0, 1);
    var dz = S_(p['日柱'], '').slice(1, 2);
    var gi = GAN.indexOf(dg), zi = ZHI.indexOf(dz);
    var idx60 = -1, n;
    for (n = 0; n < 60; n++) if (n % 10 === gi && n % 12 === zi) { idx60 = n; break; }
    buildDayWheel(dg || '甲', dz || '子', idx60);
    var xiu = obj(al['二十八宿']);
    $('jx-dhub').innerHTML = '<div class="l1">今日 ' + esc(S_(p['日柱'], '—')) + '日</div>' +
      '<div class="l3">' + esc(S_(xiu['宿'], '')) +
      (S_(xiu['吉凶'], '') ? ' · ' + esc(S_(xiu['吉凶'])) : '') + '</div>';

    /* 23 点后换日提醒（只在 ≥23:00 或显式带参时显示） */
    var note = $('jx-dnote');
    var show = clock.hh >= 23 || /day_divide=/.test(location.search);
    if (show) {
      var cal = dig(d, ['口径', '换日口径'], 'zi23');
      note.textContent = '23:00 后按次日日柱（换日口径 ' + cal + '；?day_divide=zi00 可改）';
      note.hidden = false;
    } else {
      note.hidden = true;
    }
  }

  /* ============================================================ 数据加载 */
  function qs() {
    var q = ['dt=' + encodeURIComponent(S.dt), 'lon=' + LON, 'gender=male', 'tz=' + TZ];
    if (S.shan) q.push('shan=' + encodeURIComponent(S.shan));
    if (S.xiang) q.push('xiang=' + encodeURIComponent(S.xiang));
    if (S.yao) q.push('yao=' + encodeURIComponent(S.yao));
    if (S.gua) q.push('gua=' + encodeURIComponent(S.gua));
    return q.join('&');
  }

  function showErr(msg) {
    $('jx-err').hidden = false;
    $('jx-errt').textContent = msg;
  }
  function hideErr() { $('jx-err').hidden = true; }

  function load() {
    var url = API + 'api/pan?' + qs();
    return fetch(url, { headers: { 'Accept': 'application/json' } })
      .then(function (r) {
        return r.text().then(function (t) {
          var j = null;
          try { j = JSON.parse(t); } catch (e) { /* 非 JSON */ }
          if (!r.ok) {
            var m = (j && j.error) ? String(j.error) : (t || ('HTTP ' + r.status));
            throw new Error(m);
          }
          if (!j) throw new Error('返回内容不是 JSON');
          return j;
        });
      })
      .then(function (j) {
        hideErr();
        S.cur = j;
        document.body.classList.remove('jx-empty');
        var clock = renderTop(j);
        CLOCK = clock;
        renderYJ(obj(j['黄历']));
        paintWheels(j, clock);
        renderArts(j['解读']);
        renderCells(obj(j['黄历']));
        audit();
      })
      .catch(function (e) {
        document.body.classList.add('jx-empty');
        showErr(String(e && e.message ? e.message : e));
      });
  }

  /* ------------------------------------------------------------ 布局体检 */
  function audit() {
    if (!S.debug) return;
    var old = document.getElementById('jx-audit');
    if (old) old.parentNode.removeChild(old);
    var box = document.createElement('div');
    box.id = 'jx-audit';
    box.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:99;padding:6px 9px;' +
      'border:1px solid #c8a45c;border-radius:5px;background:#0f131a;color:#dfe6ef;' +
      'font:10.5px/1.5 monospace;white-space:pre;pointer-events:none;opacity:.95';
    var doc = document.documentElement;
    var overY = Math.max(0, doc.scrollHeight - doc.clientHeight);
    var overX = Math.max(0, doc.scrollWidth - doc.clientWidth);
    var j = S.cur || {};
    var al = obj(j['黄历']);
    box.textContent = '数据 ' + (Object.keys(j).length) + ' 键 · 宜 ' + arr(al['宜']).length +
      ' · 忌 ' + arr(al['忌']).length + ' · 吉时 ' + arr(al['吉时']).length +
      ' · 各术 ' + arr(obj(j['解读'])['各术']).length + '\n' +
      '视口 ' + doc.clientWidth + '×' + doc.clientHeight + '\n' +
      '横向溢出 ' + overX + (overX > 0 ? ' ✗' : ' ok') + '\n' +
      '首屏外高度 ' + overY + '（纵向滚动属正常）';
    document.body.appendChild(box);
  }

  /* ------------------------------------------------------------ 交互 */
  function bind() {
    $('jx-nowbtn').addEventListener('click', function () {
      S.sel = null;
      S.follow = true;
      S.dt = fmtDt(tzNow());
      load();
      schedule();
    });

    var hb = $('jx-hours');
    if (hb && !hb.__scrollBound) {
      hb.__scrollBound = true;
      hb.addEventListener('scroll', syncHourScroll, { passive: true });
      window.addEventListener('resize', syncHourScroll);
    }
    $('jx-hours').addEventListener('click', function (ev) {
      var t = ev.target;
      while (t && t !== this && !t.getAttribute('data-i')) t = t.parentNode;
      if (!t || t === this) return;
      var i = parseInt(t.getAttribute('data-i'), 10);
      S.sel = (S.sel === i) ? null : i;
      paintWheels(S.cur || {}, lastClock());
      audit();
    });

    /* 点轮盘扇区：按点击角度换算到时辰 */
    $('jx-hhit').addEventListener('click', function (ev) {
      var r = this.getBoundingClientRect();
      var x = ev.clientX - r.left - r.width / 2;
      var y = ev.clientY - r.top - r.height / 2;
      var deg = Math.atan2(x, -y) * 180 / Math.PI;
      if (deg < 0) deg += 360;
      var i = Math.round(deg / 30) % 12;
      S.sel = (S.sel === i) ? null : i;
      paintWheels(S.cur || {}, lastClock());
      audit();
    });

    $('jx-shan').addEventListener('change', function () { S.shan = this.value; load(); });
    $('jx-xiang').addEventListener('change', function () { S.xiang = this.value; load(); });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'n' || e.key === 'N') { $('jx-nowbtn').click(); }
      if (e.key === 'Escape') { S.sel = null; paintWheels(S.cur || {}, lastClock()); }
    });
  }

  var CLOCK = null;
  function lastClock() { return CLOCK || { hh: 0, mi: 0 }; }

  function schedule() {
    if (S.timer) clearInterval(S.timer);
    S.timer = setInterval(function () {
      if (!S.follow) return;
      if (S.sel != null) return;
      S.dt = fmtDt(tzNow());
      load();
    }, 60000);
  }

  /* ------------------------------------------------------------ 初始化 */
  function init() {
    var q = {};
    location.search.replace(/^\?/, '').split('&').forEach(function (kv) {
      if (!kv) return;
      var i = kv.indexOf('=');
      q[decodeURIComponent(kv.slice(0, i))] = decodeURIComponent(kv.slice(i + 1));
    });
    S.debug = q['debug'] === '1';
    S.shan = q['shan'] || '';
    S.xiang = q['xiang'] || '';
    S.yao = q['yao'] || '';
    S.gua = q['gua'] || '';
    if (/[?&]motion=0/.test(location.search)) document.body.classList.add('no-motion');
    /* ?view=午：直接查看某个时辰（演示/自检用，等价于点 12 时辰条那一格） */
    if (q['view']) {
      var vi = ZHI.indexOf(q['view']);
      if (vi >= 0) S.sel = vi;
    }
    if (q['dt']) {
      S.dt = q['dt'];
      S.follow = false;
    } else {
      S.dt = fmtDt(tzNow());
      S.follow = true;
    }

    /* 坐山 / 朝向 下拉 */
    var opts = ['<option value="">不提供</option>'];
    var i;
    for (i = 0; i < SHAN.length; i++) opts.push('<option value="' + SHAN[i] + '">' + SHAN[i] + '山</option>');
    $('jx-shan').innerHTML = opts.join('');
    $('jx-shan').value = S.shan;
    var opts2 = ['<option value="">自动（对宫）</option>'];
    for (i = 0; i < SHAN.length; i++) opts2.push('<option value="' + SHAN[i] + '">' + SHAN[i] + '向</option>');
    $('jx-xiang').innerHTML = opts2.join('');
    $('jx-xiang').value = S.xiang;

    bind();

    load();
    schedule();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
