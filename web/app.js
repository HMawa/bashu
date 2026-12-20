/* ==========================================================================
   五术同盘 · 前端渲染
   数据源：GET /api/pan?…（serve.py）  ·  离线回退：window.__SAMPLE__（sample.js）
   约定：所有字段一律防御式取值，任何一个术缺字段只影响它自己那一格，不整页崩。
   ========================================================================== */
(function () {
  'use strict';

  /* ---------------------------------------------------------------- 工具 */
  var $ = function (id) { return document.getElementById(id); };

  var ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ESC[c]; }); }

  // S：值为空时给默认占位
  function S(v, d) {
    if (v === undefined || v === null || v === '') return d === undefined ? '—' : d;
    return String(v);
  }
  function N(v) { var n = Number(v); return isFinite(n) ? n : 0; }
  // dig：安全深层取值 dig(o,'五术','八字')
  function dig(o) {
    var cur = o;
    for (var i = 1; i < arguments.length; i++) {
      if (cur == null || typeof cur !== 'object') return undefined;
      cur = cur[arguments[i]];
    }
    return cur;
  }
  function arr(v) { return Array.isArray(v) ? v : []; }
  function obj(v) { return (v && typeof v === 'object' && !Array.isArray(v)) ? v : {}; }
  function join(v, sep) {
    return arr(v).filter(function (x) { return x !== null && x !== undefined && x !== ''; }).join(sep || ' ');
  }

  var WX = ['木', '火', '土', '金', '水'];
  var WX_VAR = { '木': '--mu', '火': '--huo', '土': '--tu', '金': '--jin', '水': '--shui' };
  var WX_CLS = { '木': 'wx-木', '火': 'wx-火', '土': 'wx-土', '金': 'wx-金', '水': 'wx-水' };
  var GAN_WX = { '甲': '木', '乙': '木', '丙': '火', '丁': '火', '戊': '土', '己': '土', '庚': '金', '辛': '金', '壬': '水', '癸': '水' };
  var ZHI_WX = { '子': '水', '丑': '土', '寅': '木', '卯': '木', '辰': '土', '巳': '火', '午': '火', '未': '土', '申': '金', '酉': '金', '戌': '土', '亥': '水' };

  // 干支：两字分别上五行色（只返回内联 span，不带外壳，便于嵌进任意格子）
  function gz(s) {
    var t = S(s, '');
    if (!t || t === '—') return '—';
    if (t.length < 2) return esc(t);
    var g = t.charAt(0), z = t.charAt(1);
    var cg = WX_CLS[GAN_WX[g]] || '';
    var cz = WX_CLS[ZHI_WX[z]] || '';
    return '<span class="' + cg + '">' + esc(g) + '</span><span class="' + cz + '">' + esc(z) + '</span>';
  }
  function wxTag(w) {
    if (!w || WX.indexOf(w) < 0) return '';
    return '<span class="tag tag-wx ' + WX_CLS[w] + '">' + esc(w) + '</span>';
  }

  /* ---------------------------------------------------------------- 状态 */
  var SAMPLE = null;
  var CURRENT = null;

  // 手动起卦：六爻值数组（初爻在前，6/7/8/9），null = 走时间起卦。
  // 只影响六爻一术；梅花永远按起卦时间推，所以交叉校验会显示「起卦口径 · 差异」。
  var MANUAL = null;
  // URL 里原样的 yao 串：合法就转成 MANUAL；不合法也原样带给后端，让后端给 400 原文
  var MANUAL_RAW = '';

  // 六十四卦名：键 = 上卦 + 下卦（如 '乾巽' = 天风姤），仅用于面板本地预览
  var GUA64_NAME = {
    '乾乾':'乾为天', '乾兑':'天泽履', '乾离':'天火同人', '乾震':'天雷无妄', '乾巽':'天风姤', '乾坎':'天水讼', '乾艮':'天山遁', '乾坤':'天地否',
    '兑乾':'泽天夬', '兑兑':'兑为泽', '兑离':'泽火革', '兑震':'泽雷随', '兑巽':'泽风大过', '兑坎':'泽水困', '兑艮':'泽山咸', '兑坤':'泽地萃',
    '离乾':'火天大有', '离兑':'火泽睽', '离离':'离为火', '离震':'火雷噬嗑', '离巽':'火风鼎', '离坎':'火水未济', '离艮':'火山旅', '离坤':'火地晋',
    '震乾':'雷天大壮', '震兑':'雷泽归妹', '震离':'雷火丰', '震震':'震为雷', '震巽':'雷风恒', '震坎':'雷水解', '震艮':'雷山小过', '震坤':'雷地豫',
    '巽乾':'风天小畜', '巽兑':'风泽中孚', '巽离':'风火家人', '巽震':'风雷益', '巽巽':'巽为风', '巽坎':'风水涣', '巽艮':'风山渐', '巽坤':'风地观',
    '坎乾':'水天需', '坎兑':'水泽节', '坎离':'水火既济', '坎震':'水雷屯', '坎巽':'水风井', '坎坎':'坎为水', '坎艮':'水山蹇', '坎坤':'水地比',
    '艮乾':'山天大畜', '艮兑':'山泽损', '艮离':'山火贲', '艮震':'山雷颐', '艮巽':'山风蛊', '艮坎':'山水蒙', '艮艮':'艮为山', '艮坤':'山地剥',
    '坤乾':'地天泰', '坤兑':'地泽临', '坤离':'地火明夷', '坤震':'地雷复', '坤巽':'地风升', '坤坎':'地水师', '坤艮':'地山谦', '坤坤':'坤为地'
  };
  var TRI_NAME = { '111': '乾', '110': '兑', '101': '离', '100': '震', '011': '巽', '010': '坎', '001': '艮', '000': '坤' };
  var TRI_BITS = { '乾': '111', '兑': '110', '离': '101', '震': '100', '巽': '011', '坎': '010', '艮': '001', '坤': '000' };

  // 单文件离线版：build_single.py 注入 window.__PRESETS__ = [{id,t,hash,data}]
  // 有它 + 连不上 /api/pan 时才进「离线预置」态；服务版这两个量都是 null。
  var PRESETS = window.__PRESETS__ || null;
  var OFFLINE = false;
  var presetIdx = 0;

  function setSource(text, ok) {
    var el = $('src-tag');
    if (!el) return;
    el.textContent = text;
    el.style.color = ok === false ? '#d4827a' : '';
  }

  function showBar(kind, tag, text) {
    var bar = $('errbar');
    if (!bar) return;
    bar.hidden = false;
    bar.classList.toggle('is-info', kind === 'info');
    $('errbar-tag').textContent = tag;
    $('errbar-text').textContent = text;
  }
  function hideBar() { var bar = $('errbar'); if (bar) bar.hidden = true; }

  /* ---------------------------------------------------------------- 取数 */
  // 深链：?dt=&lon=&gender=&nums=&ju=&true_solar=1&mutagen=&doujun=&qimen=&threshold=&day_divide=&year_divide=
  // 预填表单，方便分享当前盘（口径参数一起带，否则同一个 URL 排不出同一张盘）
  var CALIBER_IDS = ['f-mutagen', 'f-doujun', 'f-qimen', 'f-daydivide', 'f-yeardivide', 'f-shan', 'f-xiang'];

  function applyQuery() {
    var q;
    try { q = new URLSearchParams(location.search || ''); } catch (e) { return; }
    var map = {
      dt: 'f-dt', lon: 'f-lon', gender: 'f-gender', nums: 'f-nums', ju: 'f-ju',
      mutagen: 'f-mutagen', doujun: 'f-doujun', qimen: 'f-qimen',
      day_divide: 'f-daydivide', year_divide: 'f-yeardivide', threshold: 'f-threshold',
      shan: 'f-shan', xiang: 'f-xiang'
    };
    Object.keys(map).forEach(function (k) {
      var v = q.get(k);
      var el = $(map[k]);
      if (v !== null && v !== '' && el) el.value = v;
    });
    if (q.get('true_solar') === '1' && $('f-truesolar')) $('f-truesolar').checked = true;
    syncThreshold();
  }

  function formQuery() {
    var dt = ($('f-dt').value || '').trim();
    var lon = ($('f-lon').value || '').trim();
    var gender = $('f-gender').value;
    var nums = ($('f-nums').value || '').trim();
    var ju = ($('f-ju').value || '').trim();
    var ts = $('f-truesolar').checked;
    var q = [];
    if (dt) q.push('dt=' + encodeURIComponent(dt));
    if (lon) q.push('lon=' + encodeURIComponent(lon));
    if (gender) q.push('gender=' + encodeURIComponent(gender));
    if (nums) q.push('nums=' + encodeURIComponent(nums));
    if (ju) q.push('ju=' + encodeURIComponent(ju));
    if (ts) q.push('true_solar=1');
    // 口径：只在偏离默认值时带上，URL 保持短；阈值只在置闰法时才有意义
    var mutagen = $('f-mutagen') ? $('f-mutagen').value : '';
    var doujun = $('f-doujun') ? $('f-doujun').value : '';
    var qimen = $('f-qimen') ? $('f-qimen').value : '';
    var daydiv = $('f-daydivide') ? $('f-daydivide').value : '';
    var yeardiv = $('f-yeardivide') ? $('f-yeardivide').value : '';
    var thr = $('f-threshold') ? ($('f-threshold').value || '').trim() : '';
    if (mutagen && mutagen !== 'quanshu') q.push('mutagen=' + encodeURIComponent(mutagen));
    if (doujun && doujun !== 'B') q.push('doujun=' + encodeURIComponent(doujun));
    if (qimen && qimen !== 'chaibu') q.push('qimen=' + encodeURIComponent(qimen));
    if (qimen === 'zhirun' && thr) q.push('threshold=' + encodeURIComponent(thr));
    if (daydiv && daydiv !== 'zi23') q.push('day_divide=' + encodeURIComponent(daydiv));
    if (yeardiv && yeardiv !== 'lichun') q.push('year_divide=' + encodeURIComponent(yeardiv));
    // 坐向：玄空飞星专用，留空 = 不提供（URL 不写）
    var shan = $('f-shan') ? $('f-shan').value : '';
    var xiang = $('f-xiang') ? $('f-xiang').value : '';
    if (shan) q.push('shan=' + encodeURIComponent(shan));
    if (xiang) q.push('xiang=' + encodeURIComponent(xiang));
    // 手动起卦：只有六爻用，初爻在前，如 yao=6,7,7,8,8,9
    if (MANUAL_RAW) q.push('yao=' + encodeURIComponent(MANUAL_RAW));
    else if (MANUAL && MANUAL.length === 6) q.push('yao=' + MANUAL.join(','));
    return q.join('&');
  }

  // 阈值只在「置闰法」下可编辑
  function syncThreshold() {
    var qimen = $('f-qimen');
    var thr = $('f-threshold');
    if (!qimen || !thr) return;
    var on = qimen.value === 'zhirun';
    thr.disabled = !on;
    thr.title = on ? '置闰阈值（单位：日），取值 1–15，默认 9'
      : '阈值只在置闰法下有意义';
  }

  // 把当前表单镜到地址栏（file:// 下 replaceState 可能抛异常，忽略即可）
  function syncUrl() {
    try { history.replaceState(null, '', '?' + formQuery()); } catch (e) { /* file:// 或旧浏览器 */ }
  }

  /* -------------------------------------------------- 单文件离线预置（新） */
  // 判据：window.__PRESETS__ 存在（build_single.py 注入）且 /api/pan 不可达 → 离线预置态。
  // 离线态下时间/口径控件全部禁用，只允许在预置之间切换；绝不假装能算任意时刻。
  function presetCount() { return PRESETS && PRESETS.length ? PRESETS.length : 0; }

  function presetFromHash() {
    var h = (location.hash || INIT_HASH || '').replace(/^#/, '');
    if (!h || !presetCount()) return 0;
    for (var i = 0; i < PRESETS.length; i++) if (PRESETS[i].hash === h) return i;
    var t = '';
    h.split('&').forEach(function (kv) {
      var a = kv.split('=');
      if (a[0] === 't') t = decodeURIComponent(a[1] || '');
    });
    if (t) {
      for (var k = 0; k < PRESETS.length; k++) {
        if (String(PRESETS[k].t).slice(0, 16) === t.slice(0, 16)) return k;
      }
    }
    return 0;
  }

  function setInputsEnabled(on) {
    ['f-dt', 'f-lon', 'f-gender', 'f-nums', 'f-ju', 'f-truesolar', 'f-go'].forEach(function (id) {
      var el = $(id);
      if (el) el.disabled = !on;
    });
    CALIBER_IDS.concat(['f-threshold']).forEach(function (id) {
      var el = $(id);
      if (el) el.disabled = !on;
    });
    if (on) syncThreshold();
  }

  function showPreset(i, quiet) {
    var n = presetCount();
    if (!n) return;
    i = Math.max(0, Math.min(n - 1, i));
    presetIdx = i;
    var p = PRESETS[i];
    CURRENT = p.data;
    paint(p.data);
    var sel = $('f-preset');
    if (sel) sel.value = String(i);
    var echo = $('preset-echo');
    if (echo) echo.textContent = (i + 1) + ' / ' + n + ' · ' + p.id;
    if ($('f-dt')) $('f-dt').value = String(p.t || '').slice(0, 16);
    setSource('单文件 · 内置时刻 ' + (i + 1) + '/' + n, false);
    if (!quiet) {
      try { history.replaceState(null, '', '#' + p.hash); } catch (e) { location.hash = p.hash; }
    }
  }

  function enterOffline() {
    if (!presetCount()) return false;
    OFFLINE = true;
    document.body.classList.add('is-offline');
    setInputsEnabled(false);
    var sel = $('f-preset');
    if (sel && !sel.options.length) {
      sel.innerHTML = PRESETS.map(function (p, i) {
        return '<option value="' + i + '">' + esc(p.id) + '</option>';
      }).join('');
    }
    var bar = $('preset-bar');
    if (bar) bar.hidden = false;
    showBar('info', '单文件离线', '单文件离线模式：仅可浏览内置时刻，任意时刻需 python web/serve.py');
    // 提示条改成浮层 toast：单文件版本来就多一排「预置时刻」，不能让提示条再占一行的版面
    var eb = $('errbar');
    if (eb) eb.classList.add('float');
    showPreset(presetFromHash());
    return true;
  }

  function getSample() {
    if (SAMPLE) return Promise.resolve(SAMPLE);
    return fetch('sample.json', { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('sample.json HTTP ' + r.status); return r.json(); })
      .then(function (j) { SAMPLE = j; return j; })
      .catch(function () {
        if (window.__SAMPLE__) { SAMPLE = window.__SAMPLE__; return SAMPLE; }
        throw new Error('拿不到离线样本 sample.json / sample.js');
      });
  }

  function load(forceSample) {
    if (OFFLINE) { showPreset(presetIdx); return; }   // 离线预置态：不发任何网络请求
    hideBar();
    setSource('加载中…');
    var finish = function (data, srcText, ok) {
      CURRENT = data;
      paint(data);
      setSource(srcText, ok);
      if (ok) syncUrl();  // 实时排盘时把口径一起镜到地址栏
    };

    if (forceSample) {
      getSample().then(function (d) { finish(d, '离线样本（sample.json）', false); })
        .catch(function (e) { setSource('无数据', false); showBar('error', '错误', e.message); });
      return;
    }

    fetch(API_BASE + 'api/pan?' + formQuery(), { cache: 'no-store' })
      .then(function (r) {
        return r.json().catch(function () { return { error: 'HTTP ' + r.status + '（响应不是 JSON）' }; })
          .then(function (j) {
            if (!r.ok) {
              var msg = (j && j.error) || ('HTTP ' + r.status);
              var m = new Error(msg);
              // 只有后端明说「输入错误：…」才算输入非法；静态托管下的 404/非 JSON
              // 一律按「服务端不可用」处理，否则单文件版放在静态站上会误报输入错误
              m.inputError = /^输入错误/.test(String(msg));
              throw m;
            }
            return j;
          });
      })
      .then(function (j) { finish(j, '/api/pan 实时排盘', true); })
      .catch(function (e) {
        if (e && e.inputError) {
          // 输入非法：显示后端原文，不回退样本（否则用户以为排出来了）
          setSource(CURRENT ? '上次结果（本次输入有误）' : '输入错误', false);
          showBar('error', '输入错误', e.message.replace(/^输入错误：/, ''));
          return;
        }
        // 服务端不可用 / file:// 直开：单文件版先进离线预置态，否则回退内置样本
        if (enterOffline()) return;
        getSample().then(function (d) {
          finish(d, '离线样本（服务端不可用）', false);
          showBar('info', '提示', '未连上服务端（' + (e && e.message ? e.message : '网络错误') + '），已回退内置离线样本。');
        }).catch(function (e2) {
          setSource('无数据', false);
          showBar('error', '错误', e2.message);
        });
      });
  }

  /* ---------------------------------------------------------------- 总装 */
  function paint(d) {
    renderCore(d);
    renderCaliber(d);
    guarded('bazi', function () { renderBazi(d); });
    guarded('meihua', function () { renderMeihua(d); });
    guarded('liuyao', function () { renderLiuyao(d); });
    guarded('ziwei', function () { renderZiwei(d); });
    guarded('qimen', function () { renderQimen(d); });
    guarded('liuren', function () { renderLiuRen(d); });
    guarded('taiyi', function () { renderTaiyi(d); });
    guarded('xuankong', function () { renderXuankong(d); });
    guarded('checks', function () { renderChecks(d); });
    guarded('resonance', function () { renderResonance(d); });
    guarded('wuxing', function () { renderWuxing(d); });
    guarded('timeline', function () { renderTimeline(d); });
    try { playIntro(); playUpdate(); } catch (e) {}
    layoutAudit();
  }

  // 单卡片渲染失败只影响自己，不整页白屏、不抛到 console
  function guarded(name, fn) {
    var body = $(name + '-body');
    try {
      fn();
    } catch (err) {
      if (body) body.innerHTML = '<div class="placeholder">渲染失败：' + esc(err && err.message ? err.message : err) + '</div>';
    }
  }

  /* ---------------------------------------------------------------- 内核摘要 */
  function renderCore(d) {
    var c = obj(d['内核']);
    var box = $('core-chips');
    var out = [];
    function chip(k, v, hl) {
      if (v === undefined || v === null || v === '' || v === '—') return;
      out.push('<span class="chip' + (hl ? ' chip-hl' : '') + '"><b>' + esc(k) + '</b>' + esc(v) + '</span>');
    }
    chip('北京时间', c['公历']);
    chip('农历', c['农历']);
    chip('节气', c['节气']);
    chip('生肖', c['生肖']);
    var p = obj(c['四柱']);
    var pillars = [p['年柱'], p['月柱'], p['日柱'], p['时柱']].filter(Boolean).join(' ');
    chip('四柱', pillars, true);
    chip('日旬空', join(c['日旬空']));
    chip('时旬空', join(c['时旬空']));
    if (c['闰月']) chip('闰月', '是');
    if (c['早晚子时']) chip('子时', '早子时');
    if (c['均时差(分)'] !== undefined) chip('均时差', N(c['均时差(分)']).toFixed(2) + ' 分');
    if (c['太阳黄经'] !== undefined) chip('太阳黄经', N(c['太阳黄经']).toFixed(2) + '°');
    if (c['效用时刻']) chip('起卦时刻', c['效用时刻']);
    box.innerHTML = out.length ? out.join('') : '<span class="chip chip-dim">内核数据缺失</span>';
    if (c['公历']) document.title = '五术同盘 · ' + c['公历'] + ' ' + (pillars || '');
  }

  /* ---------------------------------------------------------------- 口径回显 */
  // 只用顶层 `口径` 段回显生效口径；四化表说明/斗君说明/奇门定局说明这些长文本
  // 一律进 title（悬停可见），不占布局高度。
  function renderCaliber(d) {
    var cal = obj(d['口径']);
    var el = $('caliber-echo');
    if (!el) return;
    if (!Object.keys(cal).length) {
      el.textContent = '口径段缺失（内核未返回）';
      el.title = '';
      return;
    }
    var parts = [];
    var tips = [];
    function add(label, value, note) {
      if (value === undefined || value === null || value === '') return;
      parts.push('<b>' + esc(label) + '</b> ' + esc(value));
      if (note) tips.push(label + '：' + note);
    }
    add('四化', S(cal['四化表'], ''), S(cal['四化表说明'], ''));
    var cover = obj(cal['四化覆盖']);
    if (Object.keys(cover).length) tips.push('四化覆盖：' + JSON.stringify(cover));
    add('斗君', S(cal['斗君方案'], ''), S(cal['斗君说明'], ''));
    add('定局', S(cal['奇门定局'], ''), S(cal['奇门定局说明'], ''));
    if (cal['置闰阈值日'] !== undefined && cal['置闰阈值日'] !== null) {
      add('阈值', S(cal['置闰阈值日']) + ' 日', '置闰原点 JDN ' + S(cal['置闰原点JDN']));
    }
    add('换日', S(cal['换日口径'], ''));
    add('换年', S(cal['换年口径'], ''));
    el.innerHTML = parts.length ? parts.join(' · ') : '—';
    el.title = tips.join('\n');
  }

  /* ---------------------------------------------------------------- 八字 */
  function renderBazi(d) {
    var bz = obj(dig(d, '五术', '八字'));
    var sub = [];
    if (bz['日主']) sub.push('日主 ' + S(bz['日主']) + (bz['日主五行'] ? '(' + bz['日主五行'] + ')' : ''));
    if (bz['月令']) sub.push('月令 ' + S(bz['月令']) + (bz['月令五行'] ? '(' + bz['月令五行'] + ')' : ''));
    if (bz['大运'] && bz['大运']['方向']) sub.push('大运 ' + S(bz['大运']['方向']));
    $('bazi-sub').textContent = sub.join(' · ') || '—';

    var order = ['年柱', '月柱', '日柱', '时柱'];
    var pil = obj(bz['四柱']);
    var shishen = obj(bz['天干十神']);
    var cang = obj(bz['藏干']);
    var cangS = obj(bz['藏干十神']);
    var nayin = obj(bz['纳音']);
    var cs = obj(bz['十二长生']);
    var ganKeys = ['年干', '月干', '日干', '时干'];
    var zhiKeys = ['年支', '月支', '日支', '时支'];

    if (!order.some(function (k) { return pil[k]; })) {
      $('bazi-body').innerHTML = '<div class="placeholder">无八字数据</div>';
      return;
    }

    var h = '<div class="pillar-table">';
    h += '<div class="ph"></div>' + order.map(function (k) { return '<div class="ph">' + k + '</div>'; }).join('');
    h += '<div class="pl">十神</div>' + order.map(function (k, i) {
      return '<div class="pv pv-sub">' + esc(S(shishen[ganKeys[i]])) + '</div>';
    }).join('');
    h += '<div class="pl">干支</div>' + order.map(function (k, i) {
      return '<div class="pv pv-gz' + (i === 2 ? ' pv-day' : '') + '">' + gz(pil[k]) + '</div>';
    }).join('');
    h += '<div class="pl">藏干</div>' + order.map(function (k, i) {
      var cg = arr(cang[(i + 1) + '柱']);
      var cs2 = arr(cangS[(i + 1) + '柱']);
      var tip = cg.map(function (x, j) { return x + (cs2[j] ? '·' + cs2[j] : ''); }).join(' ');
      return '<div class="pv pv-sub" title="' + esc(tip) + '">' + esc(cg.length ? cg.join('') : '—') + '</div>';
    }).join('');
    h += '<div class="pl">纳音</div>' + order.map(function (k) {
      return '<div class="pv pv-sub">' + esc(S(nayin[k])) + '</div>';
    }).join('');
    h += '<div class="pl">长生</div>' + order.map(function (k, i) {
      return '<div class="pv pv-sub">' + esc(S(cs[zhiKeys[i]])) + '</div>';
    }).join('');
    h += '</div>';

    // 旺衰（月令口径）
    var ws = obj(bz['旺衰']);
    if (Object.keys(ws).length) {
      h += '<div class="sec-title">月令旺衰</div><div class="ly-mini">';
      WX.forEach(function (w) {
        h += '<span class="tag ' + (WX_CLS[w] || '') + '">' + esc(w) + ' ' + esc(S(ws[w])) + '</span>';
      });
      h += '</div>';
    }

    // 大运
    var dy = obj(bz['大运']);
    var steps = arr(dy['大运']);
    if (steps.length) {
      h += '<div class="sec-title">大运 · ' + esc(S(dy['方向'], '')) +
        (dy['起运虚岁'] !== undefined ? ' 起运虚岁 ' + esc(S(dy['起运虚岁'])) : '') +
        (dy['起运年'] !== undefined ? '（' + esc(S(dy['起运年'])) + ' 年）' : '') +
        (dy['距节天数'] !== undefined ? ' 距节 ' + N(dy['距节天数']).toFixed(2) + ' 天' : '') +
        '</div><div class="dayun">';
      steps.forEach(function (s, i) {
        var rg = arr(s['起止虚岁']);
        var mark = i === 0 ? ' is-cur' : '';
        h += '<div class="dy' + mark + '" title="第 ' + esc(S(s['序'])) + ' 步">' +
          '<b>' + gz(s['干支']) + '</b>' +
          esc(rg.length === 2 ? rg[0] + '–' + rg[1] : '—') + ' 岁</div>';
      });
      h += '</div>';
    }

    if (bz['说明']) {
      h += '<div class="card-note">' + esc(S(bz['说明'])) + '</div>';
    }

    $('bazi-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 梅花 */
  function yaoStack(bits, dongPos, scale) {
    // bits: 自下而上（初爻在前）；渲染时自上而下
    var ok = arr(bits).length === 6;
    if (!ok) return '<div class="placeholder">无卦象</div>';
    var h = '<div class="yao-stack">';
    for (var i = 5; i >= 0; i--) {
      var yang = N(bits[i]) === 1;
      var dong = dongPos && N(dongPos) === i + 1;
      var barStyle = scale ? ' style="height:' + scale + 'px"' : '';
      h += '<div class="yao-row ' + (yang ? 'yang' : 'yin') + (dong ? ' dong' : '') + '">' +
        '<span class="mark">' + (dong ? '●' : '') + '</span>' +
        (yang
          ? '<span class="bar"' + barStyle + '></span>'
          : '<span class="bar"' + barStyle + '></span><span class="bar"' + barStyle + '></span>') +
        '</div>';
    }
    return h + '</div>';
  }

  function renderMeihua(d) {
    var mh = obj(dig(d, '五术', '梅花'));
    $('meihua-sub').textContent = [S(mh['卦名'], ''), mh['动爻'] !== undefined ? '动爻 ' + S(mh['动爻']) : '',
      mh['体用关系'] ? '体用 ' + mh['体用关系'] : ''].filter(Boolean).join(' · ') || '—';

    if (!mh['卦名'] && !mh['上卦']) {
      $('meihua-body').innerHTML = '<div class="placeholder">无梅花数据</div>';
      return;
    }

    var h = '';
    h += '<div class="mh-hero">' + yaoStack(mh['卦象六爻'], mh['动爻'], 4) +
      '<div style="min-width:0">' +
      '<div class="mh-name">' + esc(S(mh['卦名'])) + '</div>' +
      '<div class="kv-inline" style="margin-top:2px">' +
      '<i>上</i>' + esc(S(mh['上卦'])) + '<i>下</i>' + esc(S(mh['下卦'])) +
      (mh['动爻'] !== undefined ? '<i>动</i>' + esc(S(mh['动爻'])) + ' 爻' : '') +
      '</div></div></div>';

    h += '<div class="sec-title">体用</div><div class="kv">' +
      '<dt>体卦</dt><dd>' + esc(S(mh['体卦'])) + ' ' + wxTag(mh['体五行']) + '</dd>' +
      '<dt>用卦</dt><dd>' + esc(S(mh['用卦'])) + ' ' + wxTag(mh['用五行']) + '</dd>' +
      '<dt>关系</dt><dd>' + esc(S(mh['体用关系'])) + '</dd>' +
      '</div>';

    h += '<div class="sec-title">卦变</div><div class="kv">' +
      '<dt>互卦</dt><dd>' + esc(S(mh['互卦'])) + (arr(mh['互卦上下']).length === 2 ? '（' + esc(join(mh['互卦上下'], '/')) + '）' : '') + '</dd>' +
      '<dt>变卦</dt><dd>' + esc(S(mh['变卦'])) + '</dd>' +
      '<dt>错卦</dt><dd>' + esc(S(mh['错卦'])) + '</dd>' +
      '<dt>综卦</dt><dd>' + esc(S(mh['综卦'])) + '</dd>' +
      '</div>';

    // 评分/应期/起卦依据：次要口径，折起来省竖排空间
    var sc = obj(mh['评分']);
    var yq = arr(mh['应期候选']);
    var foldH = '';
    if (Object.keys(sc).length) {
      foldH += '<div class="fold-item"><b>评分口径</b> ';
      Object.keys(sc).forEach(function (k) {
        foldH += '<span class="tag">' + esc(k) + ' ' + esc(S(sc[k])) + '</span> ';
      });
      if (mh['体用净分'] !== undefined) foldH += '<span class="tag tag-dong">净分 ' + N(mh['体用净分']).toFixed(2) + '</span>';
      foldH += '</div>';
    }
    if (yq.length) {
      foldH += '<div class="fold-item"><b>应期候选</b><br>';
      yq.forEach(function (x) {
        foldH += '<span class="tag" title="' + esc(S(x['依据'])) + '">' + esc(S(x['法'])) + ' ' + esc(S(x['值'])) + '</span> ';
      });
      foldH += '</div>';
    }
    if (mh['起卦依据']) foldH += '<div class="fold-item fold-note"><b>起卦依据</b> ' + esc(mh['起卦依据']) + '</div>';
    if (foldH) {
      h += '<details class="fold"><summary>口径 · 评分 / 应期 / 起卦依据</summary>' + foldH + '</details>';
    }
    $('meihua-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 六爻 */
  function renderLiuyao(d) {
    var ly = obj(dig(d, '五术', '六爻'));
    var bian = obj(ly['变卦']);
    var manual = S(ly['起卦方式'], '') === '手动';
    var bianName = S(bian['卦名'], '');
    $('liuyao-sub').textContent = [
      S(ly['本卦'], ''), ly['宫'] ? '（' + ly['宫'] + '）' : '',
      ly['世爻'] !== undefined ? '世' + S(ly['世爻']) + ' 应' + S(ly['应爻']) : '',
      bianName ? '变 ' + bianName : (manual ? '无动爻（静卦）' : '')
    ].filter(Boolean).join(' ') || '—';

    var mode = $('liuyao-mode');
    if (mode) mode.hidden = !manual;

    var lines = arr(ly['六爻']);
    if (!lines.length) {
      $('liuyao-body').innerHTML = '<div class="placeholder">无六爻数据</div>';
      return;
    }

    var h = '<div class="ly-mini" style="margin-bottom:6px">';
    function tag(k, v, cls, tip) {
      if (v === undefined || v === null || v === '') return;
      h += '<span class="tag ' + (cls || '') + '"' + (tip ? ' title="' + esc(tip) + '"' : '') +
        '><b>' + esc(k) + '</b> ' + esc(v) + '</span>';
    }
    if (ly['起卦']) {
      tag('起卦', S(ly['起卦']), manual ? 'tag-caliber' : '',
        manual ? '手动起卦只作用于六爻；梅花仍按起卦时间推，所以交叉校验里「起卦口径」会显示差异（不是故障）' : '');
    }
    tag('月建', ly['月建'], 'tag-wx');
    tag('日辰', ly['日辰'], 'tag-wx');
    tag('旬空', join(ly['旬空']), 'tag-kong');
    tag('互卦', ly['互卦']);
    if (bianName) tag('变卦', bianName);
    if (manual && !bianName) tag('变卦', '无动爻（静卦）');
    if (ly['宫内序'] !== undefined) tag('宫内序', S(ly['宫内序']));
    if (ly['六神起']) tag('六神', ly['六神起']);
    h += '</div>';

    // 伏神按位索引
    var fu = {};
    arr(ly['伏神']).forEach(function (f) {
      var p = N(obj(f)['位']);
      if (p) fu[p] = f;
    });

    var bianNa = arr(bian['纳甲']);

    h += '<div class="ly-table"><div class="ly-head">' +
      '<div>六神</div><div>伏神</div><div>本卦（纳甲·六亲）</div><div>世应</div><div>爻</div><div>变爻</div>' +
      '</div>';

    // 六爻自上而下：位 6 → 1
    var sorted = lines.slice().sort(function (a, b) { return N(obj(b)['位']) - N(obj(a)['位']); });
    sorted.forEach(function (y0) {
      var y = obj(y0);
      var pos = N(y['位']);
      var isShi = pos === N(ly['世爻']);
      var isYing = pos === N(ly['应爻']);
      var dong = !!y['动'];
      var cls = 'ly-row' + (dong ? ' is-dong' : '') + (isShi ? ' is-shi' : '');
        var lyZhi = String(S(y['干支'], '')).slice(1, 2);

      var mini = '';
      if (y['旬空']) mini += '<span class="tag tag-kong">空</span>';
      if (dong) mini += '<span class="tag tag-dong">动</span>';
      if (y['旺衰']) mini += '<span class="tag">' + esc(S(y['旺衰'])) + '</span>';
      if (y['日辰生克']) mini += '<span class="tag">' + esc(S(y['日辰生克'])) + '</span>';

      var fuCell = '';
      if (fu[pos]) {
        var f = obj(fu[pos]);
        fuCell = '<span class="ly-fu" title="伏神 ' + esc(S(f['干支'])) + ' ' + esc(S(f['六亲'])) +
          '（飞神 ' + esc(S(f['飞神'])) + ' ' + esc(S(f['飞神六亲'])) + '）">伏 <b>' + gz(f['干支']) + '</b><br>' + esc(S(f['六亲'])) + '</span>';
      }

      var bianCell = '—';
      if (dong && bianNa[pos - 1]) {
        bianCell = '<span class="ly-bian"><b>' + gz(bianNa[pos - 1]) + '</b></span>';
      }

      var yaoBit = S(y['爻']) === '阳' ? 1 : 0;

      h += '<div class="' + cls + '" data-zhi="' + esc(lyZhi) + '">' +
        '<div class="ly-shen">' + esc(S(y['六神'])) + '</div>' +
        '<div>' + fuCell + '</div>' +
        '<div class="ly-main">' +
        '<span class="ly-gz">' + gz(y['干支']) + '</span>' +
        '<span class="ly-qin q-' + esc(S(y['六亲'])) + '">' + esc(S(y['六亲'])) + '</span>' +
        wxTag(y['五行']) +
        '<div class="ly-mini">' + mini + '</div>' +
        '</div>' +
        '<div class="ly-sy' + (isYing ? ' ying' : '') + '">' + (isShi ? '世' : (isYing ? '应' : '')) + '</div>' +
        '<div class="ly-yao ' + (yaoBit ? 'yang' : 'yin') + '">' +
          (yaoBit ? '<span class="bar"></span>'
                  : '<span class="bar"></span><span class="bar"></span>') + '</div>' +
        '<div>' + bianCell + '</div>' +
        '</div>';
    });
    h += '</div>';

    if (ly['说明']) {
      var lySub = $('liuyao-sub');
      if (lySub) lySub.title = String(ly['说明']);
      h += '<div class="ly-note" title="' + esc(String(ly['说明'])) + '">' + esc(String(ly['说明'])) + '</div>';
    }
    $('liuyao-body').innerHTML = h;
  }

  /* ------------------------------------------------- 手动起卦面板（六爻） */
  // 值域：6 老阴 / 7 少阳 / 8 少阴 / 9 老阳（初爻在前）。动爻 = 6 或 9。
  var YAO_LABEL = { 6: '老阴', 7: '少阳', 8: '少阴', 9: '老阳' };

  function yaoBit(v) { return (v === 7 || v === 9) ? 1 : 0; }
  function yaoDong(v) { return v === 6 || v === 9; }

  // bits：初→上 6 位；下卦 = bits[0..2]，上卦 = bits[3..5]（与 core.bits_of 一致）
  function guaNameOf(bits) {
    var lo = TRI_NAME[String(bits[0]) + String(bits[1]) + String(bits[2])];
    var up = TRI_NAME[String(bits[3]) + String(bits[4]) + String(bits[5])];
    if (!lo || !up) return '';
    return GUA64_NAME[up + lo] || '';
  }

  function manualVals() {
    if (MANUAL && MANUAL.length === 6) return MANUAL.slice();
    // 没有手动值时，用当前盘的阴阳推出默认（阳→7 少阳，阴→8 少阴）
    var ly0 = obj(dig(obj(CURRENT), '五术', '六爻'));
    var lines = arr(ly0['六爻']);
    var v = [7, 7, 7, 7, 7, 7];
    lines.forEach(function (y0) {
      var y = obj(y0);
      var p = N(y['位']);
      if (p >= 1 && p <= 6) v[p - 1] = S(y['爻']) === '阴' ? 8 : 7;
    });
    return v;
  }

  function panelOpen() {
    var p = $('liuyao-panel');
    return !!(p && !p.hidden);
  }

  function openPanel() {
    var p = $('liuyao-panel');
    if (!p) return;
    MANUAL = MANUAL && MANUAL.length === 6 ? MANUAL : manualVals();
    renderPanel();
    p.hidden = false;
    document.body.classList.add('ly-panel-open');
    var card = $('card-liuyao');
    if (card) card.classList.add('ly-panel-open');
    var btn = $('f-manual-open');
    if (btn) btn.classList.add('is-on');
  }

  function closePanel() {
    var p = $('liuyao-panel');
    if (p) p.hidden = true;
    document.body.classList.remove('ly-panel-open');
    var card = $('card-liuyao');
    if (card) card.classList.remove('ly-panel-open');
    var btn = $('f-manual-open');
    if (btn) btn.classList.remove('is-on');
  }

  var POS_LABEL = { 6: '上爻', 5: '五爻', 4: '四爻', 3: '三爻', 2: '二爻', 1: '初爻' };

  function renderPanel() {
    var box = $('lyp-lines');
    if (!box) return;
    var vals = MANUAL && MANUAL.length === 6 ? MANUAL : manualVals();
    var h = '';
    // 自上而下：上爻 → 初爻（爻位直觉，不按数组顺序）
    for (var pos = 6; pos >= 1; pos--) {
      var v = vals[pos - 1];
      var bit = yaoBit(v);
      var dong = yaoDong(v);
      h += '<div class="lyp-row" data-pos="' + pos + '">' +
        '<span class="lyp-pos">' + POS_LABEL[pos] + '</span>' +
        '<span class="lyp-yao ' + (bit ? 'yang' : 'yin') + '">' +
          (bit ? '<span class="bar"></span>' : '<span class="bar"></span><span class="bar"></span>') +
        '</span>' +
        '<span class="lyp-btns">' +
          [6, 8, 7, 9].map(function (x) {
            return '<button type="button" class="lyp-v' + (x === v ? ' is-sel' : '') +
              '" data-v="' + x + '" title="' + YAO_LABEL[x] + '（' + (yaoDong(x) ? '动爻' : '静爻') + '）">' +
              YAO_LABEL[x] + ' <b>' + x + '</b></button>';
          }).join('') +
        '</span>' +
        '<span class="lyp-st' + (dong ? ' is-dong' : '') + '">' + (bit ? '阳' : '阴') + ' · ' + (dong ? '动' : '静') + '</span>' +
        '</div>';
    }
    box.innerHTML = h;
    paintPreview();
  }

  // 本地预览：本卦 → 变卦（不请求后端，应用时才重算）
  function paintPreview() {
    var el = $('lyp-preview');
    if (!el) return;
    var vals = MANUAL && MANUAL.length === 6 ? MANUAL : manualVals();
    var bits = vals.map(yaoBit);
    var dong = [];
    vals.forEach(function (v, i) { if (yaoDong(v)) dong.push(i + 1); });
    var ben = guaNameOf(bits);
    if (!dong.length) {
      el.innerHTML = '本卦 <b>' + esc(ben || '—') + '</b> · <span class="lyp-static">无动爻 · 静卦</span>';
      return;
    }
    var bianBits = bits.slice();
    dong.forEach(function (pos) { bianBits[pos - 1] = bianBits[pos - 1] ? 0 : 1; });
    el.innerHTML = '本卦 <b>' + esc(ben || '—') + '</b> → 变卦 <b>' + esc(guaNameOf(bianBits) || '—') +
      '</b>（动 ' + dong.length + ' 爻：' + dong.join('、') + '）';
  }

  function setYao(pos, val) {
    if (!(pos >= 1 && pos <= 6)) return;
    if (val !== 6 && val !== 7 && val !== 8 && val !== 9) return;
    var vals = MANUAL && MANUAL.length === 6 ? MANUAL.slice() : manualVals();
    vals[pos - 1] = val;
    MANUAL = vals;
    renderPanel();
  }

  // 掷卦：三枚铜钱摇六次（初爻先掷）
  // 一背为单：三背=老阳 9，两背=少阴 8，一背=少阳 7，三正=老阴 6
  //（等价记法：背数 0/1/2/3 → 6/7/8/9）
  function rollDice() {
    var vals = [];
    for (var i = 0; i < 6; i++) {
      var backs = 0;
      for (var k = 0; k < 3; k++) if (Math.random() < 0.5) backs++;
      vals.push(6 + backs);
    }
    MANUAL = vals;
    renderPanel();
  }

  function applyManual() {
    if (!MANUAL || MANUAL.length !== 6) return;
    MANUAL_RAW = '';
    closePanel();
    load();   // 走同一个 load()，formQuery 会把 yao= 带上去
  }

  function resetManual() {
    MANUAL = null;
    MANUAL_RAW = '';
    closePanel();
    load();
  }

  function bindManual() {
    var open = $('f-manual-open');
    if (open) open.addEventListener('click', function () { panelOpen() ? closePanel() : openPanel(); });
    var close = $('f-manual-close');
    if (close) close.addEventListener('click', closePanel);
    var lines = $('lyp-lines');
    if (lines) {
      lines.addEventListener('click', function (ev) {
        var b = ev.target && ev.target.closest ? ev.target.closest('.lyp-v') : null;
        if (!b) return;
        var row = b.closest('.lyp-row');
        if (!row) return;
        setYao(N(row.getAttribute('data-pos')), N(b.getAttribute('data-v')));
      });
    }
    var ap = $('f-lyp-apply');
    if (ap) ap.addEventListener('click', applyManual);
    var ro = $('f-lyp-roll');
    if (ro) ro.addEventListener('click', rollDice);
    var rs = $('f-lyp-reset');
    if (rs) rs.addEventListener('click', resetManual);
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && panelOpen()) closePanel();
    });
  }

  /* ---------------------------------------------------------------- 紫微 */
  // 4×4 环形：上南下北、左东右西，自 巳 起顺地支一周
  var ZW_POS = {
    '巳': [1, 1], '午': [1, 2], '未': [1, 3], '申': [1, 4],
    '酉': [2, 4], '戌': [3, 4], '亥': [4, 4], '子': [4, 3],
    '丑': [4, 2], '寅': [4, 1], '卯': [3, 1], '辰': [2, 1]
  };

  function renderZiwei(d) {
    var zw = obj(dig(d, '五术', '紫微'));
    $('ziwei-sub').textContent = [S(zw['五行局'], ''), zw['命宫'] ? '命宫 ' + zw['命宫'] : '',
      zw['身宫'] ? '身宫 ' + zw['身宫'] : ''].filter(Boolean).join(' · ') || '—';

    var pals = arr(zw['十二宫']);
    if (!pals.length) {
      $('ziwei-body').innerHTML = '<div class="placeholder">无紫微数据</div>';
      return;
    }

    // 四化 → 星曜着色
    var sihua = obj(zw['四化']);
    var starHU = {};
    Object.keys(sihua).forEach(function (k) {
      var star = S(sihua[k], '');
      var shortName = k.replace(/^化/, '');
      if (star) starHU[star] = shortName;
    });
    function starSpan(name) {
      var n = S(name, '');
      var kind = starHU[n];
      if (kind) return '<span class="h-' + esc(kind) + '" title="化' + esc(kind) + '">' + esc(n) + '</span>';
      return '<span>' + esc(n) + '</span>';
    }

    var h = '<div class="zw-grid">';

    pals.forEach(function (p0) {
      var p = obj(p0);
      var zhi = S(p['宫支'], '');
      var spot = ZW_POS[zhi];
      var isMing = S(p['宫名']) === '命宫';
      var isShen = !!p['身宫'];
      var style = spot ? 'grid-row:' + spot[0] + ';grid-column:' + spot[1] + ';' : '';
      h += '<div class="zw-pal' + (isMing ? ' is-ming' : '') + (isShen ? ' is-shen' : '') + '" data-zhi="' + esc(zhi) + '" style="' + style + '">' +
        '<div class="zw-top"><span class="zw-name">' + esc(S(p['宫名'])) + (isShen ? ' 身' : '') + '</span>' +
        '<span class="zw-gz">' + esc(S(p['宫干'])) + esc(zhi) + '</span></div>' +
        '<div class="zw-stars">' + (arr(p['主星']).map(starSpan).join('') || '') + '</div>' +
        '<div class="zw-minor">' + esc(join(p['辅星'], ' ') || '') + '</div>' +
        '<div class="zw-minor">' + esc(join(p['杂曜'], ' ') || '') + '</div>' +
        '<div class="zw-foot"><span>' + esc(arr(p['大限']).length === 2 ? arr(p['大限'])[0] + '–' + arr(p['大限'])[1] : '') + '</span>' +
        '<span>' + esc(zhi) + '</span></div>' +
        '</div>';
    });

    // 中宫
    var hx = '';
    Object.keys(sihua).forEach(function (k) {
      hx += '<span class="h-' + esc(k.replace(/^化/, '')) + '">' + esc(k) + ' ' + esc(S(sihua[k])) + '</span>';
    });
    h += '<div class="zw-center">' +
      '<div class="big">' + esc(S(zw['五行局'])) + '</div>' +
      '<div class="sub">' + esc(S(zw['年干支'])) + ' · ' + esc(S(zw['农历'])) + '</div>' +
      '<div class="sub">命宫 ' + esc(S(zw['命宫'])) + esc(S(zw['命宫干支'])) +
      '　身宫 ' + esc(S(zw['身宫'])) + '</div>' +
      '<div class="sub">紫微 ' + esc(S(zw['紫微'])) + '　天府 ' + esc(S(zw['天府'])) + '</div>' +
      '<div class="sub">命主 ' + esc(S(zw['命主'])) + '　身主 ' + esc(S(zw['身主'])) + '</div>' +
      '<div class="hx">' + hx + '</div>' +
      '</div>';

    h += '</div>';
    // 斗君：自检=false 就是实现 bug（真故障 → 红色）；A/B 差本身是口径差 → 中性色
    var dj = obj(zw['斗君']);
    if (Object.keys(dj).length) {
      var selfOk = dj['自检'] !== false;
      var diff = (dj['B−A'] !== undefined) ? dj['B−A'] : dj['期望差'];
      var djTxt = [];
      if (dj['采取']) djTxt.push('采取 <b>' + esc(S(dj['采取'])) + '</b>');
      if (diff !== undefined) djTxt.push('A/B 差 <b>' + esc(S(diff)) + '</b> 宫');
      if (dj['流年支']) djTxt.push('流年 ' + esc(S(dj['流年支'])));
      h = '<div class="zw-dj' + (selfOk ? '' : ' is-bad') + '">斗君 ' + (djTxt.join(' · ') || '—') +
        ' <span class="' + (selfOk ? 'dj-ok' : 'dj-bad') + '">自检 ' + (selfOk ? '✓' : '✗') + '</span>' +
        (selfOk ? '' : ' <span class="dj-bad">（B−A 与 bri(生时支) 不符＝实现 bug）</span>') +
        '</div>' + h;
    }
    $('ziwei-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 奇门 */
  // 奇门九宫：上南下北，左东右西
  var QM_ROWS = [[4, 9, 2], [3, 5, 7], [8, 1, 6]];

  function renderQimen(d) {
    var qm = obj(dig(d, '五术', '奇门'));
    $('qimen-sub').textContent = [S(qm['局'], ''), qm['节气'] ? qm['节气'] + S(qm['三元'], '') : '',
      qm['时干支'] ? '时 ' + qm['时干支'] : ''].filter(Boolean).join(' · ') || '—';

    var cells = arr(qm['九宫']);
    if (!cells.length) {
      $('qimen-body').innerHTML = '<div class="placeholder">无奇门数据</div>';
      return;
    }

    var grid = {};
    cells.forEach(function (c0) { var c = obj(c0); grid[N(c['宫'])] = c; });

    var h = '<div class="ly-mini" style="margin-bottom:5px">';
    function tag(k, v, cls) {
      if (v === undefined || v === null || v === '') return;
      h += '<span class="tag ' + (cls || '') + '"><b>' + esc(k) + '</b> ' + esc(v) + '</span>';
    }
    tag('局', qm['局'], 'tag-dong');
    tag('三元', qm['三元']);
    tag('时柱', qm['时干支'], 'tag-wx');
    tag('旬首', qm['旬首']);
    tag('遁仪', qm['遁仪']);
    tag('值符', S(qm['值符星']) + '@' + S(qm['值符宫']) + '宫');
    tag('值使', S(qm['值使门']) + '@' + S(qm['值使落宫']) + '宫');
    tag('马', S(qm['驿马支']) + '(' + S(qm['驿马宫']) + '宫 ' + S(qm['驿马方位']) + ')', 'tag-ma');
    tag('时旬空', join(qm['旬空']), 'tag-kong');
    // 中宫写在标签行里而不是网格下方：网格用 height:100% 撑满，
    // 下方再塞一行会把网格挤出容器，导致每格底部的 空/马/符/使 标记被裁掉。
    var mid = obj(qm['中宫']);
    if (mid['寄宫'] !== undefined) {
      tag('中宫', S(mid['地盘干']) + '·天禽寄 ' + S(mid['寄宫']) + '宫', 'tag-wx');
    }
    h += '</div>';

    var zfPal = N(qm['值符宫']);
    var zsPal = N(qm['值使落宫']);

    h += '<div class="qm-grid">';
    QM_ROWS.forEach(function (row) {
      row.forEach(function (palace) {
        var c = obj(grid[palace]);
        var isC = palace === 5;
        var cls = 'qm-cell' + (isC ? ' is-center' : '') +
          (palace === zfPal ? ' is-zhifu' : '') + (palace === zsPal ? ' is-zhishi' : '');
        var tp = c['天盘干'];
        var tpText = Array.isArray(tp) ? tp.join('+') : S(tp, '');
        var badges = '';
        if (c['空']) badges += '<span class="tag tag-kong">空</span>';
        if (c['马']) badges += '<span class="tag tag-ma">马</span>';
        if (palace === zfPal) badges += '<span class="tag tag-dong">符</span>';
        if (palace === zsPal) badges += '<span class="tag">使</span>';

        h += '<div class="' + cls + '" data-pal="' + palace + '">' +
          '<span class="qm-pos">' + esc(S(c['卦'])) + esc(S(c['宫'])) + '</span>' +
          '<div class="qm-shen">' + esc(S(c['八神'], '')) + '</div>' +
          '<div class="qm-ganline">' +
          '<span class="qm-gan">' + esc(tpText || '—') + '</span>' +
          '<span class="qm-di">' + esc(S(c['地盘干'], '')) + '</span>' +
          '</div>' +
          '<div class="qm-star">' + esc(S(c['九星'], '')) + '</div>' +
          '<div class="qm-gate">' + esc(S(c['八门'], '')) + '</div>' +
          '<div class="qm-badges">' + badges + '</div>' +
          '</div>';
      });
    });
    h += '</div>';

    // 置闰法：漂移日/实际节气/闰元/回退 —— 全部来自 五术.奇门.口径
    var qmCal = obj(qm['口径']);
    if (S(qmCal['定局法'], '') === 'zhirun') {
      var drift = Number(qmCal['漂移日']);
      var driftTxt = isFinite(drift) ? (drift > 0 ? '+' : '') + drift + ' 日' : '—';
      var line = '<div class="qm-cali">置闰法 · 漂移 ' + esc(driftTxt) +
        (qmCal['漂移方向'] ? '（' + esc(S(qmCal['漂移方向'])) + '）' : '') +
        ' · 实际节气 ' + esc(S(qmCal['实际节气'], '—'));
      if (qmCal['置闰']) line += ' <span class="tag tag-run">闰元</span>';
      var back = arr(qmCal['回退']);
      if (back.length) line += ' <span class="cb-warn">回退：' + esc(join(back, ' ')) + '</span>';
      line += '</div>';
      h = line + h;
    }

    $('qimen-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 通用小表 */
  // 单元格可为 字符串 / {t:'文本'} / {html:'已转义 HTML'} / {cls:'类名', ...}
  function cellHtml(c) {
    if (c && typeof c === 'object') {
      var inner = c.html !== undefined ? c.html : esc(S(c.t, ''));
      return { cls: c.cls || '', html: inner };
    }
    return { cls: '', html: esc(S(c, '')) };
  }
  function miniTable(headers, rows, cls) {
    var h = '<table class="mt' + (cls ? ' ' + cls : '') + '"><thead><tr>';
    headers.forEach(function (x) { h += '<th>' + esc(x) + '</th>'; });
    h += '</tr></thead><tbody>';
    rows.forEach(function (r) {
      h += '<tr>';
      r.forEach(function (c0) {
        var c = cellHtml(c0);
        h += '<td' + (c.cls ? ' class="' + c.cls + '"' : '') + '>' + c.html + '</td>';
      });
      h += '</tr>';
    });
    return h + '</tbody></table>';
  }
  // 单字地支/天干上色
  function zhiSpan(z) { return '<span class="' + (WX_CLS[ZHI_WX[z]] || '') + '">' + esc(S(z, '')) + '</span>'; }
  function ganSpan(g) { return '<span class="' + (WX_CLS[GAN_WX[g]] || '') + '">' + esc(S(g, '')) + '</span>'; }

  /* ---------------------------------------------------------------- 大六壬 */
  function renderLiuRen(d) {
    var a = obj(dig(d, '五术', '大六壬'));
    if (!Object.keys(a).length) {
      $('liuren-sub').textContent = '—';
      $('liuren-body').innerHTML = '<div class="placeholder">无大六壬数据</div>';
      return;
    }
    var si = obj(a['四柱']);
    var jiang = obj(a['月将']);
    var gr = obj(a['贵人']);
    var keb = obj(a['课体']);

    $('liuren-sub').textContent = ['月将 ' + S(jiang['名'], '') + S(jiang['支'], ''),
      S(a['昼夜'], ''), '贵人' + S(gr['支'], '') + S(gr['顺逆'], '')].filter(Boolean).join(' · ') || '—';

    var h = '<div class="ly-mini" style="margin-bottom:5px">';
    function tag(k, v, cls) {
      if (v === undefined || v === null || v === '') return;
      h += '<span class="tag ' + (cls || '') + '"><b>' + esc(k) + '</b> ' + esc(v) + '</span>';
    }
    var four = ['年柱', '月柱', '日柱', '时柱'];
    tag('四柱', four.map(function (k) { return S(si[k], '?'); }).join(' '), 'tag-wx');
    tag('月将', S(jiang['名'], '') + S(jiang['支'], ''));
    tag('昼夜', a['昼夜']);
    tag('贵人', S(gr['支'], '') + '·' + S(gr['顺逆'], '') + (gr['口诀口径'] ? '（' + gr['口诀口径'] + '）' : ''));
    tag('旬空', join(a['旬空']), 'tag-kong');
    h += '</div>';

    // 四课
    var ke = arr(a['四课']);
    if (ke.length) {
      h += '<div class="sec-title">四课</div>';
      var rows = ke.map(function (k0) {
        var k = obj(k0);
        var qu = S(k['取用'], '');
        var quCls = qu === '上克下' ? 'c-ke' : (qu === '下贼上' ? 'c-zei' : '');
        var xia = S(k['下'], '');
        var xiaZhi = S(k['下支'], '');
        // 「下」本身是干时补上支（如 己+未 → 己未）；已是支就不再重复（寅+寅 → 寅）
        var xiaHtml = esc(xia) + ((xiaZhi && xiaZhi !== xia) ? '<i class="unit">' + esc(xiaZhi) + '</i>' : '');
        return [
          { t: S(k['课'], ''), cls: 'c-num' },
          { html: xiaHtml },
          { html: zhiSpan(S(k['上'], '')) },
          { html: wxTag(S(k['上五行'], '')) || '—' },
          { t: qu || '—', cls: quCls }
        ];
      });
      h += miniTable(['课', '下', '上', '上五行', '取用'], rows, 'mt-ke');
    }

    // 三传（重点）
    var ch = arr(a['三传']);
    if (ch.length) {
      h += '<div class="sec-title">三传</div>';
      var crows = ch.map(function (c0) {
        var c = obj(c0);
        var name = S(c['传'], '').replace('传', '');
        return [
          { t: name, cls: 'c-num c-chuan' },
          { html: zhiSpan(S(c['支'], '')) },
          { html: ganSpan(S(c['遁干'], '')) },
          { t: S(c['天将'], '') },
          { t: S(c['六亲'], '') },
          { html: '<span class="tag tag-wx ' + (WX_CLS[S(c['五行'])] || '') + '">' + esc(S(c['旺衰'], '—')) + '</span>' },
          { html: c['旬空'] ? '<span class="tag tag-kong">空</span>' : '<span class="c-dim">—</span>' }
        ];
      });
      h += miniTable(['传', '支', '遁干', '天将', '六亲', '旺衰', '旬空'], crows, 'mt-chuan');
    }

    // 课体（宗门/格/说明压成一行，说明走 title，避免多占一行）
    if (keb['宗门'] || keb['格']) {
      h += '<div class="kv-inline" style="margin-top:3px"><i>课体</i>' +
        '<span class="tag tag-dong">' + esc(S(keb['宗门'], '')) + '</span>' +
        '<b>' + esc(S(keb['格'], '')) + '</b>' +
        (keb['说明'] ? '<span class="c-dim keb-note" title="' + esc(S(keb['说明'])) + '">' + esc(S(keb['说明'])) + '</span>' : '') +
        '</div>';
    }

    // 驿马 / 三合 / 昼夜分界 / 生效参数：都折进 details（用神级信息都在上面两张表里）
    var tail = [];
    if (a['驿马']) tail.push('驿马 ' + S(a['驿马']));
    if (a['日支三合']) tail.push('日支三合 ' + S(a['日支三合']));
    if (a['昼夜分界']) tail.push('昼夜 ' + S(a['昼夜分界']));
    var eff = obj(a['生效参数']);
    var ek = Object.keys(eff);
    var tailH = '';
    if (tail.length) tailH += '<div class="fold-item">' + esc(tail.join(' · ')) + '</div>';
    if (ek.length) {
      tailH += '<div class="fold-item fold-note">生效参数 ' +
        esc(ek.map(function (k) { return k + '=' + S(eff[k], 'null'); }).join(' ')) + '</div>';
    }
    if (tailH) h += '<details class="fold"><summary>驿马 / 昼夜 / 生效参数</summary>' + tailH + '</details>';

    $('liuren-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 太乙 */
  function renderTaiyi(d) {
    var a = obj(dig(d, '五术', '太乙'));
    if (!Object.keys(a).length) {
      $('taiyi-sub').textContent = '—';
      $('taiyi-body').innerHTML = '<div class="placeholder">无太乙数据</div>';
      return;
    }
    var ty = obj(a['太乙']);
    var wc = obj(a['文昌']);
    var sj = obj(a['始击']);
    var jishen = obj(a['计神']);

    $('taiyi-sub').textContent = [S(a['计'], ''), S(ty['标号'], '') + '·' + S(ty['理'], ''),
      '太岁 ' + S(a['太岁'], '')].filter(Boolean).join(' · ') || '—';

    var h = '<div class="ly-mini" style="margin-bottom:5px">';
    function tag(k, v, cls) {
      if (v === undefined || v === null || v === '') return;
      h += '<span class="tag ' + (cls || '') + '"><b>' + esc(k) + '</b> ' + esc(v) + '</span>';
    }
    tag('计', a['计'], 'tag-dong');
    tag('积年', a['积年']);
    tag('太岁', a['太岁'], 'tag-wx');
    tag('太乙', S(ty['标号'], '') + '·' + S(ty['理'], '') + '（第' + S(ty['第几站'], '') + '站）');
    tag('计神', S(jishen['支'], ''));
    h += '</div>';

    // 关键位置
    var pos = [
      ['文昌', S(wc['标注'], '')],
      ['始击', S(sj['标注'], '')],
      ['主目', S(a['主目'], '')],
      ['客目', S(a['客目'], '')]
    ];
    h += '<div class="ty-pos">' + pos.map(function (p) {
      return '<div class="ty-pos-item"><i>' + esc(p[0]) + '</i><b>' + esc(p[1] || '—') + '</b></div>';
    }).join('') + '</div>';

    // 主算 / 客算
    function suanBlock(title, s0) {
      var s = obj(s0);
      if (!Object.keys(s).length) return '';
      var st = obj(s['结构']);
      var ka = obj(st['口径A_太乙宫']);
      var kb = obj(st['口径B_二目位']);
      var side = title === '主算' ? '主' : '客';
      return '<div class="ty-suan">' +
        '<div class="ty-suan-head"><span class="ty-suan-name">' + esc(title) + '</span>' +
        '<span class="ty-suan-num">' + esc(S(s['数'], '—')) + '<i>数</i></span>' +
        '<span class="tag ' + (ka['和'] ? 'is-he' : 'is-buhe') + '">' + esc(S(ka['判'], '—')) + '</span>' +
        '</div>' +
        '<div class="ty-suan-body">' +
        '<div><i>大将</i>' + esc(S(s[side + '大将宫'], '—')) + ' 宫</div>' +
        '<div><i>参将</i>' + esc(S(s[side + '参将宫'], '—')) + ' 宫</div>' +
        '<div><i>奇偶</i>' + esc(S(st['奇偶'], '—')) + ' · 位数 ' + esc(S(st['位数'], '—')) + '</div>' +
        '<div class="ty-kb"><i>口径B</i>' + esc(S(kb['判'], '—')) + '</div>' +
        '</div></div>';
    }
    h += '<div class="sec-title">主算 / 客算</div>' +
      '<div class="ty-suan-wrap">' + suanBlock('主算', a['主算']) + suanBlock('客算', a['客算']) + '</div>';

    // 定计（派生，单行）
    var dj = obj(a['定计']);
    if (Object.keys(dj).length) {
      h += '<div class="kv-inline" style="margin-top:3px"><i>定计</i>' +
        '<span>' + esc(S(dj['定计目'], '')) + '</span>' +
        '<span class="tag">' + esc(S(dj['数'], '')) + ' 数</span>' +
        '<span class="c-dim">大将 ' + esc(S(dj['定计大将宫'], '')) + ' · 参将 ' + esc(S(dj['定计参将宫'], '')) +
        (dj['所属'] ? ' · ' + esc(S(dj['所属'], '')) : '') + '</span></div>';
    }

    // 位置关系（只列命中的关系，不写吉凶）
    var rel = obj(a['位置关系']);
    var hits = arr(rel['命中']);
    if (hits.length || rel['主客数齐'] !== undefined) {
      var relTags = hits.map(function (x) { return '<span class="tag tag-rel">' + esc(x) + '</span>'; }).join('');
      h += '<div class="kv-inline" style="margin-top:3px"><i>位置关系</i>' +
        (relTags || '<span class="c-dim">无命中</span>') +
        (a['主客数齐'] !== undefined ? '<span class="tag">主客数' + (a['主客数齐'] ? '齐' : '不齐') + '</span>' : '') +
        '</div>';
    }

    // 未实现 / 待核实：诚实标注，折叠展示
    var un = obj(a['未实现']);
    var unKeys = Object.keys(un);
    var todo = arr(a['待核实']);
    if (unKeys.length || todo.length) {
      h += '<details class="fold"><summary>未实现 ' + unKeys.length + ' 项 · 待核实 ' + todo.length + ' 条</summary>';
      unKeys.forEach(function (k) {
        var u = obj(un[k]);
        h += '<div class="fold-item"><b>' + esc(k) + '</b>' +
          '<span class="tag tag-dim">' + esc(S(u['状态'], '')) + '</span>' +
          '<div class="fold-note">' + esc(S(u['说明'], '')) + '</div></div>';
      });
      todo.forEach(function (t) {
        h += '<div class="fold-item fold-note">· ' + esc(S(t, '')) + '</div>';
      });
      h += '</details>';
    }

    $('taiyi-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 玄空飞星 */
  // 玄空九宫方位固定：上南下北、左东右西
  var XK_ROWS = [[4, 9, 2], [3, 5, 7], [8, 1, 6]];
  var XK_GUA = { 1: '坎', 2: '坤', 3: '震', 4: '巽', 5: '中', 6: '乾', 7: '兑', 8: '艮', 9: '离' };
  var STAR_WX = { 1: '水', 2: '土', 3: '木', 4: '木', 5: '土', 6: '金', 7: '金', 8: '土', 9: '火' };

  function renderXuankong(d) {
    var a = obj(dig(d, '五术', '玄空飞星'));
    if (!Object.keys(a).length) {
      $('xuankong-sub').textContent = '—';
      $('xuankong-body').innerHTML = '<div class="placeholder">无玄空飞星数据</div>';
      return;
    }
    var yun = obj(a['三元九运']);
    $('xuankong-sub').textContent = [S(yun['元'], ''), S(yun['运'], '') + '运',
      S(yun['运星'], ''), arr(yun['起止年']).length === 2 ? arr(yun['起止年']).join('–') : '']
      .filter(Boolean).join(' · ') || '—';

    var h = '<div class="ly-mini" style="margin-bottom:5px">';
    function tag(k, v, cls) {
      if (v === undefined || v === null || v === '') return;
      h += '<span class="tag ' + (cls || '') + '"><b>' + esc(k) + '</b> ' + esc(v) + '</span>';
    }
    tag('三元九运', S(yun['元'], '') + S(yun['运'], '') + '运', 'tag-dong');
    tag('运星', yun['运星'], 'tag-wx');
    var yr = arr(yun['起止年']);
    if (yr.length === 2) tag('起止', yr[0] + '–' + yr[1]);
    // 坐向（玄空宅盘用）：给了才显示，没给就明说「只出四盘、不评吉凶」
    var ac = obj(a['坐向']) && Object.keys(obj(a['坐向'])).length ? obj(a['坐向']) : null;
    var cal = obj(d['口径']);
    var shan = S(cal['坐山'], '') || (ac ? S(ac['坐山'], '') : '');
    var xiang = S(cal['朝向'], '') || (ac ? S(ac['朝向'], '') : '');
    if (shan) tag('坐山', shan + '山', 'tag-dong');
    if (xiang) tag('朝向', xiang + '向', 'tag-dong');
    if (!shan) h += '<span class="tag tag-dim" title="未提供坐向：玄空飞星只出年月日时四盘，宅盘与吉凶一律不评">无坐向 · 不评宅盘</span>';
    h += '</div>';

    // 运盘 3×3
    var pan = obj(a['运盘']);
    h += '<div class="sec-title">运盘</div><div class="xk-grid">';
    XK_ROWS.forEach(function (row) {
      row.forEach(function (g) {
        var star = pan[String(g)];
        var has = star !== undefined && star !== null;
        var sn = N(star);
        var isFive = has && N(star) === 5;
        var wx = has ? (STAR_WX[N(star)] || '') : '';
        h += '<div class="xk-cell' + (g === 5 ? ' is-center' : '') + (isFive ? ' is-five' : '') + '">' +
          '<span class="xk-pos">' + esc(XK_GUA[g] || '') + g + '</span>' +
          '<b class="' + (WX_CLS[wx] || '') + '">' + (has ? esc(String(star)) : '—') + '</b>' +
          '</div>';
      });
    });
    h += '</div>';

    // 年 / 月 / 日 / 时 四组
    var tf = obj(a['时间飞星']);
    var keys = ['年', '月', '日', '时'];
    var rows = [];
    keys.forEach(function (k) {
      var t = obj(tf[k]);
      if (!Object.keys(t).length) return;
      rows.push([
        { t: k, cls: 'c-num' },
        { html: '<b class="c-star">' + esc(S(t['入中'], '—')) + '</b>' },
        { html: '<b class="' + (N(t['五黄宫']) ? 'c-wuhuang' : '') + '">' + esc(S(t['五黄宫'], '—')) + '</b> 宫' }
      ]);
    });
    if (rows.length) {
      h += miniTable(['组', '入中', '五黄'], rows, 'mt-star');
    }

    // 方位煞：只写方位与卦宫，不写吉凶
    var fx = obj(a['方位煞']);
    var frows = [];
    [['三煞', obj(fx['三煞'])], ['太岁', obj(fx['太岁'])], ['岁破', obj(fx['岁破'])]].forEach(function (p) {
      var v = p[1];
      if (!Object.keys(v).length) return;
      frows.push([
        { t: p[0], cls: 'c-num' },
        { t: S(v['方位'], '—') },
        { t: S(v['卦宫'], S(v['卦'], '—')) },
        { t: S(v['支'], arr(v['三山']).length ? arr(v['三山']).join('') : ''), cls: 'c-dim' }
      ]);
    });
    if (frows.length) {
      h += miniTable(['类', '方位', '卦宫', '支'], frows, 'mt-fx');
    }

    var kou = obj(a['口径']);
    var kk = Object.keys(kou);
    if (kk.length) {
      h += '<details class="fold"><summary>口径 ' + kk.length + ' 条</summary>';
      kk.forEach(function (k) {
        h += '<div class="fold-item fold-note"><b>' + esc(k) + '</b> ' + esc(S(kou[k], '')) + '</div>';
      });
      h += '</details>';
    }

    $('xuankong-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 交叉校验 */
  /* 行名缩略：「旬空口径」→「旬空」，避免窄列换行 */
  function ckName(name) {
    var n = S(name, '');
    return n.replace(/口径$/, '');
  }

  function renderChecks(d) {
    var list = arr(d['交叉校验']);
    var ok = 0, diff = 0, alert = 0;
    list.forEach(function (c0) {
      var st = S(obj(c0)['状态'], '');
      if (st === '一致') ok++; else if (st === '差异') diff++; else if (st === '告警') alert++;
    });
    $('checks-sub').textContent = list.length
      ? '一致 ' + ok + ' · 差异 ' + diff + ' · 告警 ' + alert
      : '—';
    $('checks-sub').style.color = alert > 0 ? 'var(--alert)' : '';

    if (!list.length) {
      $('checks-body').innerHTML = '<div class="placeholder">无校验数据</div>';
      return;
    }

    var h = '';
    // 告警优先置顶：告警 = 内核 bug，必须第一眼看到
    var ordered = list.slice().sort(function (a, b) {
      var rank = { '告警': 0, '差异': 1, '一致': 2 };
      return (rank[S(obj(a)['状态'])] === undefined ? 3 : rank[S(obj(a)['状态'])]) -
        (rank[S(obj(b)['状态'])] === undefined ? 3 : rank[S(obj(b)['状态'])]);
    });

    ordered.forEach(function (c0) {
      var c = obj(c0);
      var st = S(c['状态'], '');
      // 只有「告警」是红色（告警 = 应该相等却不相等 = 内核 bug）；
      // 「差异」是中性的口径差异，给一个"口径"小标，不上红。
      var cls = st === '一致' ? 'st-ok' : (st === '差异' ? 'st-diff' : 'st-alert');
      var note = S(c['说明'], '');
      // 说明只在「告警」时占一整行；一致/差异把全文收进 title（9 条要挤进一列）
      var showNote = st === '告警' && note;
      h += '<div class="ck' + (st === '告警' ? ' ck-alert-box' : '') + (st === '差异' ? ' ck-diff' : '') +
        '" title="' + esc(note) + '">' +
        '<div class="ck-l1">' +
        '<span class="ck-badge ' + cls + '">' + esc(st || '未知') + '</span>' +
        '<span class="ck-item">' + esc(ckName(S(c['项']))) + '</span>' +
        (st === '差异' ? '<span class="ck-diffmark" title="口径差异（非内核 bug）">差</span>' : '') +
        '<span class="ck-pair" title="' + esc('期望 ' + S(c['期望']) + ' / 实际 ' + S(c['实际'])) + '">' +
        '<b>' + esc(S(c['期望'])) + '</b><span class="ck-sep">→</span><b>' + esc(S(c['实际'])) + '</b></span>' +
        '</div>' +
        (showNote ? '<div class="ck-note">' + esc(note) + '</div>' : '') +
        '</div>';
    });
    $('checks-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 共振 */
  function renderResonance(d) {
    var res = obj(d['共振']);
    var axes = ['五行', '卦', '宫位', '干支'];
    var h = '';
    var total = 0;
    axes.forEach(function (axis) {
      var table = obj(res[axis]);
      var keys = Object.keys(table);
      if (!keys.length) return;
      total += keys.length;
      h += '<div class="res-axis"><div class="res-axis-name">' + esc(axis) + '</div>';
      keys.forEach(function (k) {
        var src = arr(table[k]);
        h += '<div class="res-row"><span class="res-val">' + esc(k) + '</span>' +
          '<span class="res-src">← ' + esc(src.join('、')) + '</span></div>';
      });
      h += '</div>';
    });
    if (!total) h = '<div class="res-empty">本次没有任何符号跨术重复（≥2 术）。</div>';
    $('resonance-body').innerHTML = h;
    var sub = $('resonance-body').parentNode.querySelector('.card-sub');
    if (sub) sub.textContent = total ? total + ' 项符号跨术重复' : '无重复';
  }

  /* ---------------------------------------------------------------- 五行画像 */
  // 内核已扩到 8 术：横向排 8 列会窄到看不清，改为「行=术、列=五行」的竖表
  function renderWuxing(d) {
    var prof = obj(d['五行画像']);
    var arts = Object.keys(prof);
    if (!arts.length) {
      $('wuxing-body').innerHTML = '<div class="placeholder">无五行画像</div>';
      return;
    }
    var max = 1;
    arts.forEach(function (a) {
      WX.forEach(function (w) { max = Math.max(max, N(dig(prof, a, w))); });
    });
    var sub = $('wuxing-sub');
    if (sub) sub.textContent = arts.length + ' 术 · 不作吉凶加权';

    var h = '<div class="wx-grid">';
    h += '<div class="h"></div>';
    WX.forEach(function (w) { h += '<div class="h ' + (WX_CLS[w] || '') + '">' + esc(w) + '</div>'; });
    arts.forEach(function (a) {
      h += '<div class="rl" title="' + esc(a) + '">' + esc(a) + '</div>';
      WX.forEach(function (w) {
        var v = N(dig(prof, a, w));
        var pct = Math.max(0, Math.min(100, Math.round(v / max * 100)));
        h += '<div class="wxc" title="' + esc(a + ' · ' + w + ' = ' + v) + '">' +
          (v > 0 ? '<i style="width:' + pct + '%;background:var(' + (WX_VAR[w] || '--accent') + ')"></i>' : '') +
          '<b>' + (v > 0 ? (v % 1 === 0 ? v : v.toFixed(1)) : '·') + '</b></div>';
      });
    });
    h += '</div>';
    h += '<div class="wx-legend">';
    WX.forEach(function (w) {
      h += '<span><i style="background:var(' + (WX_VAR[w] || '--accent') + ')"></i>' + esc(w) + '</span>';
    });
    h += '<span>条长 = 数值 / 全表最大 ' + max + '</span></div>';
    $('wuxing-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 时间尺度 */
  function renderTimeline(d) {
    var rows = arr(d['时间尺度']);
    if (!rows.length) {
      $('timeline-body').innerHTML = '<div class="placeholder">无时间尺度数据</div>';
      return;
    }
    var h = '';
    rows.forEach(function (r0) {
      var r = obj(r0);
      // 两行制：术 + 尺度 + 当前 在上，锚点小字在下（原来三行太占高度）
      h += '<div class="tl-row">' +
        '<div class="tl-top"><span class="tl-art">' + esc(S(r['术'])) + '</span>' +
        '<span class="tl-scale">' + esc(S(r['尺度'], '')) + '</span>' +
        '<span class="tl-now-inline">' + esc(S(r['当前'])) + '</span></div>' +
        '<div class="tl-anchor" title="' + esc(S(r['锚点'], '')) + '">' + esc(S(r['锚点'], '')) + '</div>' +
        '</div>';
    });
    $('timeline-body').innerHTML = h;
  }

  /* ---------------------------------------------------------------- 事件 */
  function bind() {
    var form = $('pan-form');
    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        load(false);
      });
    }
    // 输入框里回车即排盘
    ['f-dt', 'f-lon', 'f-nums', 'f-ju'].forEach(function (id) {
      var el = $(id);
      if (el) el.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); load(false); }
      });
    });
    var reset = $('f-reset');
    if (reset) reset.addEventListener('click', function () { load(true); });

    // 口径控件：改任一控件即重新取盘（并同步 URL）
    CALIBER_IDS.forEach(function (id) {
      var el = $(id);
      if (!el) return;
      el.addEventListener('change', function () {
        syncThreshold();
        load(false);
      });
    });
    var thr = $('f-threshold');
    if (thr) thr.addEventListener('change', function () {
      if (!$('f-qimen') || $('f-qimen').value !== 'zhirun') return;
      load(false);
    });

    syncThreshold();

    // 预置时刻：下拉 + 前后切换（离线态才有内容）
    var psel = $('f-preset');
    if (psel) psel.addEventListener('change', function () { showPreset(parseInt(psel.value, 10) || 0); });
    var pprev = $('f-prev');
    if (pprev) pprev.addEventListener('click', function () { showPreset(presetIdx - 1); });
    var pnext = $('f-next');
    if (pnext) pnext.addEventListener('click', function () { showPreset(presetIdx + 1); });
    if (window.__SAMPLE__ && !SAMPLE) SAMPLE = window.__SAMPLE__;
    bindManual();
    // 自检/截图用：?panel=1 直接在首页展开手动起卦面板
    // 注意：integrate()/setZone() 会先改写 URL，必须用 BOOT_QS 判断
    if (/[?&]panel=1/.test(BOOT_QS || location.search || '')) {
      // 等首个盘渲染完再开，好让面板以当前盘的阴阳为默认值
      setTimeout(function () { try { openPanel(); } catch (e) {} }, 150);
    }
  }

  /* ---------------------------------------------------------------- 布局体检 */
  // ?debug=1：列出每张卡的 可视高 / 内容高 / 溢出，用于调轨道比例。
  // 只读测量，不参与渲染决策；不打开这个参数就完全不执行。
  var DEBUG_AUDIT = null;

  function layoutAudit() {
    if (DEBUG_AUDIT === null) DEBUG_AUDIT = /[?&]debug=1/.test(location.search || '');
    if (!DEBUG_AUDIT) return;
    var prevPanel = document.getElementById('audit-panel');
    if (prevPanel) prevPanel.parentNode.removeChild(prevPanel);  // 只留最新一次体检
    var rows = [];
    var scope = document.querySelectorAll('.panes .card:not([hidden])');
    var isEmpty = document.body.classList.contains('is-empty');
    if (isEmpty) scope = [];                      // 空态没有卡片，但体检面板照样要出 0
    var cards = scope;
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      var body = card.querySelector('.card-body');
      if (!body) continue;
      var over = body.scrollHeight - body.clientHeight;
      rows.push({
        name: (card.querySelector('h2') || {}).textContent || '?',
        view: body.clientHeight,
        content: body.scrollHeight,
        over: over
      });
    }
    var box = document.createElement('div');
    box.style.cssText = 'position:fixed;right:4px;bottom:4px;z-index:99;background:#0b0e14;' +
      'border:1px solid #c8a45c;color:#cfd7e4;font:10px/1.45 monospace;padding:5px 7px;' +
      'max-height:96vh;overflow:auto;white-space:pre';
    box.textContent = '布局体检（视口 ' + window.innerWidth + '×' + window.innerHeight + '）\n' +
      rows.map(function (r) {
        return (r.name + '　　　　').slice(0, 6) + '视 ' + r.view + ' 内容 ' + r.content +
          (r.over > 0 ? '  ⚠溢出 ' + r.over : '  ok');
      }).join('\n') +
      '\n溢出合计 ' + rows.reduce(function (s, r) { return s + Math.max(0, r.over); }, 0) +
      '\n横向溢出 ' + Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth);
    box.id = 'audit-panel';
    document.body.appendChild(box);
  }

  if (document.readyState === 'loading') {
    /* =====================================================================
     整合层 v2：分区导航 / 阅读模式 / 统一卡片语言 / 跨卡联动 / 动效开关
     （只做视图层：不改任何数据，不动 render 的取数逻辑）
     ===================================================================== */
  var ZONE_NAMES = { all: '总览', mingli: '命理', guazhan: '卦占', xingming: '星命', fangwei: '方位', ronghe: '融合' };
  /* 地支 → 洛书九宫（内核 ZHI2PAL 语义） */
  var ZHI2PAL = { '子': 1, '丑': 8, '寅': 8, '卯': 3, '辰': 4, '巳': 4, '午': 9, '未': 2, '申': 2, '酉': 7, '戌': 6, '亥': 6 };
  var MOTION_KEY = 'wushu.motion';
  var mode = 'all';

  function motionOn() { return !document.body.classList.contains('no-motion'); }
  function setMotion(on, quiet) {
    document.body.classList.toggle('no-motion', !on);
    var btn = $('f-motion');
    if (btn) {
      btn.classList.toggle('is-on', on);
      btn.title = on ? '动效：开（M 切换）' : '动效：关（M 切换）';
    }
    try { localStorage.setItem(MOTION_KEY, on ? '1' : '0'); } catch (e) {}
    if (!quiet && on) playIntro();
  }

  /* 读参：?zone= / #zone=（阅读模式）、?print=1、?motion=0/1 */
  function readViewParams() {
    var m = {};
    var qs = location.search.replace(/^\?/, '');
    var hash = location.hash.replace(/^#/, '');
    [qs, hash].forEach(function (s) {
      s.split('&').forEach(function (kv) {
        if (!kv) return;
        var i = kv.indexOf('=');
        var k = decodeURIComponent(i < 0 ? kv : kv.slice(0, i));
        var v = i < 0 ? '1' : decodeURIComponent(kv.slice(i + 1));
        m[k] = v;
      });
    });
    return m;
  }

  /* 统一卡片语言：序号 + 折叠记忆 */
  function decorateCards() {
    var cards = document.querySelectorAll('.panes > .col > .card, .panes .card');
    var seen = [];
    Array.prototype.forEach.call(document.querySelectorAll('.card'), function (c) {
      if (seen.indexOf(c) >= 0) return;
      seen.push(c);
      var head = c.querySelector('.card-head');
      if (!head || head.querySelector('.card-n')) { return; }
      var idx = seen.length;
      var n = document.createElement('i');
      n.className = 'card-n';
      n.textContent = String(idx);
      head.insertBefore(n, head.firstChild);
      var mk = document.createElement('span');
      mk.className = 'fold-mark';
      mk.textContent = '▾';
      head.appendChild(mk);
      head.setAttribute('title', '点击折叠/展开（记忆）');
      var id = c.id || ('card-' + idx);
      var folded = false;
      try { folded = localStorage.getItem('wushu.fold.' + id) === '1'; } catch (e) {}
      if (folded) { c.classList.add('is-folded'); mk.textContent = '▸'; }
      head.addEventListener('click', function (ev) {
        if (ev.target && ev.target.tagName === 'BUTTON') return;
        var on = !c.classList.contains('is-folded');
        c.classList.toggle('is-folded', on);
        mk.textContent = on ? '▸' : '▾';
        try { localStorage.setItem('wushu.fold.' + id, on ? '1' : '0'); } catch (e2) {}
      });
    });
  }

  /* 视图层参数（debug/print/motion）不参与 formQuery，替换 URL 时原样保留 */
  function withViewFlags(qs) {
    var keep = [];
    var src = location.search || '';
    ['debug', 'print', 'motion'].forEach(function (k) {
      var m = new RegExp('[?&]' + k + '=([^&]*)').exec(src);
      if (m) keep.push(k + '=' + m[1]);
    });
    return qs + (keep.length ? '&' + keep.join('&') : '');
  }

  /* 分区切换 */
  function setZone(z) {
    if (!ZONE_NAMES[z]) z = 'all';
    mode = z;
    var isRead = z !== 'all';
    document.body.setAttribute('data-mode', isRead ? 'read' : 'all');
    /* 分区挂在卡片上：只对卡做显隐，列容器保持 display:contents 让卡回流 */
    Array.prototype.forEach.call(document.querySelectorAll('.panes .card'), function (card) {
      var on = !isRead || card.getAttribute('data-zone') === z;
      if (on) { card.removeAttribute('hidden'); } else { card.setAttribute('hidden', ''); }
    });
    Array.prototype.forEach.call(document.querySelectorAll('.panes > .col'), function (col) {
      col.removeAttribute('hidden');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.zonenav .zn'), function (b) {
      b.classList.toggle('is-on', b.getAttribute('data-zone') === z);
    });
    try {
      var keepHash = location.hash || INIT_HASH || '';
      history.replaceState(null, '', '?' + withViewFlags(formQuery()) + (isRead ? '&zone=' + z : '') + keepHash);
    } catch (e) {}
    syncTopBtn();
    if (motionOn()) playIntro();
  }

  /* 首屏/切区入场：卡片 stagger 40ms */
  function playIntro() {
    if (!motionOn()) return;
    var cards = Array.prototype.filter.call(document.querySelectorAll('.card'), function (c) {
      return !c.hasAttribute('hidden');
    });
    cards.forEach(function (c, i) {
      c.classList.remove('anim-in');
      void c.offsetWidth;
      c.style.animationDelay = (i * 40) + 'ms';
      c.classList.add('anim-in');
    });
  }

  /* 排盘/切口径：内容 crossfade + 变化卡片金色 flash */
  var lastHTML = {};
  function playUpdate() {
    if (!motionOn()) return;
    Array.prototype.forEach.call(document.querySelectorAll('.card'), function (c) {
      var body = c.querySelector('.card-body');
      if (!body) return;
      var html = body.innerHTML;
      if (lastHTML[c.id] !== undefined && lastHTML[c.id] !== html) {
        body.classList.remove('cfade');
        void body.offsetWidth;
        body.classList.add('cfade');
        c.classList.remove('flash');
        void c.offsetWidth;
        c.classList.add('flash');
      }
      lastHTML[c.id] = html;
    });
    /* 条形逐行 stagger */
    var bars = document.querySelectorAll('#wuxing-body .wxc i');
    Array.prototype.forEach.call(bars, function (b, i) {
      b.style.animationDelay = (Math.floor(i / 5) * 30) + 'ms';
    });
    /* 紫微 12 宫、奇门 9 宫逐格点亮 */
    cellStagger('#ziwei-body .zw-pal', 30);
    var order = [1, 8, 3, 4, 9, 2, 7, 6];
    order.forEach(function (p, i) {
      var cell = document.querySelector('#qimen-body .qm-cell[data-pal="' + p + '"]');
      if (cell) {
        cell.classList.remove('lit');
        void cell.offsetWidth;
        cell.style.animationDelay = (i * 30) + 'ms';
        cell.classList.add('lit');
      }
    });
  }
  function cellStagger(sel, step) {
    Array.prototype.forEach.call(document.querySelectorAll(sel), function (el, i) {
      el.classList.remove('lit');
      void el.offsetWidth;
      el.style.animationDelay = (i * step) + 'ms';
      el.classList.add('lit');
    });
  }

  /* 跨卡联动：hover 紫微某宫 → 其余卡按地支/九宫同步高亮 */
  function clearHL() {
    Array.prototype.forEach.call(document.querySelectorAll('.hl-fill'), function (el) {
      el.classList.remove('hl-fill');
    });
  }
  function highlightZhi(zhi, pal) {
    clearHL();
    if (!zhi) return;
    /* 地支：紫微各宫、六爻/大六壬/八字里出现该地支的单元 */
    Array.prototype.forEach.call(document.querySelectorAll('[data-zhi]'), function (el) {
      if (el.getAttribute('data-zhi').split(',').indexOf(zhi) >= 0) el.classList.add('hl-fill');
    });
    /* 九宫：奇门对应宫 */
    if (pal) {
      var qm = document.querySelector('#qimen-body .qm-cell[data-pal="' + pal + '"]');
      if (qm) qm.classList.add('hl-fill');
      Array.prototype.forEach.call(document.querySelectorAll('[data-pal]'), function (el) {
        if (el !== qm && el.getAttribute('data-pal') === String(pal)) el.classList.add('hl-fill');
      });
    }
    /* 交叉校验里涉及该地支的行 */
    Array.prototype.forEach.call(document.querySelectorAll('#checks-body .ck'), function (el) {
      if ((el.textContent || '').indexOf(zhi) >= 0) el.classList.add('hl-fill');
    });
    /* 共振里对应条目 */
    Array.prototype.forEach.call(document.querySelectorAll('#resonance-body .res-item, #resonance-body li, #resonance-body .rs-item'), function (el) {
      if ((el.textContent || '').indexOf(zhi) >= 0) el.classList.add('hl-fill');
    });
    /* 五行画像同五行行不参与（五行口径不同，避免误导） */
  }

  function bindLinkage() {
    document.addEventListener('mouseover', function (ev) {
      var t = ev.target;
      if (!t || !t.closest) return;
      var el = t.closest('[data-zhi]');
      if (!el) { clearHL(); return; }
      var zhi = (el.getAttribute('data-zhi') || '').split(',')[0];
      if (!zhi) return;
      highlightZhi(zhi, ZHI2PAL[zhi] || null);
    });
    document.addEventListener('mouseleave', clearHL, true);
  }

  function syncTopBtn() {
    var b = $('totop');
    if (!b) return;
    var sc = (document.scrollingElement || document.documentElement);
    b.classList.toggle('is-on', mode !== 'all' || (sc.scrollTop || 0) > 200);
  }

  var INIT_HASH = '';

  function integrate() {
    INIT_HASH = location.hash || '';
    decorateCards();
    bindLinkage();

    var vp = readViewParams();
    if (vp['print'] === '1') document.body.setAttribute('data-print', '1');

    var on = true;
    try {
      var saved = localStorage.getItem(MOTION_KEY);
      if (saved === '0') on = false;
      if (saved === '1') on = true;
    } catch (e) {}
    if (vp['motion'] === '0') on = false;
    if (vp['motion'] === '1') on = true;
    setMotion(on, true);

    var zone = vp['zone'] || 'all';
    setZone(zone);

    Array.prototype.forEach.call(document.querySelectorAll('.zonenav .zn'), function (b) {
      b.addEventListener('click', function () { setZone(b.getAttribute('data-zone')); });
    });
    /* 单文件版（file://）没有服务端路由，吉凶专页链接不可用 → 隐藏 */
    if (location.protocol === 'file:') {
      var jx = document.querySelector('.zn-jx');
      if (jx) jx.style.display = 'none';
    }

    /* ?hl=午 强制高亮一次（便于演示/自检，不影响交互） */
    if (vp['hl']) setTimeout(function () { highlightZhi(vp['hl'], ZHI2PAL[vp['hl']] || null); }, 60);
    var mb = $('f-motion');
    if (mb) mb.addEventListener('click', function () { setMotion(!motionOn()); });

    var top = $('totop');
    if (top) top.addEventListener('click', function () {
      (document.scrollingElement || document.documentElement).scrollTop = 0;
      window.scrollTo(0, 0);
    });
    window.addEventListener('scroll', syncTopBtn, { passive: true });

    document.addEventListener('keydown', function (ev) {
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
      var tag = (ev.target && ev.target.tagName) || '';
      if (/INPUT|SELECT|TEXTAREA/.test(tag)) return;
      if (ev.key === 'Escape') { setZone('all'); return; }
      if (ev.key === 'm' || ev.key === 'M') { setMotion(!motionOn()); return; }
      if (ev.key === 'j' || ev.key === 'J') { location.href = './jixiong'; return; }
      var map = { '1': 'mingli', '2': 'guazhan', '3': 'xingming', '4': 'fangwei', '5': 'ronghe' };
      if (ev.key === '0') { setZone('all'); return; }
      if (map[ev.key]) setZone(map[ev.key]);
    });

    playIntro();
  }

  document.addEventListener('DOMContentLoaded', function () {
    try { integrate(); } catch (e) { /* 整合层失败不影响排盘 */ }
  });

    document.addEventListener('DOMContentLoaded', function () { applyQuery(); bind(); load(false); });
  } else {
    applyQuery();
    bind();
    load(false);
  }

  /* =====================================================================
     v3：填入即算 · 空态 · 黄历 / 解读 / 评估汇总
     ===================================================================== */

  var DEBOUNCE_MS = 600;
  var dtTimer = null;
  var IN_FLIGHT = false;
  // 关键：integrate()/setZone() 会在 DOMContentLoaded 里先跑并改写 URL，
  // 所以初始查询串必须在这里（脚本求值时）就抓住，否则 ?dt=… 会被抹掉。
  var BOOT_QS = location.search || '';
  // 单文件壳用 file:// 打开时，相对路径没有服务端可依托；指向本机 serve.py
  //（serve.py 已发 Access-Control-Allow-Origin: *）。连不上则保持引导态。
  var API_BASE = (location.protocol === 'file:') ? 'http://127.0.0.1:8765/' : '';

  /* 覆盖版 applyQuery：优先读 BOOT_QS，保证深链一定生效 */
  function applyQuery() {
    var q;
    try { q = new URLSearchParams(BOOT_QS); } catch (e) { return; }
    var map = {
      dt: 'f-dt', lon: 'f-lon', gender: 'f-gender', nums: 'f-nums', ju: 'f-ju',
      mutagen: 'f-mutagen', doujun: 'f-doujun', qimen: 'f-qimen',
      day_divide: 'f-daydivide', year_divide: 'f-yeardivide', threshold: 'f-threshold',
      shan: 'f-shan', xiang: 'f-xiang'
    };
    Object.keys(map).forEach(function (k) {
      var v = q.get(k);
      var el = $(map[k]);
      if (v !== null && v !== '' && el) el.value = v;
    });
    if (q.get('true_solar') === '1' && $('f-truesolar')) $('f-truesolar').checked = true;
    // 手动起卦深链：?yao=6,7,7,8,8,9 → 反解回填面板（初爻在前）
    var yaoRaw = q.get('yao');
    if (yaoRaw) {
      var vals = String(yaoRaw).split(',').map(function (t) { return Math.round(Number(t)); });
      var valid = vals.length === 6 && vals.every(function (t) {
        return t === 6 || t === 7 || t === 8 || t === 9;
      });
      MANUAL_RAW = String(yaoRaw);
      if (valid) {
        MANUAL = vals.slice();
        renderPanel();
      } else {
        // 非法值不静默丢弃：原样带给后端，由后端回 400 + 原文
        MANUAL = null;
      }
    }
    syncThreshold();
  }

  var ART_CARD = {
    '八字': 'card-bazi', '梅花': 'card-meihua', '六爻': 'card-liuyao',
    '紫微': 'card-ziwei', '奇门': 'card-qimen', '大六壬': 'card-liuren',
    '太乙': 'card-taiyi', '玄空飞星': 'card-xuankong'
  };

  /* ---------------- 空态 / 已有盘 两种状态 ---------------- */
  function setEmpty(on) {
    document.body.classList.toggle('is-empty', !!on);
    var em = $('empty-state');
    var main = document.querySelector('main.panes');
    if (em) em.hidden = !on;
    if (main) main.hidden = !!on;
    if (on) {
      Array.prototype.forEach.call(document.querySelectorAll('.panes .card'), function (c) {
        c.classList.remove('is-filled');
        c.removeAttribute('hidden');
        var b = c.querySelector('.card-body');
        if (b) b.innerHTML = '<div class="placeholder">—</div>';
      });
    }
    try { layoutAudit(); } catch (e) {}
  }

  function markFilled() {
    Array.prototype.forEach.call(document.querySelectorAll('.panes .card'), function (c) {
      if (!c.querySelector('.placeholder')) c.classList.add('is-filled');
    });
  }

  function showDirty(on) {
    var d = $('dirty');
    if (d) d.hidden = !on;
  }

  function showOfflineGuide() {
    var g = $('empty-offline');
    if (g) g.hidden = false;
  }

  /* ---------------- 黄历卡 ---------------- */
  function renderAlmanac(d) {
    var al = obj(d['黄历']);
    var body = $('almanac-body');
    if (!body) return;
    // 内核黄历层的真实形状：建除/值神/二十八宿/月建/彭祖百忌 都是对象，
    // 吉神/凶煞/宜/忌 是字符串数组，吉时 是 {时辰,干支,神,吉凶} 数组。
    var jc = obj(al['建除']), zs = obj(al['值神']), xiu = obj(al['二十八宿']);
    var yj = obj(al['月建']), pz = obj(al['彭祖百忌']), cs = obj(al['冲煞']);
    var yi = arr(al['宜']), ji = arr(al['忌']), hrs = arr(al['吉时']);
    var hasData = !!(jc['神'] || zs['神'] || xiu['宿'] || yi.length || hrs.length);
    if (!hasData) {
      if ($('almanac-sub')) $('almanac-sub').textContent = '待接入 · 建除 / 宿 / 宜忌 / 吉时';
      body.innerHTML = '<div class="pending" title="' + esc(S(al['说明'], '')) + '">待接入：内核黄历层尚未返回数据' +
        (al['说明'] ? '<br>' + esc(S(al['说明'])) : '') + '</div>';
      return;
    }

    var sub = [];
    if (al['日期']) sub.push(S(al['日期']));
    if (al['农历']) sub.push(S(al['农历']));
    if (al['日干支']) sub.push('日 ' + S(al['日干支']));
    if (yj['支']) sub.push('月建 ' + S(yj['支']));
    if ($('almanac-sub')) $('almanac-sub').textContent = sub.join(' · ') || '日期与宜忌';

    // 宜忌依据（内核给了逐条来源）
    var yjSrc = obj(al['依据']);
    function srcOf(name) {
      var o = obj(yjSrc[name]);
      var src = arr(o['源']);
      return src.length ? '依据：' + src.map(function (x) { return S(x); }).join(' · ') : '依据：建除 / 宿 / 煞';
    }

    var h = '';
    var badges = [];
    function badge(label, text, cls) {
      if (!text) return;
      badges.push('<span class="tag ' + (cls || '') + '">' + esc(label) + ' <b>' + esc(text) + '</b></span>');
    }
    if (jc['神']) badge('建除', S(jc['神']) + (S(jc['吉凶']) ? '·' + S(jc['吉凶']) : ''));
    if (zs['神']) badge('值神', S(zs['神']) + (S(zs['吉凶']) ? '·' + S(zs['吉凶']) : ''));
    if (xiu['宿']) badge('宿', S(xiu['宿']) + (S(xiu['五行']) ? '·' + S(xiu['五行']) : '') + (S(xiu['吉凶']) ? '·' + S(xiu['吉凶']) : ''));
    if (yj['支']) badge('月建', S(yj['支']) + (S(yj['口径']) ? '（' + S(yj['口径']) + '）' : ''));
    if (badges.length) h += '<div class="alm-badges">' + badges.join('') + '</div>';

    // 宜 / 忌
    if (yi.length || ji.length) {
      function tagRow(list, cls) {
        if (!list.length) return '<span class="alm-tag">—</span>';
        return list.map(function (x, i) {
          return '<span class="alm-tag ' + cls + '" style="animation-delay:' + (i * 30) + 'ms" title="' +
            esc(srcOf(S(x))) + '">' + esc(S(x)) + '</span>';
        }).join('');
      }
      h += '<div class="alm-yj">';
      h += '<div><div class="alm-col-t">宜</div><div class="alm-tags">' + tagRow(yi, 'ok') + '</div></div>';
      h += '<div><div class="alm-col-t">忌</div><div class="alm-tags">' + tagRow(ji, 'bad') + '</div></div>';
      h += '</div>';
    }

    // 吉时：12 时辰条（子→亥），吉时用 --ok 高亮，干支/值神/吉凶 进 title
    if (hrs.length) {
      h += '<div class="alm-hours-t">吉时</div><div class="alm-tags alm-hours-tags">' + hrs.map(function (x, i) {
        var o = obj(x);
        var g = S(o['吉凶'], '');
        var isJi = /吉/.test(g) && !/凶/.test(g);
        return '<span class="alm-tag alrm-h ' + (isJi ? 'ok' : 'dim') + '" style="animation-delay:' + (i * 25) + 'ms" title="' +
          esc(S(o['时辰'], '') + '时 ' + S(o['干支'], '') + ' · ' + S(o['神'], '') + ' · ' + g) + '">' +
          esc(S(o['时辰'], '')) + '</span>';
      }).join('') + '</div>';
    }

    // 吉神 / 凶煞
    var js = arr(al['吉神']), xs = arr(al['凶煞']);
    if (js.length || xs.length) {
      var ln = [];
      if (js.length) ln.push('<b class="ok-t">吉神</b> ' + js.map(function (x) { return S(x); }).join('、'));
      if (xs.length) ln.push('<b class="bad-t">凶煞</b> ' + xs.map(function (x) { return S(x); }).join('、'));
      h += '<div class="alm-foot">' + ln.join(' · ') + '</div>';
    }

    // 冲煞 / 彭祖百忌
    var foot = [];
    if (cs['冲']) foot.push('冲 ' + S(cs['冲']) + (cs['冲支'] ? '(' + S(cs['冲支']) + ')' : ''));
    if (cs['煞方']) foot.push('煞 ' + S(cs['煞方']));
    var pzs = [];
    if (pz['干']) pzs.push(S(pz['干']));
    if (pz['支']) pzs.push(S(pz['支']));
    if (pzs.length) foot.push('彭祖：' + pzs.join('；'));
    if (foot.length) h += '<div class="alm-foot">' + esc(foot.join(' · ')) + '</div>';

    // 口径与「待核实」：折进 title，不占高度
    var kj = obj(al['口径']);
    var wait = arr(kj['待核实']);
    var tip = [];
    if (al['说明']) tip.push(S(al['说明']));
    if (wait.length) tip.push('待核实：' + wait.map(function (x) { return S(x); }).join('、'));
    if (tip.length) h += '<div class="alm-foot alm-tip" title="' + esc(tip.join('\n')) + '">' + esc(tip[0]) + '</div>';

    body.innerHTML = h;
  }

  /* ---------------- 评估汇总卡 ---------------- */
  function renderSummary(d) {
    var ip = obj(d['解读']);
    var list = arr(ip['各术']);
    var sum = obj(ip['汇总']);
    var body = $('summary-body');
    if (!body) return;
    if (!list.length && !Object.keys(sum).length) {
      body.innerHTML = '<div class="pending">待接入：内核解读层（src/wushu/interp.py）尚未返回数据</div>';
      if ($('summary-sub')) $('summary-sub').textContent = '并列，不加权 · 待接入';
      return;
    }
    var h = '';
    if (list.length) {
      h += '<div class="sum-grades">' + list.map(function (x) {
        var o = obj(x);
        var gd = S(o['档位'], '—');
        return '<span class="sum-g g-' + esc(gd) + '"><b>' + esc(S(o['术'], '')) + '</b><span class="v">' + esc(gd) + '</span></span>';
      }).join('') + '</div>';
    }
    var dist = obj(sum['分布']);
    if (Object.keys(dist).length) {
      h += '<div class="sum-line"><b>分布</b> <span class="sum-dist">' + Object.keys(dist).map(function (k) {
        return '<span class="sum-g g-' + esc(k) + '"><b>' + esc(k) + '</b><span class="v">' + esc(S(dist[k])) + '</span></span>';
      }).join('') + '</span></div>';
    }
    if (sum['档位']) h += '<div class="sum-verdict">汇总档位 <b>' + esc(S(sum['档位'])) + '</b> · 此为并列聚合，非加权总分</div>';
    if (sum['口径']) h += '<div class="sum-line" title="' + esc(S(sum['口径'])) + '"><b>口径</b> ' + esc(S(sum['口径'])) + '</div>';
    var co = obj(sum['一致性']);
    var line = [];
    if (arr(co['同向']).length) line.push('<b>同向</b> ' + arr(co['同向']).map(function (x) { return S(x); }).join('、'));
    if (arr(co['分歧']).length) line.push('<b>分歧</b> ' + arr(co['分歧']).map(function (x) { return S(x); }).join('、'));
    if (line.length) h += '<div class="sum-line">' + line.join(' · ') + '</div>';
    if (sum['说明']) h += '<div class="sum-line">' + esc(S(sum['说明'])) + '</div>';
    h += '<div class="sum-note">各术独立断语的并列，不是加权投票；不提供「综合吉凶总分」。传统断语，非预测。</div>';
    var disc = S(d['免责'], '') || S(ip['说明'], '');
    if (disc) h += '<div class="sum-note sum-disc" title="' + esc(disc) + '">' + esc(disc) + '</div>';
    body.innerHTML = h;
    if ($('summary-sub')) $('summary-sub').textContent = '并列，不加权';
  }

  /* ---------------- 各术档位徽标 + 分值条 + 依据 ---------------- */
  function clearGrades() {
    Array.prototype.forEach.call(document.querySelectorAll('.grade-badge, .grade-bar, .grade-src'), function (n) {
      if (n.parentNode) n.parentNode.removeChild(n);
    });
  }

  function renderInterp(d) {
    var ip = obj(d['解读']);
    var list = arr(ip['各术']);
    clearGrades();
    if (!list.length) {
      // 解读层未接入：只放淡淡的占位徽标（不进 card-body，不占高度）
      Object.keys(ART_CARD).forEach(function (art) {
        var card = $(ART_CARD[art]);
        if (!card) return;
        var head = card.querySelector('.card-head');
        if (!head) return;
        var sp = document.createElement('span');
        sp.className = 'grade-badge g-平';
        sp.style.opacity = '.55';
        sp.textContent = '待接入';
        sp.title = '解读层（src/wushu/interp.py）尚未接入';
        head.appendChild(sp);
      });
      return;
    }
    list.forEach(function (x) {
      var o = obj(x);
      var card = $(ART_CARD[S(o['术'], '')] || '');
      if (!card) return;
      var head = card.querySelector('.card-head');
      var body = card.querySelector('.card-body');
      var gd = S(o['档位'], '平');
      if (head) {
        var b = document.createElement('span');
        b.className = 'grade-badge g-' + gd;
        b.textContent = gd;
        b.title = gd === '无评估'
          ? '本术暂无断语条目（内核未给出评估），不是渲染错误'
          : '本术独立断语档位（非全盘加权）';
        head.appendChild(b);
      }
      if (body) {
        // 分值条（-100..100，0 在中心）
        var val = Number(o['分值']);
        if (isFinite(val)) {
          var bar = document.createElement('div');
          bar.className = 'grade-bar';
          var i2 = document.createElement('i');
          var w = Math.min(50, Math.abs(val) / 2);
          i2.style.width = w + '%';
          i2.className = val >= 0 ? 'pos' : 'neg';
          bar.appendChild(i2);
          body.appendChild(bar);
        }
        var items = arr(o['条目']);
        if (items.length) {
          var det = document.createElement('details');
          det.className = 'fold grade-src';
          var sm = document.createElement('summary');
          sm.textContent = '评估依据 ' + items.length + ' 条';
          det.appendChild(sm);
          items.forEach(function (it) {
            var q = obj(it);
            var row = document.createElement('div');
            row.className = 'gs-row';
            row.innerHTML = '<span class="k">' + esc(S(q['项'], '')) + '</span> ' +
              esc(S(q['值'], '')) + ' · ' + esc(S(q['吉凶'], '')) +
              (q['权重'] !== undefined && q['权重'] !== null ? ' · 权重 ' + esc(S(q['权重'])) : '');
            if (q['依据']) row.title = S(q['依据']);
            det.appendChild(row);
          });
          body.appendChild(det);
        }
      }
    });
  }

  /* ---------------- 新的取盘流程（无任何预置数据） ---------------- */
  function load() {
    if (dtTimer) { clearTimeout(dtTimer); dtTimer = null; }
    if (IN_FLIGHT) return;             // 同一次输入只发一个 /api/pan
    hideBar();
    var dt = ($('f-dt').value || '').trim();
    if (!dt) {
      CURRENT = null;
      setEmpty(true);
      setSource('等待输入');
      return;
    }
    setSource('推演中…');
    IN_FLIGHT = true;
    var done = function (data, ok) {
      IN_FLIGHT = false;
      CURRENT = data;
      setEmpty(false);
      paint(data);
      markFilled();
      setSource('/api/pan 实时推演', ok);
      if (ok) syncUrl();
      showDirty(false);
    };
    fetch('api/pan?' + formQuery(), { cache: 'no-store' })
      .then(function (r) {
        return r.json().catch(function () { return { error: 'HTTP ' + r.status + '（响应不是 JSON）' }; })
          .then(function (j) {
            if (!r.ok) {
              var msg = (j && j.error) || ('HTTP ' + r.status);
              var m = new Error(msg);
              m.inputError = /^输入错误/.test(String(msg));
              throw m;
            }
            return j;
          });
      })
      .then(function (j) { done(j, true); })
      .catch(function (e) {
        IN_FLIGHT = false;
        if (e && e.inputError) {
          setSource(CURRENT ? '上次结果（本次输入有误）' : '输入错误');
          showBar('error', '输入错误', e.message.replace(/^输入错误：/, ''));
          return;
        }
        // 连不上推演服务：不伪造任何数据，回空态 + 引导
        CURRENT = null;
        setEmpty(true);
        showOfflineGuide();
        setSource('未连接推演服务');
        showBar('info', '未连接推演服务', '请运行 python web/serve.py --port 8765，然后用本机地址打开页面。');
      });
  }

  /* ---------------- 总装（含新卡） ---------------- */
  function paint(d) {
    renderCore(d);
    renderCaliber(d);
    guarded('bazi', function () { renderBazi(d); });
    guarded('meihua', function () { renderMeihua(d); });
    guarded('liuyao', function () { renderLiuyao(d); });
    guarded('ziwei', function () { renderZiwei(d); });
    guarded('qimen', function () { renderQimen(d); });
    guarded('liuren', function () { renderLiuRen(d); });
    guarded('taiyi', function () { renderTaiyi(d); });
    guarded('xuankong', function () { renderXuankong(d); });
    guarded('almanac', function () { renderAlmanac(d); });
    guarded('summary', function () { renderSummary(d); });
    guarded('checks', function () { renderChecks(d); });
    guarded('resonance', function () { renderResonance(d); });
    guarded('wuxing', function () { renderWuxing(d); });
    guarded('timeline', function () { renderTimeline(d); });
    try { renderInterp(d); } catch (e) {}
    try { playIntro(); playUpdate(); } catch (e) {}
    layoutAudit();
  }

  /* ---------------- 填入即算的交互接线 ---------------- */
  function copyCmd() {
    var el = $('f-cmd');
    var txt = el ? el.textContent : 'python web/serve.py --port 8765';
    var ok = function () { showBar('info', '已复制', txt); };
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(ok, ok);
        return;
      }
    } catch (e) {}
    try {
      var ta = document.createElement('textarea');
      ta.value = txt; document.body.appendChild(ta); ta.select();
      document.execCommand('copy'); document.body.removeChild(ta); ok();
    } catch (e2) {}
  }

  document.addEventListener('DOMContentLoaded', function () {
    // 任一输入变化 → Dirty 提示 + 停手 600ms 自动推演（不自动生成默认时刻）
    ['f-dt', 'f-lon', 'f-gender', 'f-nums', 'f-ju', 'f-truesolar'].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      var ev = (el.tagName === 'SELECT' || el.type === 'checkbox') ? 'change' : 'input';
      el.addEventListener(ev, function () {
        showDirty(true);
        if (dtTimer) clearTimeout(dtTimer);
        dtTimer = setTimeout(function () {
          dtTimer = null;
          if (($('f-dt').value || '').trim()) load();
        }, DEBOUNCE_MS);
      });
    });
    var cp = $('f-copy');
    if (cp) cp.addEventListener('click', copyCmd);
    // 首屏：不预填任何时刻，只有深链带 dt 才自动推演一次
    applyQuery();
    // file:// 直开必然没有服务端：直接亮出「未连接推演服务」引导，不伪造任何数据
    if (location.protocol === 'file:') {
      showOfflineGuide();                       // 先按「未连接」摆好，探活成功再收起
      fetch(API_BASE + 'api/pan?dt=', { cache: 'no-store' }).then(function (r) {
        if (r.status === 400) {                 // 400 输入错误 == 服务活着
          var g = $('empty-offline');
          if (g) g.hidden = true;
        }
        return r.text();
      }).catch(function () { /* 连不上：保持引导态，不伪造数据 */ });
    }
    if (!(($('f-dt').value || '').trim())) {
      setEmpty(true);
      setSource('等待输入');
    } else if (!CURRENT) {
      load();
    }
  });

})();
