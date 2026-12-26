"""Lapisan tampilan dasbor: tema CSS, header halaman, kartu KPI, judul seksi, dan umpan peristiwa.

Semua komponen hanya menata tampilan; angka tetap dihitung di streamlit_app.py dari tabel hasil eksperimen.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

CSS = """
:root{--navy:#0b1f3a;--blue:#1b64be;--sky:#2f8cff;--ink:#14213d;--muted:#5b6b82;--line:#e4e9f1;--bg:#f3f6fb;
      --red:#d93025;--green:#0f9d58;--violet:#7b3fe4;}
.stApp{background:var(--bg);}
[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:1.6rem;padding-bottom:3rem;max-width:1360px;}
@keyframes fadeUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes slideIn{from{opacity:0;transform:translateX(14px)}to{opacity:1;transform:none}}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(255,90,90,.75)}70%{box-shadow:0 0 0 9px rgba(255,90,90,0)}100%{box-shadow:0 0 0 0 rgba(255,90,90,0)}}

/* ---------- sidebar */
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0b1f3a 0%,#11305f 100%);border-right:none;}
[data-testid="stSidebarHeader"]{padding:.6rem 1rem 0 !important;height:2.4rem !important;min-height:0 !important;margin:0 !important}
[data-testid="stSidebarUserContent"]{padding-top:0 !important}
section[data-testid="stSidebar"] *{color:#d6e2f5;}
section[data-testid="stSidebar"] hr{border-color:rgba(255,255,255,.12);}
.brand{display:flex;gap:12px;align-items:center;margin:0 0 4px}
.brand .logo{width:54px;height:54px;flex:none}
.brand .logo img{width:100%;height:100%;object-fit:contain;display:block}
.brand .name{font-weight:800;font-size:1.02rem;color:#fff !important;line-height:1.2}
.brand .sub{font-size:.74rem;opacity:.7}
.navlabel{font-size:.7rem;letter-spacing:.12em;text-transform:uppercase;opacity:.55;margin:18px 0 6px}
section[data-testid="stSidebar"] [role="radiogroup"]{gap:2px;width:100%;}
section[data-testid="stSidebar"] [role="radiogroup"] label{align-self:stretch;}
section[data-testid="stSidebar"] [role="radiogroup"] label{padding:.55rem .8rem;border-radius:10px;width:100%;
  transition:background .18s ease;cursor:pointer;margin:0}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:rgba(255,255,255,.07);}
section[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"]{background:rgba(255,255,255,.13);
  box-shadow:inset 3px 0 0 #5fb0ff;}
section[data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] p{color:#fff !important;font-weight:700;}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child:not([data-testid]){display:none;}
.side-note{font-size:.74rem;line-height:1.5;opacity:.7}

/* ---------- hero */
.hero{position:relative;overflow:hidden;color:#fff;border-radius:22px;padding:26px 32px 22px;margin:0 0 20px;
  background:linear-gradient(120deg,#0b1f3a 0%,#1b64be 58%,#2f8cff 100%);box-shadow:0 14px 34px rgba(11,31,58,.20);
  animation:fadeUp .45s ease both}
.hero:before{content:"";position:absolute;right:-70px;top:-90px;width:300px;height:300px;border-radius:50%;
  background:radial-gradient(circle,rgba(255,255,255,.20),transparent 68%)}
.hero:after{content:"";position:absolute;right:140px;bottom:-120px;width:240px;height:240px;border-radius:50%;
  background:radial-gradient(circle,rgba(123,63,228,.35),transparent 70%)}
.hero .eyebrow{font-size:.74rem;letter-spacing:.14em;text-transform:uppercase;opacity:.75;font-weight:700}
.hero .t{font-size:2.05rem;font-weight:800;letter-spacing:-.02em;line-height:1.15;margin:.25rem 0 .35rem}
.hero .s{font-size:.95rem;opacity:.88;max-width:900px;margin:0 0 .8rem}
.chip{display:inline-block;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.24);
  padding:3px 11px;border-radius:999px;font-size:.76rem;margin:0 6px 4px 0;backdrop-filter:blur(4px)}
.live{display:inline-flex;align-items:center;gap:8px;background:rgba(217,48,37,.92);color:#fff;font-weight:800;
  font-size:.72rem;letter-spacing:.1em;padding:4px 12px;border-radius:999px;margin-left:10px;vertical-align:middle}
.live i{width:8px;height:8px;border-radius:50%;background:#fff;animation:pulse 1.6s infinite}
.live.off{background:rgba(255,255,255,.18)} .live.off i{animation:none;opacity:.6}

/* ---------- seksi */
.section{display:flex;align-items:baseline;gap:10px;margin:26px 0 10px;animation:fadeUp .4s ease both}
.section .bar{width:6px;height:22px;border-radius:4px;background:linear-gradient(180deg,var(--sky),var(--violet));align-self:center}
.section .h{font-size:1.22rem;font-weight:800;color:var(--ink);letter-spacing:-.01em}
.section .d{font-size:.84rem;color:var(--muted)}

/* ---------- kartu KPI */
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:14px;margin:4px 0 14px}
.card{position:relative;background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px 14px 20px;
  box-shadow:0 2px 10px rgba(20,33,61,.05);transition:transform .2s ease,box-shadow .2s ease;animation:fadeUp .5s ease both}
.card:before{content:"";position:absolute;left:0;top:14px;bottom:14px;width:4px;border-radius:0 4px 4px 0;background:var(--accent,#1b64be)}
.card:hover{transform:translateY(-3px);box-shadow:0 12px 26px rgba(20,33,61,.10)}
.card .top{display:flex;justify-content:space-between;align-items:center}
.card .l{font-size:.72rem;color:var(--muted);font-weight:700;text-transform:uppercase;letter-spacing:.05em}
.card .ic{width:34px;height:34px;border-radius:10px;display:flex;align-items:center;justify-content:center;
  color:var(--accent,#1b64be);background:color-mix(in srgb,var(--accent,#1b64be) 11%,#fff)}
.card .v{font-size:1.72rem;font-weight:800;color:var(--ink);margin:.25rem 0 .1rem;letter-spacing:-.02em}
.card .n{font-size:.78rem;color:var(--muted)}
.up{color:var(--green) !important;font-weight:700} .down{color:var(--red) !important;font-weight:700}

/* ---------- kartu aplikasi (monitor) */
.apps{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:6px 0 16px}
.appc{background:#fff;border:1px solid var(--line);border-radius:18px;padding:16px 18px;box-shadow:0 2px 10px rgba(20,33,61,.05);
  border-top:4px solid var(--accent);transition:box-shadow .3s}
.appc.alert{box-shadow:0 0 0 3px rgba(217,48,37,.18),0 10px 24px rgba(217,48,37,.10)}
.appc .hd{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
.appc .nm{font-weight:800;color:var(--ink)}
.pill{font-size:.68rem;font-weight:800;letter-spacing:.06em;padding:3px 9px;border-radius:999px}
.pill.ok{background:#e6f4ea;color:#137333} .pill.warn{background:#fce8e6;color:#c5221f} .pill.rel{background:#e8f0fe;color:#1a56b8}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.stats .k{font-size:.68rem;color:var(--muted);font-weight:600}
.stats .x{font-size:1.18rem;font-weight:800;color:var(--ink)}
.stats .dl{font-size:.72rem}

/* ---------- jam replay */
.clock{display:flex;align-items:center;gap:18px;background:#fff;border:1px solid var(--line);border-radius:18px;
  padding:14px 20px;margin:4px 0 14px;box-shadow:0 2px 10px rgba(20,33,61,.05)}
.clock .mo{font-size:1.5rem;font-weight:800;color:var(--ink);min-width:220px}
.clock .lab{font-size:.7rem;color:var(--muted);font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.track{flex:1;height:10px;background:#edf1f7;border-radius:999px;overflow:hidden;position:relative}
.track .fill{height:100%;border-radius:999px;background:linear-gradient(90deg,#2f8cff,#7b3fe4);transition:width .6s ease}
.clock .cnt{font-size:.82rem;color:var(--muted);white-space:nowrap}

/* ---------- umpan peristiwa */
.feed{display:flex;flex-direction:column;gap:9px;max-height:560px;overflow-y:auto;padding-right:4px}
.ev{background:#fff;border:1px solid var(--line);border-left:4px solid var(--c);border-radius:12px;padding:10px 12px;
  animation:slideIn .4s ease both}
.ev.new{box-shadow:0 0 0 3px color-mix(in srgb,var(--c) 18%,transparent)}
.ev .h{display:flex;justify-content:space-between;gap:8px;font-weight:700;font-size:.86rem;color:var(--ink)}
.ev .m{font-size:.72rem;color:var(--muted);white-space:nowrap}
.ev .b{font-size:.8rem;color:#33415c;margin-top:3px;line-height:1.45}
.ev .tag{font-size:.62rem;font-weight:800;background:var(--c);color:#fff;border-radius:6px;padding:1px 6px;margin-left:6px}
.empty{font-size:.85rem;color:var(--muted);padding:18px;text-align:center;background:#fff;border:1px dashed var(--line);border-radius:12px}

/* ---------- komponen Streamlit */
/* kartu grafik: wadah ber-border yang langsung memuat grafik Plotly (lihat plot()) */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] > [data-testid="stFullScreenFrame"] > [data-testid="stPlotlyChart"]){
  background:#fff;border-color:var(--line) !important;border-radius:18px !important;box-shadow:0 2px 12px rgba(20,33,61,.05);
  animation:fadeUp .45s ease both}
[data-testid="stMetric"]{background:#fff;border-radius:16px !important;box-shadow:0 2px 10px rgba(20,33,61,.05);}
[data-testid="stMetricValue"]{font-weight:800;color:var(--ink);}
/* label dan nilai kartu metrik membungkus ke baris baru, tidak dipotong "…" */
[data-testid="stMetricLabel"] div,[data-testid="stMetricLabel"] p,[data-testid="stMetricValue"] div,[data-testid="stMetricValue"] p{
  white-space:normal !important;overflow:visible !important;text-overflow:clip !important}
/* baris kartu dengan nilai majemuk/kolom sempit: huruf nilai sedikit lebih kecil agar muat satu baris */
.st-key-kpi_rilis [data-testid="stMetricValue"]{font-size:1.45rem;line-height:1.3}
.st-key-kpi_topik [data-testid="stMetricValue"]{font-size:1.6rem;line-height:1.3}
.st-key-kpi_topik [data-testid="stMetric"],.st-key-kpi_topik .kpi-text{min-height:112px}
/* kartu teks bergaya st.metric (kpi_text), mis. Kategori pada detail topik */
.kpi-text{background:#fff;border:1px solid rgba(25,25,25,.2);border-radius:16px;box-shadow:0 2px 10px rgba(20,33,61,.05);
  padding:16px;box-sizing:border-box;min-height:104px}
.kpi-text .kl{font-size:14px;color:#191919;margin-bottom:6px}
.kpi-text .kv{font-size:1.2rem;font-weight:800;color:var(--ink);line-height:1.3;white-space:normal;word-break:break-word}
[data-testid="stDataFrame"]{border-radius:14px;overflow:hidden;box-shadow:0 2px 10px rgba(20,33,61,.04);}
[data-testid="stMain"] [role="radiogroup"][aria-orientation="horizontal"], [data-testid="stMain"] div[role="radiogroup"]{gap:6px;flex-wrap:wrap}
[data-testid="stMain"] [role="radiogroup"] label{background:#fff;border:1px solid var(--line);border-radius:999px;
  padding:6px 14px;margin:0;transition:all .18s ease}
[data-testid="stMain"] [role="radiogroup"] label:hover{border-color:#9cc3f5}
[data-testid="stMain"] [role="radiogroup"] label[data-selected="true"]{background:var(--blue);border-color:var(--blue);}
[data-testid="stMain"] [role="radiogroup"] label[data-selected="true"] p{color:#fff !important;font-weight:700}
[data-testid="stMain"] label[data-testid="stRadioOption"] > div > div:first-child:not([data-testid]){display:none;}
.stButton button{border-radius:12px;font-weight:700;transition:transform .15s ease}
.stButton button:hover{transform:translateY(-1px)}
[data-testid="stAlert"]{border-radius:14px;}
[data-testid="stExpander"]{background:#fff;border-radius:14px;}
"""


def inject_css() -> None:
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


ASSETS = Path(__file__).resolve().parent / "assets"
LOGO = ASSETS / "logo_ews_on_dark.png"      # latar transparan; garis luar navy diputihkan agar terbaca di sidebar navy
FAVICON = ASSETS / "favicon_ews_v3.png"

# Ikon garis 24x24 (gaya Lucide, lisensi ISC), dipakai sebagai pengganti emoji.
ICON_PATHS = {
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5"/><path d="M3 12a9 3 0 0 0 18 0"/>',
    "filter": '<path d="M22 3H2l8 9.46V19l4 2v-8.54z"/>',
    "star": '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>',
    "alert": '<path d="M21.73 18l-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "layers": '<path d="M12 2L2 7l10 5 10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    "package": '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><path d="M3.3 7L12 12l8.7-5"/><path d="M12 22V12"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "trending": '<path d="M22 7l-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
}


def icon(name: str, size: int = 18) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON_PATHS[name]}</svg>')


@lru_cache(maxsize=None)
def data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def sidebar_brand(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="brand"><div class="logo"><img src="{data_uri(LOGO)}" alt="logo"></div><div><div class="name">{escape(title)}</div>'
                f'<div class="sub">{escape(subtitle)}</div></div></div>', unsafe_allow_html=True)


def hero(title: str, subtitle: str = "", eyebrow: str = "", chips: tuple[str, ...] = (), live: bool | None = None) -> None:
    """Header halaman. live=True: lencana berdenyut; live=False: lencana jeda; None: tanpa lencana."""
    badge = "" if live is None else f'<span class="live{"" if live else " off"}"><i></i>{"LIVE REPLAY" if live else "REPLAY DIJEDA"}</span>'
    chips_html = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips)
    st.markdown(f'<div class="hero"><div class="eyebrow">{escape(eyebrow)}{badge}</div><div class="t">{escape(title)}</div>'
                f'<p class="s">{escape(subtitle)}</p><div>{chips_html}</div></div>', unsafe_allow_html=True)


def section(title: str, desc: str = "") -> None:
    d = f'<span class="d">{escape(desc)}</span>' if desc else ""
    st.markdown(f'<div class="section"><span class="bar"></span><span class="h">{escape(title)}</span>{d}</div>',
                unsafe_allow_html=True)


def cards(items: list[dict]) -> None:
    """items: dict(label, value, note='', icon='', color='#1b64be', note_cls='')."""
    out = []
    for i, it in enumerate(items):
        nc = f' class="n {it["note_cls"]}"' if it.get("note_cls") else ' class="n"'
        out.append(f'<div class="card" style="--accent:{it.get("color", "#1b64be")};animation-delay:{i * 70}ms">'
                   f'<div class="top"><span class="l">{escape(it["label"])}</span>{f'<span class="ic">{icon(it["icon"])}</span>' if it.get("icon") else ""}</div>'
                   f'<div class="v">{escape(str(it["value"]))}</div><div{nc}>{escape(it.get("note", ""))}</div></div>')
    st.markdown(f'<div class="cards">{"".join(out)}</div>', unsafe_allow_html=True)


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)
