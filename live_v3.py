"""Monitor Early Warning (Replay): pemutaran ulang hasil eksperimen yang berjalan sepenuhnya di browser.

Python mengirim data hasil eksperimen sekali (JSON); animasi dihitung JavaScript dengan requestAnimationFrame,
sehingga server tidak perlu rerun setiap bulan. Grafik digambar dengan SVG murni tanpa pustaka eksternal.
"""
from __future__ import annotations

import json

import streamlit.components.v1 as components

from ui import icon

TEMPLATE = r"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root{--ink:#14213d;--muted:#5b6b82;--line:#e4e9f1;--bg:#f3f6fb;--blue:#1b64be;--red:#d93025;--green:#0f9d58;--violet:#7b3fe4}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);font-family:'Plus Jakarta Sans',system-ui,-apple-system,'Segoe UI',sans-serif;color:var(--ink);overflow:hidden}
.panel{background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:0 2px 12px rgba(20,33,61,.05)}
/* kontrol */
.ctrl{display:flex;align-items:center;gap:14px;padding:14px 18px;margin-bottom:14px}
.btn{border:0;border-radius:12px;height:42px;padding:0 16px;font:700 14px inherit;font-family:inherit;cursor:pointer;display:flex;align-items:center;gap:8px;
  transition:transform .15s,box-shadow .2s,background .2s}
.btn:hover{transform:translateY(-1px)}
.btn.primary{background:linear-gradient(135deg,#1b64be,#2f8cff);color:#fff;box-shadow:0 6px 16px rgba(27,100,190,.3);min-width:112px;justify-content:center}
.btn.ghost{background:#f1f4f9;color:var(--ink)}
.btn svg{width:18px;height:18px;fill:currentColor}
.seg{display:flex;background:#f1f4f9;border-radius:12px;padding:4px}
.seg button{border:0;background:transparent;border-radius:9px;padding:7px 11px;font:600 13px inherit;font-family:inherit;color:var(--muted);cursor:pointer;transition:all .2s}
.seg button.on{background:#fff;color:var(--blue);box-shadow:0 1px 4px rgba(20,33,61,.12)}
.live{display:inline-flex;align-items:center;gap:8px;font:800 11px inherit;font-family:inherit;letter-spacing:.1em;padding:5px 11px;border-radius:999px;
  background:#f1f4f9;color:var(--muted);transition:all .3s}
.live i{width:8px;height:8px;border-radius:50%;background:currentColor}
.live.on{background:rgba(217,48,37,.1);color:var(--red)}
.live.on i{animation:pulse 1.4s infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(217,48,37,.6)}70%{box-shadow:0 0 0 9px rgba(217,48,37,0)}100%{box-shadow:0 0 0 0 rgba(217,48,37,0)}}
.tl{flex:1;display:flex;flex-direction:column;gap:6px;min-width:200px}
.tlhead{display:flex;justify-content:space-between;align-items:baseline}
.mo{font-size:20px;font-weight:800;letter-spacing:-.01em;transition:opacity .25s}
.cnt{font-size:12px;color:var(--muted)}
input[type=range]{-webkit-appearance:none;appearance:none;width:100%;height:8px;border-radius:999px;outline:none;cursor:pointer;
  background:linear-gradient(90deg,#2f8cff,#7b3fe4) 0/var(--p,0%) 100% no-repeat,#e8edf4}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:18px;height:18px;border-radius:50%;background:#fff;border:3px solid #1b64be;box-shadow:0 2px 6px rgba(0,0,0,.2)}
input[type=range]::-moz-range-thumb{width:14px;height:14px;border-radius:50%;background:#fff;border:3px solid #1b64be}
.years{display:flex;justify-content:space-between;font-size:11px;color:var(--muted);padding:0 2px}
/* kartu aplikasi */
.apps{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:14px}
.appc{padding:14px 16px;border-top:4px solid var(--c);transition:box-shadow .5s,transform .5s}
.appc.alert{box-shadow:0 0 0 3px rgba(217,48,37,.18),0 12px 26px rgba(217,48,37,.12);transform:translateY(-2px)}
.appc.rel{box-shadow:0 0 0 3px rgba(27,100,190,.16),0 12px 26px rgba(27,100,190,.10)}
.hd{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.nm{font-weight:800}
.pill{font-size:10.5px;font-weight:800;letter-spacing:.06em;padding:3px 9px;border-radius:999px;transition:all .35s}
.pill.ok{background:#e6f4ea;color:#137333}.pill.warn{background:#fce8e6;color:#c5221f}.pill.rel{background:#e8f0fe;color:#1a56b8}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.k{font-size:11px;color:var(--muted);font-weight:600}
.x{font-size:20px;font-weight:800;font-variant-numeric:tabular-nums;letter-spacing:-.01em}
.dl{font-size:11.5px;font-weight:700;font-variant-numeric:tabular-nums}
.up{color:var(--green)}.down{color:var(--red)}.flat{color:var(--muted)}
.spark{height:30px;margin-top:8px}
/* grafik + feed */
.main{display:grid;grid-template-columns:2.15fr 1fr;gap:14px;margin-bottom:14px}
.chart{padding:12px 14px 6px;position:relative}
.ctitle{font-size:13px;font-weight:700;color:var(--muted);margin:2px 4px}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink);margin:2px 4px 0}
.legend span{display:flex;align-items:center;gap:6px}
.legend b{width:16px;height:3px;border-radius:2px;display:inline-block}
svg text{font-family:inherit}
.mk{transform-box:fill-box;transform-origin:center;transform:scale(0);transition:transform .45s cubic-bezier(.34,1.56,.64,1)}
.mk.show{transform:scale(1)}
.rl{opacity:0;transition:opacity .6s}.rl.show{opacity:1}
.feedp{padding:14px 14px 10px;display:flex;flex-direction:column}
.fh{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px}
.fh b{font-size:16px;font-weight:800}.fh span{font-size:12px;color:var(--muted)}
.feed{display:flex;flex-direction:column;gap:9px;overflow:hidden;position:relative;flex:1;max-height:470px}
.ev{border:1px solid var(--line);border-left:4px solid var(--c);border-radius:12px;padding:9px 11px;background:#fff;
  animation:drop .55s cubic-bezier(.22,1,.36,1) both;transition:opacity .4s}
.ev.old{opacity:.72}
@keyframes drop{from{opacity:0;transform:translateY(-14px) scale(.98);max-height:0}to{opacity:1;transform:none;max-height:200px}}
.ev .h{display:flex;justify-content:space-between;gap:8px;font-weight:700;font-size:13px}
.ti{display:flex;gap:8px;align-items:flex-start}
.evi{flex:none;width:24px;height:24px;border-radius:7px;display:flex;align-items:center;justify-content:center;color:var(--c);background:color-mix(in srgb,var(--c) 12%,#fff);margin-top:-2px}
.evi svg{width:14px;height:14px}
.ev .m{font-size:11px;color:var(--muted);white-space:nowrap}
.ev .b{font-size:12px;color:#33415c;margin-top:3px;line-height:1.45}
.tag{font-size:9.5px;font-weight:800;background:var(--c);color:#fff;border-radius:6px;padding:1px 6px;margin-left:6px;vertical-align:1px}
.empty{font-size:13px;color:var(--muted);text-align:center;padding:26px 10px;border:1px dashed var(--line);border-radius:12px}
/* balapan topik */
.race{padding:14px 18px 16px}
.rh{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:10px;flex-wrap:wrap}
.rh b{font-size:15px;font-weight:800}
.bars{position:relative}
.row{position:absolute;left:0;right:0;height:30px;display:flex;align-items:center;gap:10px;transition:top .7s cubic-bezier(.22,1,.36,1)}
.lab{width:290px;flex:none;text-align:right;font-size:12.5px;color:#33415c;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.trk{flex:1;height:22px;position:relative}
.bar{height:100%;border-radius:7px;min-width:2px;background:var(--c)}
.val{position:absolute;top:2px;font-size:12px;font-weight:700;font-variant-numeric:tabular-nums;padding-left:7px}
.note{font-size:11.5px;color:var(--muted);margin-top:6px}
</style></head><body>
<div class="panel ctrl">
  <button class="btn primary" id="play"></button>
  <button class="btn ghost" id="reset" title="Ulang dari Januari 2023"><svg viewBox="0 0 24 24"><path d="M12 5V2L7 6l5 4V7c3.3 0 6 2.7 6 6s-2.7 6-6 6-6-2.7-6-6H4c0 4.4 3.6 8 8 8s8-3.6 8-8-3.6-8-8-8z"/></svg>Ulang</button>
  <div class="seg" id="speed"></div>
  <div class="tl">
    <div class="tlhead"><span class="mo" id="mo"></span><span><span class="live" id="live"><i></i><span id="livet"></span></span>
      <span class="cnt" id="cnt"></span></span></div>
    <input type="range" id="scrub" min="0" step="0.001">
    <div class="years" id="years"></div>
  </div>
</div>
<div class="apps" id="apps"></div>
<div class="main">
  <div class="panel chart"><div class="legend" id="legend"></div><svg id="svg" width="100%"></svg></div>
  <div class="panel feedp"><div class="fh"><b>Umpan peringatan</b><span>terbaru di atas</span></div><div class="feed" id="feed"></div></div>
</div>
<div class="panel race"><div class="rh"><b id="rtitle"></b><div class="seg" id="rapp"></div></div><div class="bars" id="bars"></div>
  <div class="note">Panjang batang = % ulasan bulanan pada 6 topik terbesar; urutan berubah mengikuti proporsi.</div></div>
<script>
const D = __DATA__;
const ICONS = __ICONS__;
const N = D.months.length, A = D.apps;
const fmt = (v, nd=0) => v.toLocaleString('id-ID', {minimumFractionDigits: nd, maximumFractionDigits: nd});
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ease = x => x < .5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2;
// Nilai "menahan" di bulan berjalan lalu meluncur ke bulan berikutnya pada 35% akhir tiap bulan.
const glide = (arr, t) => { const m = Math.floor(t), f = t - m; if (m >= N-1) return arr[N-1];
  const g = ease(clamp((f - .65)/.35, 0, 1)); return arr[m] + (arr[m+1] - arr[m]) * g; };
const monthAt = t => Math.min(N-1, Math.floor(t + 1e-6));

let t = 0, playing = false, speed = 1, last = null, appSel = 0, curM = -1;
const SEC_PER_MONTH = 1.6;

// ---------- kontrol
const $ = id => document.getElementById(id);
const ICON_PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>Putar';
const ICON_PAUSE = '<svg viewBox="0 0 24 24"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>Jeda';
function setPlaying(p){ playing = p; if (p && t >= N-1) t = 0; $('play').innerHTML = p ? ICON_PAUSE : ICON_PLAY;
  $('live').classList.toggle('on', p); $('livet').textContent = p ? 'MEMUTAR' : 'DIJEDA'; last = null; }
$('play').onclick = () => setPlaying(!playing);
$('reset').onclick = () => { t = 0; curM = -1; rebuildFeed(); setPlaying(true); };
[.5, 1, 2, 4].forEach(s => { const b = document.createElement('button'); b.textContent = s.toString().replace('.', ',') + '×';
  b.onclick = () => { speed = s; [...$('speed').children].forEach(c => c.classList.toggle('on', c === b)); };
  if (s === 1) b.classList.add('on'); $('speed').appendChild(b); });
const scrub = $('scrub'); scrub.max = N - 1;
scrub.oninput = () => { t = +scrub.value; last = null; };
document.addEventListener('keydown', e => { if (e.code === 'Space') { e.preventDefault(); setPlaying(!playing); } });
$('years').innerHTML = D.years.map(y => `<span>${y}</span>`).join('');

// ---------- kartu aplikasi
$('apps').innerHTML = A.map((a, i) => `<div class="panel appc" id="ac${i}" style="--c:${a.color}">
  <div class="hd"><span class="nm">${a.name}</span><span class="pill ok" id="pl${i}">NORMAL</span></div>
  <div class="stats">
   <div><div class="k">Ulasan</div><div class="x" id="n${i}"></div><div class="dl" id="dn${i}"></div></div>
   <div><div class="k">Rating</div><div class="x" id="s${i}"></div><div class="dl" id="ds${i}"></div></div>
   <div><div class="k">Score ≤ 2</div><div class="x" id="g${i}"></div><div class="dl" id="dg${i}"></div></div>
  </div><svg class="spark" id="sp${i}" width="100%" viewBox="0 0 300 30" preserveAspectRatio="none"></svg></div>`).join('');
function delta(el, v, nd, goodUp, suf){ const e = $(el);
  if (Math.abs(v) < Math.pow(10, -nd)/2) { if (e.textContent !== '±0' + suf) { e.className = 'dl flat'; e.textContent = '±0' + suf; } return; }
  const c = 'dl ' + ((v > 0) === goodUp ? 'up' : 'down'), txt = (v > 0 ? '▲ ' : '▼ ') + fmt(Math.abs(v), nd) + suf;
  if (e.className !== c) e.className = c; if (e.textContent !== txt) e.textContent = txt; }

// ---------- grafik SVG (dibangun ulang saat lebar berubah agar teks tidak mengecil)
const svg = $('svg'), NS = 'http://www.w3.org/2000/svg';
const H = 440, PL = 52, PR = 18, P1 = [34, 245], P2 = [292, 408];
let W = 900, X, clipR, nowL, paths, heads, mkEls, relEls, Y1s, Y2s;
const VMAX = Math.ceil(Math.max(...A.flatMap(a => a.n)) * 1.08 / 500) * 500;
const Y1 = v => P1[1] - (P1[1] - P1[0]) * v / VMAX, Y2 = v => P2[1] - (P2[1] - P2[0]) * v / 100;
const el = (tag, attrs, parent=svg) => { const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; };
// Catmull-Rom -> Bezier agar garis mengalir halus
function smooth(pts){ let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) { const p0 = pts[i-1] || pts[i], p1 = pts[i], p2 = pts[i+1], p3 = pts[i+2] || p2;
    const c1 = [p1[0] + (p2[0]-p0[0])/6, p1[1] + (p2[1]-p0[1])/6], c2 = [p2[0] - (p3[0]-p1[0])/6, p2[1] - (p3[1]-p1[1])/6];
    d += ` C${c1[0]},${c1[1]} ${c2[0]},${c2[1]} ${p2[0]},${p2[1]}`; } return d; }
function buildChart(){
  W = Math.max(520, svg.parentElement.clientWidth - 28); render.lastM = undefined;
  svg.innerHTML = ''; svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('width', W); svg.setAttribute('height', H);
  X = i => PL + (W - PL - PR) * i / (N - 1);
  const defs = el('defs', {});
  const clip = el('clipPath', {id: 'reveal'}, defs); clipR = el('rect', {x: 0, y: 0, width: PL, height: H}, clip);
  A.forEach((a, i) => { const g = el('linearGradient', {id: 'gr' + i, x1: 0, y1: 0, x2: 0, y2: 1}, defs);
    el('stop', {offset: '0%', 'stop-color': a.color, 'stop-opacity': .22}, g); el('stop', {offset: '100%', 'stop-color': a.color, 'stop-opacity': 0}, g); });
  for (let k = 0; k <= 4; k++) { const v = VMAX * k / 4, y = Y1(v);
    el('line', {x1: PL, x2: W - PR, y1: y, y2: y, stroke: '#eef1f6'});
    el('text', {x: PL - 8, y: y + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#8a97ab'}).textContent = fmt(v); }
  for (let k = 0; k <= 2; k++) { const v = 50 * k, y = Y2(v);
    el('line', {x1: PL, x2: W - PR, y1: y, y2: y, stroke: '#eef1f6'});
    el('text', {x: PL - 8, y: y + 4, 'text-anchor': 'end', 'font-size': 11, fill: '#8a97ab'}).textContent = v + '%'; }
  el('text', {x: PL, y: P1[0] - 14, 'font-size': 12.5, 'font-weight': 700, fill: '#5b6b82'}).textContent = 'Volume ulasan bersih per bulan';
  el('text', {x: PL, y: P2[0] - 14, 'font-size': 12.5, 'font-weight': 700, fill: '#5b6b82'}).textContent = 'Proksi ketidakpuasan (% score ≤ 2)';
  D.months.forEach((m, i) => { if (m.endsWith('-01') || m.endsWith('-07')) {
    el('line', {x1: X(i), x2: X(i), y1: P2[1], y2: P2[1] + 5, stroke: '#c5cedb'});
    el('text', {x: X(i), y: P2[1] + 19, 'text-anchor': 'middle', 'font-size': 11, fill: '#8a97ab'}).textContent = D.short[i]; } });
  // label versi berselang-seling 3 baris menurut urutan waktu agar rilis yang berdekatan tidak bertumpuk
  const rank = new Map(D.releases.map((r, j) => [r, j]).sort((p, q) => p[0].i - q[0].i).map(([r], j) => [r, j]));
  relEls = D.releases.map(r => { const g = el('g', {class: 'rl'}), k = rank.get(r) % 3 + 1;
    el('line', {x1: X(r.i), x2: X(r.i), y1: P1[0], y2: P2[1], stroke: A[r.app].color, 'stroke-width': 1.3, 'stroke-dasharray': '3 4', opacity: .7}, g);
    el('text', {x: X(r.i) + 4, y: P1[0] + 10 + 12 * (k - 1), 'font-size': 10, fill: A[r.app].color, 'font-weight': 700}, g).textContent = 'v' + r.v;
    return [r.i, g]; });
  const content = el('g', {'clip-path': 'url(#reveal)'});
  paths = A.map((a, i) => { const p1 = a.n.map((v, k) => [X(k), Y1(v)]), p2 = a.neg.map((v, k) => [X(k), Y2(v)]);
    el('path', {d: smooth(p1) + ` L${X(N-1)},${P1[1]} L${X(0)},${P1[1]} Z`, fill: `url(#gr${i})`}, content);
    const l1 = el('path', {d: smooth(p1), fill: 'none', stroke: a.color, 'stroke-width': 2.6, 'stroke-linecap': 'round'}, content);
    const l2 = el('path', {d: smooth(p2), fill: 'none', stroke: a.color, 'stroke-width': 2.2, 'stroke-linecap': 'round'}, content);
    return [l1, l2]; });
  mkEls = [];
  A.forEach((a, i) => a.z.forEach((z, k) => { if (z >= D.zthr) { const g = el('g', {class: 'mk'});
    el('circle', {cx: X(k), cy: Y1(a.n[k]), r: 9, fill: 'rgba(217,48,37,.14)'}, g);
    el('circle', {cx: X(k), cy: Y1(a.n[k]), r: 4.5, fill: '#d93025', stroke: '#fff', 'stroke-width': 1.5}, g); mkEls.push([k, g]); } }));
  nowL = el('line', {y1: P1[0] - 4, y2: P2[1], stroke: '#1b64be', 'stroke-width': 1, opacity: .35});
  heads = A.map(a => [el('circle', {r: 11, fill: a.color, opacity: .16}),
                      el('circle', {r: 4.8, fill: a.color, stroke: '#fff', 'stroke-width': 2})]);
  Y1s = A.map(a => a.n.map(Y1)); Y2s = A.map(a => a.neg.map(Y2));
}
buildChart();
let rz; window.addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(buildChart, 150); });
// y pada kurva yang sama dengan smooth(): Bezier kubik per segmen, parameter u = pecahan bulan
function curveY(ys, t){ const m = Math.min(N - 2, Math.floor(t)), u = clamp(t - m, 0, 1);
  const p0 = ys[m-1] ?? ys[m], p1 = ys[m], p2 = ys[m+1], p3 = ys[m+2] ?? p2;
  const c1 = p1 + (p2 - p0)/6, c2 = p2 - (p3 - p1)/6, v = 1 - u;
  return v*v*v*p1 + 3*v*v*u*c1 + 3*v*u*u*c2 + u*u*u*p2; }
const setT = (id, txt) => { const e = $(id); if (e.textContent !== txt) e.textContent = txt; };
$('legend').innerHTML = A.map(a => `<span><b style="background:${a.color}"></b>${a.name}</span>`).join('') +
  '<span><b style="background:#d93025;width:9px;height:9px;border-radius:50%"></b>Bulan anomali (z kausal ≥ 1,5)</span>' +
  '<span><b style="background:repeating-linear-gradient(90deg,#1b64be 0 3px,transparent 3px 6px)"></b>Rilis kritis</span>';

// ---------- sparkline kartu
const SPK = [];
A.forEach((a, i) => { const s = $('sp' + i), mx = Math.max(...a.n);
  const pts = a.n.map((v, k) => [300 * k / (N-1), 28 - 26 * v / mx]);
  s.innerHTML = `<path d="${smooth(pts)}" fill="none" stroke="${a.color}" stroke-width="1.6" opacity=".35"/>
    <path id="spl${i}" d="${smooth(pts)}" fill="none" stroke="${a.color}" stroke-width="2"/>
    <circle id="spd${i}" r="3" fill="${a.color}"/>`;
  const pl = $('spl' + i), L = pl.getTotalLength(); pl.style.strokeDasharray = L; pl.dataset.L = L; SPK[i] = pts.map(p => p[1]); });

// ---------- umpan peristiwa
const KIND = {anomali: ['#d93025', ICONS.activity], rilis: ['#1b64be', ICONS.package], sistemik: ['#7b3fe4', ICONS.link]};
const esc = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
function evHtml(e, isNew){ const [c, ic] = KIND[e.kind];
  return `<div class="ev${isNew ? '' : ' old'}" style="--c:${c}"><div class="h"><span class="ti"><span class="evi">${ic}</span><span>${esc(e.title)}${isNew ? '<span class="tag">BARU</span>' : ''}</span></span>
    <span class="m">${D.full[e.i]}</span></div><div class="b">${esc(e.body)}</div></div>`; }
function rebuildFeed(){ const m = monthAt(t), past = D.events.filter(e => e.i <= m).reverse().slice(0, 7);
  $('feed').innerHTML = past.length ? past.map(e => evHtml(e, e.i === m)).join('')
    : '<div class="empty">Belum ada peringatan.<br>Tekan <b>Putar</b> untuk memulai replay.</div>'; }
function stepFeed(m){ // tambahkan peristiwa bulan baru di atas dengan animasi jatuh
  const feed = $('feed'), news = D.events.filter(e => e.i === m);
  [...feed.querySelectorAll('.ev')].forEach(x => { x.classList.add('old'); const tg = x.querySelector('.tag'); if (tg) tg.remove(); });
  if (!news.length) return; const em = feed.querySelector('.empty'); if (em) em.remove();
  news.slice().reverse().forEach(e => feed.insertAdjacentHTML('afterbegin', evHtml(e, true)));
  while (feed.children.length > 7) feed.lastElementChild.remove(); }

// ---------- balapan topik
function buildRace(){ const a = A[appSel];
  $('bars').style.height = (a.topics.length * 36) + 'px';
  $('bars').innerHTML = a.topics.map((tp, k) => `<div class="row" id="rw${k}"><div class="lab" title="${esc(tp.label)}">${esc(tp.label)}</div>
    <div class="trk"><div class="bar" id="br${k}" style="--c:${a.color}"></div><span class="val" id="bv${k}"></span></div></div>`).join('');
  [...$('rapp').children].forEach((c, k) => c.classList.toggle('on', k === appSel)); }
A.forEach((a, k) => { const b = document.createElement('button'); b.textContent = a.name; b.onclick = () => { appSel = k; buildRace(); };
  $('rapp').appendChild(b); });
const TMAX = A.map(a => Math.max(...a.topics.flatMap(tp => tp.share)) * 1.12);

// ---------- render per frame
function render(){
  const m = monthAt(t);
  if (m !== curM) { if (curM >= 0 && m === curM + 1) stepFeed(m); else rebuildFeed(); curM = m;
    $('mo').textContent = D.full[m]; $('cnt').textContent = ` bulan ${m + 1} dari ${N}`; }
  scrub.value = t; scrub.style.setProperty('--p', (100 * t / (N - 1)) + '%');
  const xt = X(clamp(t, 0, N - 1));
  clipR.setAttribute('width', xt + 1); nowL.setAttribute('x1', xt); nowL.setAttribute('x2', xt);
  A.forEach((a, i) => {
    const tc = clamp(t, 0, N - 1), yv = curveY(Y1s[i], tc);
    heads[i][0].setAttribute('cx', xt); heads[i][0].setAttribute('cy', yv); heads[i][1].setAttribute('cx', xt); heads[i][1].setAttribute('cy', yv);
    if (!heads[i][2]) heads[i][2] = el('circle', {r: 4, fill: a.color, stroke: '#fff', 'stroke-width': 1.8});
    heads[i][2].setAttribute('cx', xt); heads[i][2].setAttribute('cy', curveY(Y2s[i], tc));
    const n = glide(a.n, t), s = glide(a.score, t), g = glide(a.neg, t), mp = Math.max(0, m - 1);
    setT('n' + i, fmt(Math.round(n))); setT('s' + i, fmt(s, 2)); setT('g' + i, fmt(g, 1) + '%');
    delta('dn' + i, m ? 100 * (a.n[m] - a.n[mp]) / a.n[mp] : 0, 0, false, '%');
    delta('ds' + i, m ? a.score[m] - a.score[mp] : 0, 2, true, '');
    delta('dg' + i, m ? a.neg[m] - a.neg[mp] : 0, 1, false, ' pp');
    const pill = $('pl' + i), card = $('ac' + i), anom = a.z[m] >= D.zthr, rel = D.releases.some(r => r.app === i && r.i === m);
    const cls = anom ? 'warn' : rel ? 'rel' : 'ok';
    if (pill.dataset.c !== cls) { pill.dataset.c = cls; pill.className = 'pill ' + cls;
      pill.textContent = anom ? 'WASPADA · LONJAKAN' : rel ? 'RILIS BARU' : 'NORMAL';
      card.classList.toggle('alert', anom); card.classList.toggle('rel', !anom && rel); }
    const pl = $('spl' + i), L = +pl.dataset.L; pl.style.strokeDashoffset = L * (1 - t / (N - 1));
    const dot = $('spd' + i); dot.setAttribute('cx', 300 * tc / (N - 1)); dot.setAttribute('cy', curveY(SPK[i], tc));
  });
  if (m !== render.lastM) { render.lastM = m; mkEls.forEach(([k, g]) => g.classList.toggle('show', m >= k));
    relEls.forEach(([k, g]) => g.classList.toggle('show', m >= k)); }
  // balapan topik
  const a = A[appSel], vals = a.topics.map(tp => glide(tp.share, t));
  const order = vals.map((v, k) => [v, k]).sort((p, q) => q[0] - p[0]);
  order.forEach(([v, k], r) => { const rw = $('rw' + k), top = (r * 36) + 'px'; if (rw.style.top !== top) rw.style.top = top;
    const w = (100 * v / TMAX[appSel]).toFixed(2) + '%'; $('br' + k).style.width = w; $('bv' + k).style.left = w; setT('bv' + k, fmt(v, 1) + '%'); });
  setT('rtitle', `Komposisi topik · ${a.name} · ${D.full[m]}`);
}
function loop(ts){
  if (playing) { if (last !== null) { const dt = Math.min(.1, (ts - last)/1000); t += dt * speed / SEC_PER_MONTH;
      if (t >= N - 1) { t = N - 1; setPlaying(false); } } last = ts; }
  render(); requestAnimationFrame(loop); }
t = D.start || 0; buildRace(); setPlaying(D.autoplay); rebuildFeed(); requestAnimationFrame(loop);
</script></body></html>"""


def render(payload: dict, height: int = 1240) -> None:
    icons = {k: icon(k, 14) for k in ("activity", "package", "link")}
    html = (TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False))
            .replace("__ICONS__", json.dumps(icons)))
    components.html(html, height=height, scrolling=False)
