"""Early Warning Dashboard: Release-Aware Dynamic Topic Modeling (e-Government RI 2023–2026).

Prototipe ringan (tanpa GPU/PyTorch): seluruh angka dibaca dari CSV hasil eksperimen di ./data.
Navigasi dapat diatur lewat query string, mis. ?page=6&section=triage&example=kai
"""
from __future__ import annotations

import ast
import json
import math
import re
from collections import Counter
from html import escape
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import live_v3
import ui

DATA = Path(__file__).resolve().parent / "data"
APPS = ["access_kai", "mobile_jkn", "m_paspor"]
APP_LABEL = {"access_kai": "Access by KAI", "mobile_jkn": "Mobile JKN", "m_paspor": "M-Paspor"}
APP_COLOR = {"Access by KAI": "#257de0", "Mobile JKN": "#f47230", "M-Paspor": "#00b894"}
MODEL_STYLE = {"BERTopic": ("#0e3d7e", "solid"), "NMF": ("#5f5f5f", "dash"), "LDA": ("#a3a3a3", "dot")}
PROXY = "proksi ketidakpuasan eksplisit (score ≤ 2)"
METRIC_LABEL = {"c_v": "Koherensi Cv", "c_npmi": "Koherensi Cnpmi", "topic_diversity": "Keragaman topik",
                "wall_time_sec": "Waktu proses (detik)"}
PLOT_LABEL = {"aplikasi": "Aplikasi", "strategy": "Strategi", "outlier_strategy": "Strategi outlier",
              "c_v": "Koherensi Cv", "stopword_pollution_pct": "Polusi kata henti (%)",
              "n_crit_retained_pct": "Keluhan kritis terpetakan (%)", "outlier_pct": "Outlier (%)"}
ABLATION_COLS = {"aplikasi": "Aplikasi", "strategy": "Strategi", "n_docs": "Jumlah ulasan",
                 "n_topics_valid": "Jumlah topik", "c_v": "Koherensi Cv", "c_npmi": "Koherensi Cnpmi",
                 "topic_diversity": "Keragaman topik", "outlier_pct": "Outlier (%)",
                 "stopword_pollution_pct": "Polusi kata henti (%)", "wall_time_sec": "Waktu (detik)"}
# Versi pustaka lingkungan eksperimen (Colab L4); dasbor sendiri tidak memasang pustaka ini.
LIB_VERSIONS = ("bertopic 0.17.4, sentence-transformers 5.7.0, umap-learn 0.5.12, hdbscan 0.8.44, gensim 4.4.0, "
                "scikit-learn 1.6.1, torch 2.14.1")

# Kunci halaman dipertahankan (1–6 dirujuk naskah); urutan menu = urutan dict.
PAGES = {
    "1": "Ringkasan Eksekutif & KPI",
    "7": "Monitor Early Warning (Replay)",
    "2": "Evaluasi Model & Ablasi",
    "3": "Release-Impact Explorer",
    "4": "Evolusi Topik 48 Bulan & Anomali",
    "5": "Isu Sistemik Lintas Sektor",
    "6": "Taksonomi Topik, Audit & Demo",
}

st.set_page_config(page_title="EWS Ulasan Layanan Publik Digital", page_icon=str(ui.FAVICON), layout="wide")
ui.inject_css()


# ----------------------------------------------------------------------------- utilitas
def id_num(x: float, nd: int = 0) -> str:
    """Format angka gaya Indonesia (titik ribuan, koma desimal)."""
    s = f"{x:,.{nd}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def plot(fig: go.Figure, height: int = 420, top: int = 50) -> None:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=top, b=10),
                      font=dict(size=13, family="Plus Jakarta Sans, system-ui, sans-serif", color="#14213d"),
                      title_font=dict(size=15, color="#14213d"), plot_bgcolor="white", paper_bgcolor="white",
                      legend_title_text="", hoverlabel=dict(bgcolor="white", font_size=12), transition=dict(duration=400),
                      separators=",.")  # format Indonesia: koma desimal, titik ribuan
    fig.update_xaxes(showgrid=False, linecolor="#d5dbe5")
    fig.update_yaxes(gridcolor="#eef1f6", zeroline=False)
    with st.container(border=True):
        st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "displayModeBar": False})


def kpi(col, label: str, value: str, note: str | None = None, help: str | None = None) -> None:
    col.metric(label, value, note, delta_color="off", delta_arrow="off", border=True, help=help)


def kpi_text(col, label: str, value: str) -> None:
    """Kartu bergaya st.metric untuk nilai teks: teks panjang membungkus, tidak dipotong."""
    col.markdown(f'<div class="kpi-text"><div class="kl">{escape(label)}</div>'
                 f'<div class="kv">{escape(value)}</div></div>', unsafe_allow_html=True)


def fmt_cell(col: str, v):
    if isinstance(v, (bool, np.bool_)) or v is None or (isinstance(v, float) and math.isnan(v)):
        return "" if v is None or (isinstance(v, float) and math.isnan(v)) else ("Ya" if v else "Tidak")
    if isinstance(v, (int, np.integer)):
        return v if col.lower() in {"k", "seed", "year", "topic", "topic_id", "rank", "tahun"} else id_num(int(v))
    if isinstance(v, (float, np.floating)):
        if re.search(r"p_adj|p-adj|p_value|^p_|_p_", col):
            return f"{v:.2e}".replace(".", ",")
        return id_num(v, 2 if abs(v) >= 10 else 4 if abs(v) < 1 else 3)
    return v


def show(df: pd.DataFrame, **kw) -> None:
    """Tabel dengan format angka Indonesia (titik ribuan, koma desimal)."""
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_numeric_dtype(out[c]) or out[c].dtype == bool:
            out[c] = out[c].astype(object).map(lambda v, c=c: fmt_cell(str(c), v))
    st.dataframe(out, hide_index=True, width="stretch", **kw)


@st.cache_data
def csv(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


@st.cache_data
def labels() -> dict:
    return json.loads((DATA / "topic_labels.json").read_text(encoding="utf-8"))


@st.cache_data
def references() -> dict:
    return json.loads((DATA / "references_apa.json").read_text(encoding="utf-8"))


def topic_label(app: str, tid: int) -> str:
    if int(tid) == -1:
        return "Outlier (-1)"
    return labels()[app][str(int(tid))]["label"]


def topic_cat(app: str, tid: int) -> str:
    if int(tid) == -1:
        return "Outlier"
    return labels()[app][str(int(tid))]["kategori"]


def with_app_label(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["aplikasi"] = df["app_key"].map(APP_LABEL)
    return df


def all_versions_summary() -> tuple[int, int, int]:
    """Uji objektif seluruh pasangan versi berurutan: (jumlah pasangan, signifikan FDR, signifikan dan bermakna)."""
    av = csv("exp04_all_consecutive_versions")
    return len(av), int(av.sig_fdr.sum()), int(av.sig_and_non_negligible.sum())


def anomaly_counts() -> tuple[int, int]:
    """Jumlah bulan anomali: skor z retrospektif 48 bulan dan skor z kausal (expanding window)."""
    ms = csv("monthly_summary")
    return int((ms.z_score_vol >= 1.5).sum()), int(ms.is_anomaly_causal.sum())


def qp(key: str, default: str) -> str:
    v = st.query_params.get(key, default)
    return v if isinstance(v, str) else default


# ----------------------------------------------------------------------------- sidebar
page_keys = list(PAGES)
start = qp("page", "1")
idx = page_keys.index(start) if start in page_keys else 0
with st.sidebar:
    ui.sidebar_brand("EWS Ulasan Layanan Publik", "Release-aware dynamic topic modeling")
    ui.html('<div class="navlabel">Menu</div>')
    choice = st.radio("Halaman", page_keys, index=idx, format_func=lambda k: PAGES[k], label_visibility="collapsed")
    st.divider()
    ui.html('<div class="side-note">Data: ulasan Google Play Access by KAI, Mobile JKN, dan M-Paspor, '
            'Januari 2023–Desember 2026. Prototipe hanya membaca tabel hasil eksperimen; tidak ada data waktu nyata.</div>')
if choice != start:
    st.query_params["page"] = choice


# ----------------------------------------------------------------------------- halaman 1
def page_overview() -> None:
    corpus = with_app_label(csv("phase1_corpus_summary"))
    miss = with_app_label(csv("phase1_missingness_diagnostics"))
    topics_n = {a: int((csv(f"topic_info_{a}")["Topic"] >= 0).sum()) for a in APPS}
    n_raw, n_clean = int(corpus.n_raw.sum()), int(corpus.n_clean.sum())
    w_score = float((corpus.mean_score_clean * corpus.n_clean).sum() / n_clean)
    w_neg = float((corpus.neg_pct_clean * corpus.n_clean).sum() / n_clean)
    rt = csv("exp04_release_rating_tests")
    n_pairs, n_pairs_sig, n_pairs_mean = all_versions_summary()
    n_retro, _ = anomaly_counts()
    ui.hero("Ringkasan Eksekutif & KPI",
            "Analitik ulasan berbasis rilis untuk sistem peringatan dini layanan publik digital: Access by KAI, "
            "Mobile JKN, dan M-Paspor.", "Early Warning System · e-Government RI",
            ("Jan 2023 – Des 2026", "BERTopic + CRISP-DM", f"{id_num(n_clean)} ulasan dianalisis"))
    ui.cards([
        dict(label="Ulasan mentah", value=id_num(n_raw), note="3 aplikasi · 48 bulan", icon="database", color="#2f8cff"),
        dict(label="Ulasan bersih", value=id_num(n_clean), note=f"retensi {id_num(100 * n_clean / n_raw, 1)}%",
             icon="filter", color="#1b64be"),
        dict(label="Rata-rata rating", value=id_num(w_score, 2), note="skala 1–5, ulasan bersih", icon="star", color="#f2a600"),
        dict(label="Proksi ketidakpuasan", value=f"{id_num(w_neg, 1)}%", note="ulasan dengan score ≤ 2", icon="alert",
             color="#d93025"),
        dict(label="Taksonomi topik", value=id_num(sum(topics_n.values())),
             note=" / ".join(str(n) for n in topics_n.values()) + " (KAI / JKN / Paspor)", icon="layers", color="#7b3fe4"),
        dict(label="Transisi rilis signifikan", value=f"{int((rt.p_adj_fdr < 0.05).sum())}/{len(rt)}",
             note=f"studi kasus {len(rt)} transisi; uji objektif {n_pairs} pasangan versi: "
                  f"{n_pairs_sig}/{n_pairs} signifikan FDR, {n_pairs_mean}/{n_pairs} bermakna",
             icon="package", color="#0f9d58"),
    ])

    ui.section("Denyut bulanan ulasan",
               f"volume ulasan bersih per bulan; titik merah = bulan anomali skor z retrospektif 48 bulan "
               f"(z ≥ 1,5; {n_retro} bulan)")
    ms = csv("monthly_summary").assign(bulan=lambda d: pd.to_datetime(d.year_month))
    cols = st.columns(3)
    for col, app in zip(cols, APPS):
        d = ms[ms.app_key == app]
        color = APP_COLOR[APP_LABEL[app]]
        fig = go.Figure(go.Scatter(x=d.bulan, y=d.n_clean, mode="lines", line=dict(color=color, width=2.2, shape="spline"),
                                   fill="tozeroy", fillcolor=f"rgba({int(color[1:3], 16)},{int(color[3:5], 16)},{int(color[5:7], 16)},0.12)",
                                   hovertemplate="%{x|%b %Y}<br>%{y:,} ulasan<extra></extra>"))
        pk = d[d.z_score_vol >= 1.5]
        fig.add_trace(go.Scatter(x=pk.bulan, y=pk.n_clean, mode="markers", marker=dict(color="#d93025", size=8,
                                 line=dict(color="white", width=1.5)), hovertemplate="anomali %{x|%b %Y}<extra></extra>"))
        last, prev = d.iloc[-1], d.iloc[-2]
        fig.update_layout(title=f"{APP_LABEL[app]} · Des 2026: {id_num(last.n_clean)} ulasan", showlegend=False,
                          xaxis_title="", yaxis_title="")
        with col:
            plot(fig, 220, top=46)

    left, right = st.columns(2)
    with left:
        fig = px.bar(corpus, x="aplikasi", y="mean_score_clean", color="aplikasi", color_discrete_map=APP_COLOR,
                     text=corpus.mean_score_clean.map(lambda v: id_num(v, 2)),
                     title="Rata-rata rating ulasan bersih (skala 1–5)")
        fig.update_traces(textposition="outside", marker_line_width=0, width=0.5)
        fig.update_layout(showlegend=False, yaxis_range=[0, 5], xaxis_title="", yaxis_title="rating")
        plot(fig, 360)
    with right:
        fig = px.bar(corpus, x="aplikasi", y="neg_pct_clean", color="aplikasi", color_discrete_map=APP_COLOR,
                     text=corpus.neg_pct_clean.map(lambda v: f"{id_num(v, 1)}%"),
                     title=f"Proporsi {PROXY}")
        fig.update_traces(textposition="outside", marker_line_width=0, width=0.5)
        fig.update_layout(showlegend=False, yaxis_range=[0, 100], xaxis_title="", yaxis_title="% ulasan")
        plot(fig, 360)
    st.caption("Catatan: score ≤ 2 dipakai sebagai *proksi ketidakpuasan eksplisit*, bukan ukuran sentimen absolut.")

    ui.section("Profil korpus per aplikasi")
    t = corpus[["aplikasi", "n_raw", "n_clean", "retention_pct", "n_clean_with_ver", "unique_ver_clean",
                "mean_score_clean", "neg_pct_clean"]].rename(columns={
        "aplikasi": "Aplikasi", "n_raw": "Mentah", "n_clean": "Bersih", "retention_pct": "Retensi (%)",
        "n_clean_with_ver": "Dengan versi aplikasi", "unique_ver_clean": "Versi unik",
        "mean_score_clean": "Rating rata-rata", "neg_pct_clean": "Score ≤ 2 (%)"})
    show(t)

    ui.section("Audit missingness app_version")
    m = miss[["aplikasi", "pct_null_ver", "cliffs_delta_score", "cramers_v_neg"]].copy()
    m["Status"] = np.where((m.cliffs_delta_score.abs() < 0.147) & (m.cramers_v_neg < 0.10),
                           "Bias dapat diabaikan", "Perlu perhatian")
    m.columns = ["Aplikasi", "Tanpa versi (%)", "Cliff's δ (rating)", "Cramér's V (score ≤ 2)", "Status"]
    show(m)
    st.caption("Ambang: |Cliff's δ| < 0,147 (negligible) dan Cramér's V < 0,10 (sangat kecil).")


# ----------------------------------------------------------------------------- halaman 2
def page_models() -> None:
    ui.hero("Evaluasi Model & Ablasi", "Perbandingan LDA, NMF, dan BERTopic, ablasi preprocessing dan outlier, serta stabilitas antar-seed.", "Pemodelan", ("Koherensi Cv", "Koherensi Cnpmi", "Keragaman topik", "3 seed"))
    base = csv("exp01_baselines_results")
    bt = csv("exp01_bertopic_results")
    metric = st.radio("Metrik", list(METRIC_LABEL), horizontal=True, format_func=METRIC_LABEL.get)
    mlabel = METRIC_LABEL[metric]
    b = base[["app_key", "model", "k", metric]].copy()
    mt = bt[bt["mode"].str.startswith("matched")][["app_key", "k", metric]].copy()
    mt["model"] = "BERTopic"
    allm = with_app_label(pd.concat([b, mt], ignore_index=True)).sort_values("k")
    fig = make_subplots(rows=1, cols=3, subplot_titles=[APP_LABEL[a] for a in APPS], shared_yaxes=True)
    for j, app in enumerate(APPS, start=1):
        for model, (color, dash) in MODEL_STYLE.items():
            d = allm[(allm.app_key == app) & (allm.model == model)]
            if metric == "wall_time_sec" and model == "BERTopic":
                d = d.assign(**{metric: np.nan})
            fig.add_trace(go.Scatter(x=d.k, y=d[metric], mode="lines+markers", name=model,
                                     line=dict(color=color, dash=dash, width=2), marker=dict(size=8),
                                     legendgroup=model, showlegend=(j == 1),
                                     hovertemplate=f"{model}<br>K=%{{x}}<br>{mlabel}=%{{y:.4f}}<extra></extra>"),
                          row=1, col=j)
        nat = bt[(bt.app_key == app) & (bt["mode"] == "natural")]
        fig.add_trace(go.Scatter(x=nat.k, y=nat[metric], mode="markers", name="BERTopic natural K",
                                 marker=dict(symbol="star", size=14, color="#0e3d7e", line=dict(color="white", width=1)),
                                 legendgroup="nat", showlegend=(j == 1),
                                 hovertemplate="BERTopic natural<br>K=%{x}<br>nilai=%{y:.4f}<extra></extra>"),
                      row=1, col=j)
    fig.update_layout(title=dict(text=f"LDA vs NMF vs BERTopic (P2) per jumlah topik K: {mlabel}", y=0.97),
                      legend=dict(orientation="h", y=-0.18))
    fig.update_annotations(yshift=6)
    fig.update_xaxes(title_text="K")
    if metric == "wall_time_sec":
        fig.update_yaxes(type="log")
    fig.update_yaxes(title_text=mlabel, row=1, col=1)
    plot(fig, 450, top=90)
    if metric == "wall_time_sec":
        nat = bt[bt["mode"] == "natural"][["app_key", "wall_time_sec", "peak_ram_mb"]]
        st.caption("Waktu BERTopic (natural, termasuk embedding GPU): " + "; ".join(
            f"{APP_LABEL[r.app_key]} {id_num(r.wall_time_sec, 1)} dtk" for r in nat.itertuples()))

    ui.section("Ablasi preprocessing: P0_Raw vs P1_Full vs P2_Decoupled")
    ab = with_app_label(csv("exp02_ablation_preprocessing"))
    l, r = st.columns(2)
    with l:
        fig = px.bar(ab, x="strategy", y="c_v", color="aplikasi", barmode="group", color_discrete_map=APP_COLOR,
                     title="Koherensi Cv per strategi preprocessing", labels=PLOT_LABEL)
        fig.update_layout(xaxis_title="", yaxis_title="Koherensi Cv")
        plot(fig, 360)
    with r:
        fig = px.bar(ab, x="strategy", y="stopword_pollution_pct", color="aplikasi", barmode="group",
                     color_discrete_map=APP_COLOR, title="Polusi kata henti pada kata kunci topik (%)",
                     labels=PLOT_LABEL)
        fig.update_layout(xaxis_title="", yaxis_title="% kata kunci berupa kata henti")
        plot(fig, 360)
    worst = ab.loc[ab.stopword_pollution_pct.idxmax()]
    st.warning(f"**Sorotan polusi kata henti:** P0_Raw {worst.aplikasi} memiliki koherensi Cv {id_num(worst.c_v, 4)} "
               f"tetapi {id_num(worst.stopword_pollution_pct, 2)}% kata kunci topiknya kata henti "
               f"(jumlah topik valid = {worst.n_topics_valid}). Koherensi tinggi pada teks informal mentah tidak "
               "menjamin topik bermakna.")
    show(ab.drop(columns=["app_key"]).rename(columns=ABLATION_COLS))

    ui.section("Ablasi outlier: retensi keluhan kritis")
    o = with_app_label(csv("exp03_ablation_outliers"))
    l, r = st.columns(2)
    with l:
        fig = px.bar(o, x="outlier_strategy", y="n_crit_retained_pct", color="aplikasi", barmode="group",
                     color_discrete_map=APP_COLOR, title="Keluhan kritis yang tetap terpetakan ke topik (%)",
                     labels=PLOT_LABEL)
        fig.update_layout(xaxis_title="", yaxis_title="%", yaxis_range=[0, 105])
        plot(fig, 360)
    with r:
        fig = px.bar(o, x="outlier_strategy", y="outlier_pct", color="aplikasi", barmode="group",
                     color_discrete_map=APP_COLOR, title="Proporsi outlier tersisa (%)", labels=PLOT_LABEL)
        fig.update_layout(xaxis_title="", yaxis_title="%")
        plot(fig, 360)
    st.caption("Model final memakai O1_Embed th=0,5 (penugasan ulang berbasis embedding).")

    ui.section("Stabilitas 3-seed", "seed 42, 123, dan 2026; Mobile JKN diuji pada subsampel dan korpus penuh")
    ag = with_app_label(csv("robustness_3seed_agreement"))
    stb = with_app_label(csv("robustness_3seed_stability"))
    agf = with_app_label(csv("robustness_jkn_full_agreement"))
    stf = with_app_label(csv("robustness_jkn_full_3seed"))
    n_docs = csv("exp02_ablation_preprocessing").query("strategy == 'P2_Decoupled'").set_index("app_key").n_docs
    jkn_sub = int(n_docs["mobile_jkn"])
    data_label = {a: "Korpus penuh" for a in APPS} | {"mobile_jkn": f"Subsampel {id_num(jkn_sub)}"}
    ag = ag.assign(data=ag.app_key.map(data_label), n_docs=ag.app_key.map(n_docs))
    stb = stb.assign(data=stb.app_key.map(data_label))
    agf = agf.assign(data="Korpus penuh")
    stf = stf.assign(data="Korpus penuh")
    agree = pd.concat([ag, agf], ignore_index=True)[["aplikasi", "data", "n_docs", "n_valid_seeds", "mean_ari", "mean_nmi"]]
    seeds = pd.concat([stb, stf], ignore_index=True)[["aplikasi", "data", "seed", "n_topics", "c_v", "outlier_pct"]]
    l, r = st.columns([1, 1])
    with l:
        show(agree.rename(columns={"aplikasi": "Aplikasi", "data": "Data", "n_docs": "Jumlah ulasan",
                                   "n_valid_seeds": "Seed valid", "mean_ari": "ARI rata-rata",
                                   "mean_nmi": "NMI rata-rata"}))
    with r:
        show(seeds.rename(columns={"aplikasi": "Aplikasi", "data": "Data", "seed": "Seed", "n_topics": "Jumlah topik",
                                   "c_v": "Koherensi Cv", "outlier_pct": "Outlier (%)"}), height=320)
    jf, js = agf.iloc[0], ag.set_index("app_key").loc["mobile_jkn"]
    st.caption(f"Mobile JKN tampak tidak stabil pada subsampel {id_num(jkn_sub)} ulasan (ARI {id_num(js.mean_ari, 3)}), "
               f"tetapi stabil pada korpus penuh {id_num(int(jf.n_docs))} ulasan: ARI {id_num(jf.mean_ari, 3)} dan "
               f"NMI {id_num(jf.mean_nmi, 3)} untuk {int(jf.n_valid_seeds)}/{int(jf.n_seeds)} seed valid. "
               "Ketidakstabilan berasal dari subsampel, bukan dari model final.")

    ui.section("Catatan transparansi M-Paspor: HDBSCAN eom vs leaf")
    eom = csv("topic_info_m_paspor_eom_k3_backup")
    leaf = csv("topic_info_m_paspor")
    eom_v, leaf_v = eom[eom.Topic >= 0], leaf[leaf.Topic >= 0]
    nat = bt[(bt.app_key == "m_paspor") & (bt["mode"] == "natural")].iloc[0]
    st.info(f"Konfigurasi awal `eom` (min_cluster_size=60) hanya menghasilkan **K={len(eom_v)}** dengan topik terbesar "
            f"menampung {id_num(100 * eom_v.Count.max() / eom.Count.sum(), 1)}% ulasan — terlalu kasar untuk analisis "
            f"release-impact. Model final memakai `leaf` (min_cluster_size=40): **K={len(leaf_v)}**, koherensi Cv natural "
            f"{id_num(nat.c_v, 4)}, outlier natural {id_num(nat.outlier_pct, 1)}% sebelum reduksi O1. "
            "Hasil `eom` diarsipkan sebagai pembanding.")

    with st.expander("Protokol reproduksibilitas"):
        st.markdown(
            "- **Perangkat keras:** Google Colab NVIDIA L4 GPU + High-RAM; seluruh hasil final berasal dari satu "
            "lingkungan.\n"
            "- **Seed:** 42 untuk model final; uji stabilitas memakai seed 42, 123, dan 2026.\n"
            f"- **Versi pustaka utama:** {LIB_VERSIONS}.\n"
            "- **Integritas data:** checksum SHA-256 data mentah dan deduplikasi `review_id_hash` deterministik.")


# ----------------------------------------------------------------------------- halaman 3
def page_release() -> None:
    ui.hero("Release-Impact Explorer", "Perubahan rating dan proporsi topik pada transisi versi kritis, diuji dengan Mann–Whitney U dan two-proportion z-test berkoreksi FDR.", "Dampak rilis", ("8 transisi kritis", "Cliff's δ", "Cohen's h", "asosiasi, bukan kausal"))
    rt = csv("exp04_release_rating_tests")
    sh = csv("exp04_release_topic_shifts")
    c1, c2 = st.columns([1, 2])
    app = c1.selectbox("Aplikasi", APPS, format_func=APP_LABEL.get)
    sub = rt[rt.app_key == app]
    tr = c2.selectbox("Transisi versi kritis", sub.transition.tolist(),
                      format_func=lambda t: f"{t} — {sub.set_index('transition').loc[t, 'label']}", key=f"tr_{app}")
    r = sub.set_index("transition").loc[tr]
    k = st.container(key="kpi_rilis").columns(4)
    kpi(k[0], "Rating sebelum → sesudah", f"{id_num(r.mean_prev, 2)} → {id_num(r.mean_curr, 2)}",
        f"Δ {r.delta_mean:+.3f}".replace(".", ","))
    kpi(k[1], "Cliff's δ", id_num(r.cliffs_delta, 3),
        "efek kecil" if abs(r.cliffs_delta) >= 0.147 else "efek dapat diabaikan")
    kpi(k[2], "p-adj (FDR)", f"{r.p_adj_fdr:.2e}".replace(".", ","),
        "signifikan (< 0,05)" if r.p_adj_fdr < 0.05 else "tidak signifikan")
    kpi(k[3], "n ulasan (sebelum / sesudah)", f"{id_num(r.n_prev)} / {id_num(r.n_curr)}")
    n_pairs, n_pairs_sig, n_pairs_mean = all_versions_summary()
    st.caption(f"Studi kasus: {(rt.p_adj_fdr < 0.05).sum()}/{len(rt)} transisi rating signifikan "
               "(Mann–Whitney U, koreksi FDR Benjamini–Hochberg). Hasil menunjukkan **asosiasi statistik** antara "
               "transisi versi dan perubahan rating/topik, bukan bukti kausal.")
    st.info(f"**Uji objektif seluruh versi.** Dari {n_pairs} pasangan versi berurutan (setiap versi minimal 200 ulasan "
            f"bersih, tanpa memilih berdasarkan rating), {n_pairs_sig}/{n_pairs} berbeda signifikan setelah koreksi FDR, "
            f"tetapi hanya {n_pairs_mean}/{n_pairs} yang efeknya tidak dapat diabaikan (|Cliff's δ| ≥ 0,147). "
            "Delapan transisi di halaman ini adalah studi kasus yang dipilih sebelum pengujian.")

    ui.section("Pergeseran proporsi topik pada transisi terpilih")
    f1, f2, f3 = st.columns(3)
    alpha = f1.select_slider("Ambang p terkoreksi (FDR)", options=[0.01, 0.05, 0.10], value=0.05,
                             format_func=lambda v: id_num(v, 2))
    hmin = f2.slider("Ambang |Cohen's h|", 0.0, 0.8, 0.20, 0.05)
    only = f3.toggle("Hanya yang lolos ambang ganda", value=False)
    d = sh[(sh.app_key == app) & (sh.transition == tr)].copy()
    d["topik"] = d.topic_id.map(lambda t: f"T{t} · {topic_label(app, t)}")
    d["lolos"] = (d.p_adj_fdr < alpha) & (d.cohens_h.abs() >= hmin)
    if only:
        d = d[d.lolos]
    if d.empty:
        st.info("Tidak ada topik yang lolos ambang pada transisi ini.")
        return
    d = d.sort_values("delta_pp")
    fig = go.Figure()
    for _, row in d.iterrows():
        fig.add_trace(go.Scatter(x=[row.p1 * 100, row.p2 * 100], y=[row.topik] * 2, mode="lines",
                                 line=dict(color="#c9c9c9", width=2), showlegend=False, hoverinfo="skip"))
    for col, name, lo, hi, color in [("p1", "Sebelum", "p1_ci_low", "p1_ci_high", "#a3a3a3"),
                                      ("p2", "Sesudah", "p2_ci_low", "p2_ci_high", APP_COLOR[APP_LABEL[app]])]:
        fig.add_trace(go.Scatter(
            x=d[col] * 100, y=d.topik, mode="markers", name=name,
            marker=dict(size=11, color=color, line=dict(color="white", width=1.5)),
            error_x=dict(type="data", symmetric=False, array=(d[hi] - d[col]) * 100,
                         arrayminus=(d[col] - d[lo]) * 100, color=color, thickness=1.2, width=3),
            customdata=np.c_[d.delta_pp, d.cohens_h, d.p_adj_fdr],
            hovertemplate="%{y}<br>" + name + ": %{x:.2f}%<br>Δ=%{customdata[0]:.2f} pp<br>"
                          "h=%{customdata[1]:.3f}<br>p-adj=%{customdata[2]:.2e}<extra></extra>"))
    for i, (_, row) in enumerate(d.iterrows()):
        if row.lolos:
            fig.add_annotation(x=max(row.p1_ci_high, row.p2_ci_high) * 100 + 0.4, y=row.topik, text=f" Δ {row.delta_pp:+.1f} pp · h {row.cohens_h:+.2f}",
                               showarrow=False, xanchor="left", font=dict(size=11, color="#191919"))
    fig.update_layout(title="Proporsi topik sebelum vs sesudah rilis (CI 95% Wilson); label = lolos ambang ganda",
                      xaxis_title="% ulasan pada versi", yaxis_title="", legend=dict(orientation="h", y=1.08))
    plot(fig, max(380, 36 * len(d) + 120))
    t = d[["topik", "p1", "p2", "delta_pp", "cohens_h", "p_adj_fdr", "lolos"]].sort_values("p_adj_fdr")
    t = t.assign(p1=t.p1 * 100, p2=t.p2 * 100).rename(columns={
        "topik": "Topik", "p1": "Proporsi lama (%)", "p2": "Proporsi baru (%)", "delta_pp": "Selisih (poin %)",
        "cohens_h": "Cohen's h", "p_adj_fdr": "p-adj (FDR)", "lolos": "Lolos ambang ganda"})
    show(t)
    st.caption(f"Total seluruh aplikasi: {int(sh.significant_and_meaningful.sum())}/{len(sh)} pasangan transisi–topik "
               "lolos p-adj < 0,05 dan |h| ≥ 0,20 (two-proportion z-test + FDR).")


# ----------------------------------------------------------------------------- halaman 4
def peak_indication(app: str, top3: str) -> str:
    ids = [int(x) for x in re.findall(r"T(\d+)\(", top3)]
    cats = {topic_cat(app, i) for i in ids}
    return "Indikasi terkait rilis" if "Pembaruan Versi (Rilis)" in cats else "Indikasi non-rilis (musiman/operasional)"


def page_dtm() -> None:
    n_retro, n_causal = anomaly_counts()
    ui.hero("Evolusi Topik 48 Bulan & Anomali", "Proporsi topik bulanan 2023–2026 dan bulan dengan lonjakan volume "
            "ulasan menurut skor z retrospektif 48 bulan (z ≥ 1,5).", "Dinamika topik",
            ("48 bulan", "6 topik terbesar/aplikasi", "z retrospektif ≥ 1,5"))
    ev = csv("exp05_monthly_topic_evolution")
    pk = csv("exp05_anomaly_peaks_profile")
    c1, c2 = st.columns([1, 3])
    app = c1.selectbox("Aplikasi", APPS, format_func=APP_LABEL.get)
    d = ev[ev.app_key == app].copy()
    d["topik"] = d.topic_id.map(lambda t: f"T{t} · {topic_label(app, t)}")
    opts = sorted(d.topik.unique(), key=lambda s: int(s.split(" ")[0][1:]))
    sel = c2.multiselect("Topik (6 topik terbesar per aplikasi)", opts, default=opts, key=f"ms_{app}")
    d = d[d.topik.isin(sel)]
    d["bulan"] = pd.to_datetime(d.year_month)
    palette = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
    cmap = {t: palette[i % 6] for i, t in enumerate(opts)}
    fig = px.line(d.sort_values("bulan"), x="bulan", y="share_pct", color="topik", color_discrete_map=cmap,
                  title=f"Proporsi bulanan topik — {APP_LABEL[app]} (2023–2026)")
    fig.update_traces(line=dict(width=2))
    p = pk[pk.app_key == app]
    for ym in p.year_month:
        x = pd.to_datetime(ym)
        fig.add_vrect(x0=x - pd.Timedelta(days=14), x1=x + pd.Timedelta(days=14), fillcolor="#dc3c3d",
                      opacity=0.10, line_width=0)
    if len(p):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(symbol="square", color="#dc3c3d",
                                 opacity=0.3, size=12), name="Bulan anomali (z retrospektif ≥ 1,5)"))
    fig.update_layout(xaxis_title="", yaxis_title="% ulasan bulanan", legend=dict(orientation="h", y=-0.2),
                      hovermode="x unified")
    plot(fig, 480)
    st.caption(f"Pita merah = bulan anomali menurut skor z retrospektif 48 bulan ({n_retro} bulan di tiga aplikasi): "
               "rata-rata dan simpangan baku dihitung dari seluruh 48 bulan, sehingga cocok untuk profil historis. "
               f"Halaman Monitor Early Warning (Replay) memakai skor z kausal (expanding window) yang menandai "
               f"{n_causal} bulan waspada.")

    ui.section("Animasi komposisi topik", "tekan ▶ pada grafik untuk memutar 48 bulan")
    a = d.sort_values(["year_month", "topic_id"]).copy()
    if len(a):
        fig = px.bar(a, x="share_pct", y="topik", orientation="h", animation_frame="year_month", color="topik",
                     color_discrete_map=cmap, range_x=[0, a.share_pct.max() * 1.15],
                     category_orders={"topik": [t for t in opts if t in sel]},
                     text=a.share_pct.map(lambda v: f"{id_num(v, 1)}%"))
        fig.update_traces(textposition="outside", hovertemplate="%{y}: %{x:.1f}%<extra></extra>")
        fig.update_layout(showlegend=False, xaxis_title="% ulasan bulanan", yaxis_title="", xaxis_ticksuffix="%")
        menus = fig.layout.updatemenus
        if menus:
            menus[0].buttons[0].args[1]["frame"]["duration"] = 450
            menus[0].buttons[0].args[1]["transition"]["duration"] = 300
        fig.layout.sliders[0].currentvalue.prefix = "Bulan: "
        plot(fig, 420, top=20)

    ui.section(f"Profil {len(pk)} bulan anomali lintas 3 aplikasi")
    t = with_app_label(pk)
    t["indikasi_pemicu"] = [peak_indication(a, s) for a, s in zip(t.app_key, t.top3_dominant_topics)]
    t = t[["aplikasi", "year_month", "n_clean", "z_score_vol", "mean_score", "neg_pct", "indikasi_pemicu",
           "top3_dominant_topics"]].sort_values(["aplikasi", "year_month"]).rename(columns={
        "aplikasi": "Aplikasi", "year_month": "Bulan", "n_clean": "Ulasan", "z_score_vol": "Skor z retrospektif",
        "mean_score": "Rating rata-rata", "neg_pct": "Score ≤ 2 (%)", "indikasi_pemicu": "Indikasi pemicu",
        "top3_dominant_topics": "Top-3 topik dominan"})
    show(t)
    vc = t["Indikasi pemicu"].value_counts()
    st.caption("Pembeda lonjakan: *indikasi terkait rilis* bila salah satu dari 3 topik dominan bulan itu berkategori "
               "Pembaruan Versi; selain itu *non-rilis (musiman/operasional)*. Hitungan: "
               + "; ".join(f"{k}: {v}" for k, v in vc.items()) + ". Ini heuristik deskriptif, bukan atribusi kausal.")


# ----------------------------------------------------------------------------- halaman 5
def parse_topic(s: str) -> int:
    return int(re.match(r"T(-?\d+)", s).group(1))


def page_cross() -> None:
    ui.hero("Isu Sistemik Lintas Sektor", "Pasangan topik antaraplikasi dengan kemiripan kosinus centroid embedding yang tinggi, per tahun.", "Lintas instansi", ("kosinus ≥ 0,80", "3 pasangan aplikasi", "2023–2026"))
    cs = csv("exp06_cross_sector_persistence")
    c1, c2, c3 = st.columns([2, 2, 2])
    pairs = sorted(cs.pair.unique())
    pretty = lambda p: " vs ".join(APP_LABEL[a] for a in p.split(" vs "))
    psel = c1.multiselect("Pasangan aplikasi", pairs, default=pairs, format_func=pretty)
    years = c2.multiselect("Tahun", sorted(cs.year.unique()), default=sorted(cs.year.unique()))
    thr = c3.slider("Ambang kemiripan kosinus", 0.80, 1.00, 0.80, 0.01)
    d = cs[cs.pair.isin(psel) & cs.year.isin(years) & (cs.cosine_sim >= thr)].copy()
    kpi(st.columns(4)[0], "Pasangan isu sistemik aktif", id_num(len(d)), f"dari total {len(cs)}")
    cal = csv("exp06_threshold_calibration").set_index("threshold")
    c80, c90 = cal.loc[0.8], cal.loc[0.9]
    st.info(f"**Kalibrasi ambang terhadap taksonomi.** Pada kosinus ≥ 0,80, {id_num(c80.same_category_purity_pct, 2)}% "
            f"dari {int(c80.n_pairs)} pasangan memiliki kategori topik yang sama, sehingga ambang ini cocok untuk "
            f"eksplorasi. Pada kosinus ≥ 0,90, kemurnian naik menjadi {id_num(c90.same_category_purity_pct, 2)}% "
            f"({int(c90.n_pairs)} pasangan); ambang ini disarankan untuk agenda forum SPBE.")
    if d.empty:
        st.info("Tidak ada pasangan pada filter ini.")
        return
    d["pasangan"] = d.pair.map(pretty)
    l, r = st.columns(2)
    with l:
        mat = d.pivot_table(index="pasangan", columns="year", values="cosine_sim", aggfunc="size", fill_value=0)
        fig = px.imshow(mat, text_auto=True, color_continuous_scale=["#eef5fe", "#84b9f3", "#1b64be", "#0e3d7e"],
                        aspect="auto", title="Jumlah pasangan topik sistemik per tahun")
        fig.update_layout(xaxis_title="", yaxis_title="", coloraxis_showscale=False)
        fig.update_xaxes(type="category")
        plot(fig, 360)
    with r:
        agg = d.groupby(["year", "pasangan"]).size().reset_index(name="n")
        fig = px.bar(agg, x="year", y="n", color="pasangan", barmode="group", title="Tren persistensi isu sistemik",
                     color_discrete_sequence=["#257de0", "#f47230", "#00b894"])
        fig.update_layout(xaxis_title="", yaxis_title="pasangan topik", legend=dict(orientation="h", y=-0.2))
        fig.update_xaxes(type="category")
        plot(fig, 360)

    def lab(pair: str, s: str, side: int) -> str:
        app = pair.split(" vs ")[side]
        tid = parse_topic(s)
        return f"{APP_LABEL[app]} · T{tid} {topic_label(app, tid)}"

    d["topik_A"] = [lab(p, s, 0) for p, s in zip(d.pair, d.topic_a)]
    d["topik_B"] = [lab(p, s, 1) for p, s in zip(d.pair, d.topic_b)]
    ui.section("Pasangan topik dengan kemiripan tertinggi")
    show(d.sort_values("cosine_sim", ascending=False)[["year", "topik_A", "topik_B", "cosine_sim"]].rename(
        columns={"year": "Tahun", "topik_A": "Topik A", "topik_B": "Topik B", "cosine_sim": "Kemiripan kosinus"}))
    cnt = Counter(topic_cat(p.split(" vs ")[0], parse_topic(s)) for p, s in zip(d.pair, d.topic_a))
    st.caption("Kategori isu sistemik dominan (sisi A): " + "; ".join(f"{k} ({v})" for k, v in cnt.most_common(4)))


# ----------------------------------------------------------------------------- halaman 6
TOKEN = re.compile(r"[a-z]+")
STOP = set("yang dan di ke dari ini itu untuk dengan saya aku sudah udah ada juga aja saja kalau kok lagi bisa "
           "nya karena jadi tapi atau pada dalam akan masih sangat banget sekali mohon tolong apa".split())
SLANG = {"gak": "tidak", "ga": "tidak", "nggak": "tidak", "ngga": "tidak", "gk": "tidak", "tdk": "tidak", "g": "tidak",
         "gabisa": "tidak bisa", "gbs": "tidak bisa", "otpnya": "otp", "apk": "aplikasi", "app": "aplikasi",
         "lemot": "lambat", "dlu": "dulu", "udh": "sudah", "blm": "belum", "pasport": "paspor", "passport": "paspor",
         "tiketnya": "tiket", "bayar": "pembayaran", "loginnya": "login", "eror": "error", "erorr": "error"}

EXAMPLES = {
    "kai": ("access_kai", "Sudah bayar pakai KAI Pay tapi tiket tidak terbit, saldo kepotong dan pesan tiket gagal terus"),
    "jkn": ("mobile_jkn", "Kode OTP tidak pernah masuk lewat SMS, verifikasi nomor ponsel gagal terus jadi tidak bisa daftar"),
    "paspor": ("m_paspor", "Mau pilih tanggal kedatangan di kantor imigrasi tapi kuota penuh terus, request time out"),
}

ACTION = {
    "Akun, Login & Verifikasi": "Eskalasi ke tim identitas/OTP; cek gateway SMS & layanan verifikasi (SLA 24 jam).",
    "Pembayaran & Transaksi": "Eskalasi ke tim pembayaran & rekonsiliasi; prioritas tinggi karena menyangkut dana pengguna.",
    "Kinerja Teknis & Stabilitas": "Cek log crash/APM & kapasitas server; pertimbangkan hotfix.",
    "Pembaruan Versi (Rilis)": "Tinjau changelog rilis terakhir; aktifkan gate QA / rollback bertahap.",
    "Fitur & Alur Layanan": "Teruskan ke product owner untuk perbaikan alur & UX layanan.",
    "Apresiasi & Kepuasan": "Tidak perlu tindakan korektif; pertahankan dan gunakan sebagai praktik baik.",
    "Kepercayaan Publik & Kebijakan": "Koordinasi humas & pimpinan instansi; siapkan komunikasi publik.",
    "Lainnya / Meta-ulasan": "Pantau; tidak ada tindakan spesifik.",
    "Outlier": "Tinjau manual oleh analis.",
}


def tokens(text: str) -> list[str]:
    out = []
    for t in TOKEN.findall(str(text).lower()):
        for w in SLANG.get(t, t).split():
            if w not in STOP and len(w) > 1:
                out.append(w)
    return out


@st.cache_data
def triage_index() -> dict:
    """TF-IDF ringan per topik, dibangun hanya dari kata kunci c-TF-IDF dan label topik (tanpa teks ulasan).

    Lima kata kunci teratas berbobot 3x, sisanya 2x, dan kata pada label topik 2x.
    """
    idx = {}
    for app in APPS:
        ti = csv(f"topic_info_{app}")
        tids, bags = [], []
        for r in ti[ti.Topic >= 0].itertuples():
            words = []
            for rank, kw in enumerate(ast.literal_eval(r.Representation)):
                words += tokens(kw) * (3 if rank < 5 else 2)
            words += tokens(topic_label(app, r.Topic)) * 2
            tids.append(int(r.Topic))
            bags.append(Counter(words))
        df = Counter(w for b in bags for w in b)
        n = len(bags)
        idf = {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}
        vecs = []
        for b in bags:
            v = {w: (1 + math.log(c)) * idf[w] for w, c in b.items()}
            norm = math.sqrt(sum(x * x for x in v.values()))
            vecs.append({w: x / norm for w, x in v.items()})
        idx[app] = (tids, vecs, idf)
    return idx


def triage(app: str, text: str, k: int = 3) -> pd.DataFrame:
    tids, vecs, idf = triage_index()[app]
    q = Counter(tokens(text))
    qv = {w: (1 + math.log(c)) * idf[w] for w, c in q.items() if w in idf}
    norm = math.sqrt(sum(x * x for x in qv.values())) or 1.0
    scores = [sum(qv.get(w, 0) * x for w, x in v.items()) / norm for v in vecs]
    order = np.argsort(scores)[::-1][:k]
    ti = csv(f"topic_info_{app}").set_index("Topic")
    rows = []
    for i in order:
        t = tids[i]
        rows.append({"Topik": f"T{t} · {topic_label(app, t)}", "Kategori": topic_cat(app, t),
                     "Skor kemiripan": round(scores[i], 3),
                     "Kata kunci": ", ".join(ast.literal_eval(ti.loc[t, "Representation"])[:6]),
                     "Rekomendasi tindakan": ACTION[topic_cat(app, t)]})
    return pd.DataFrame(rows)


# Prioritas forum SPBE mengikuti urutan isu lintas instansi pada kosinus >= 0,90 (kalibrasi EXP-06).
SPBE_PRIORITY = [
    ({"Kinerja Teknis & Stabilitas", "Fitur & Alur Layanan"},
     "Prioritas 1 forum SPBE: aplikasi lambat/error dan kendala pendaftaran/antrean; bandingkan kapasitas dan alur antrean antarinstansi."),
    ({"Akun, Login & Verifikasi"}, "Prioritas 2 forum SPBE: login/OTP; kaji komponen bersama verifikasi identitas dan OTP."),
    ({"Pembaruan Versi (Rilis)"}, "Prioritas 3 forum SPBE: pembaruan versi; samakan praktik uji regresi sebelum rilis."),
    ({"Pembayaran & Transaksi"}, "Prioritas 4 forum SPBE: pembayaran; koordinasikan rekonsiliasi transaksi."),
]


def spbe_recommendation(cats: set[str]) -> str:
    for group, text in SPBE_PRIORITY:
        if cats & group:
            return text
    return "Pantau di forum koordinasi SPBE; belum termasuk isu prioritas."


def ews_alerts(z_thr: float, h_thr: float, cos_thr: float) -> pd.DataFrame:
    rows = []
    for r in csv("exp05_anomaly_peaks_profile").itertuples():
        if r.z_score_vol >= z_thr:
            rows.append({"Aplikasi": APP_LABEL[r.app_key], "Jenis": "Lonjakan volume",
                         "Pemicu": f"{r.year_month}: z retrospektif = {id_num(r.z_score_vol, 2)}, "
                                   f"score ≤ 2 = {id_num(r.neg_pct, 1)}%",
                         "Skor": r.z_score_vol, "Rekomendasi": "Aktifkan war-room triage; cek rilis & gangguan layanan bulan tsb."})
    for r in csv("exp04_release_topic_shifts").itertuples():
        if r.p_adj_fdr < 0.05 and abs(r.cohens_h) >= h_thr:
            cat = topic_cat(r.app_key, r.topic_id)
            arah = "naik" if r.delta_pp > 0 else "turun"
            rows.append({"Aplikasi": APP_LABEL[r.app_key], "Jenis": "Pergeseran topik pascarilis",
                         "Pemicu": f"{r.transition}: T{r.topic_id} {topic_label(r.app_key, r.topic_id)} {arah} "
                                   f"{abs(r.delta_pp):.1f} pp (h = {r.cohens_h:+.2f})",
                         "Skor": abs(r.cohens_h),
                         "Rekomendasi": ACTION[cat] if r.delta_pp > 0 else "Pertahankan perbaikan; dokumentasikan sebagai praktik baik."})
    for r in csv("exp06_cross_sector_persistence").itertuples():
        if r.cosine_sim >= cos_thr:
            a, b = r.pair.split(" vs ")
            ta, tb = parse_topic(r.topic_a), parse_topic(r.topic_b)
            rows.append({"Aplikasi": f"{APP_LABEL[a]} + {APP_LABEL[b]}", "Jenis": "Isu sistemik lintas instansi",
                         "Pemicu": f"{r.year}: {topic_label(a, ta)} ≈ {topic_label(b, tb)} "
                                   f"(kosinus = {id_num(r.cosine_sim, 3)})",
                         "Skor": r.cosine_sim,
                         "Rekomendasi": spbe_recommendation({topic_cat(a, ta), topic_cat(b, tb)})})
    return pd.DataFrame(rows)


def audit_2rater_table() -> None:
    """Hasil audit dua penilai atas penugasan ulang O1; hanya angka agregat, tanpa teks maupun ID ulasan."""
    a = csv("audit_o1_2rater_summary")
    t = a.set_index("app_key").loc["total"]
    st.markdown("**Hasil audit dua penilai atas penugasan ulang O1**")
    show(pd.DataFrame({
        "Aplikasi": a.app_name,
        "Penilai 1": [f"{y} ({id_num(p, 0)}%)" for y, p in zip(a.p1_ya, a.p1_pct)],
        "Penilai 2": [f"{y} ({id_num(p, 0)}%)" for y, p in zip(a.p2_ya, a.p2_pct)],
        "Kesepakatan": [f"{id_num(v, 2)}%" for v in a.raw_agreement_pct],
        "Kappa": [id_num(v, 4) for v in a.cohens_kappa],
        "Konsensus tepat": [f"{y}/{n} ({id_num(p, 2)}%)"
                            for y, n, p in zip(a.consensus_ya, a.n_sample, a.consensus_pct)],
        "Selang Wilson 95%": [f"{id_num(lo, 2)}%-{id_num(hi, 2)}%"
                              for lo, hi in zip(a.wilson_ci_low, a.wilson_ci_high)]}))
    st.caption("Kolom penilai memuat jumlah penugasan yang dinilai tepat. Kesepakatan dan Cohen's kappa dihitung "
               f"sebelum adjudikasi. Dari {int(t.consensus_ya)} penugasan yang tepat, "
               f"{id_num(t.multi_issue_in_ya_pct, 1)}% ulasannya memuat lebih dari satu keluhan, sehingga satu topik "
               "sering hanya mewakili salah satu keluhan. Pada tingkat 8 kategori, kesesuaiannya "
               f"{id_num(t.category_match_min_pct, 2)}%-{id_num(t.category_match_max_pct, 2)}%.")


def page_taxonomy() -> None:
    ui.hero("Taksonomi Topik, Audit Outlier & Demo Interaktif", "Jelajahi 102 topik berlabel, ringkasan audit keluhan kritis, simulasi peringatan, dan coba triase ulasan baru.", "Eksplorasi", ("102 topik", "8 kategori", "demo triase"))
    sections = {"taxonomy": "Penjelajah 102 topik", "audit": "Audit keluhan kritis outlier",
                "ews": "Simulasi Early Warning", "triage": "Demo triase ulasan"}
    sk = list(sections)
    s0 = qp("section", "taxonomy")
    sec = st.radio("Bagian", sk, index=sk.index(s0) if s0 in sk else 0, horizontal=True,
                   format_func=sections.get, label_visibility="collapsed")

    if sec == "taxonomy":
        c1, c2 = st.columns([1, 2])
        app = c1.selectbox("Aplikasi", APPS, format_func=APP_LABEL.get)
        q = c2.text_input("Cari kata kunci / label", "")
        ti = csv(f"topic_info_{app}")
        ti = ti[ti.Topic >= 0].copy()
        stats = csv("topic_stats").query("app_key == @app").set_index("topic_id")
        ti["Label"] = ti.Topic.map(lambda t: topic_label(app, t))
        ti["Kategori"] = ti.Topic.map(lambda t: topic_cat(app, t))
        ti["Rating rata-rata"] = ti.Topic.map(stats.mean_score)
        ti["Skor ≤ 2 (%)"] = ti.Topic.map(stats.neg_pct)
        ti["Kata kunci"] = ti.Representation.map(lambda s: ", ".join(ast.literal_eval(s)[:8]))
        if q:
            m = ti.Label.str.contains(q, case=False) | ti["Kata kunci"].str.contains(q, case=False)
            ti = ti[m]
        st.caption(f"{len(ti)} topik ditampilkan · total 102 topik (KAI 29, JKN 33, M-Paspor 40). "
                   "Label disusun peneliti dari kata kunci c-TF-IDF dan ulasan representatif.")
        tab = ti[["Topic", "Label", "Kategori", "Count", "Rating rata-rata", "Skor ≤ 2 (%)", "Kata kunci"]].rename(
            columns={"Topic": "Topik", "Count": "Jumlah ulasan"})
        for c in ("Rating rata-rata", "Skor ≤ 2 (%)"):  # 2 desimal, sama dengan kartu detail di bawah
            tab[c] = tab[c].map(lambda v: id_num(v, 2)).astype(object)
        show(tab, height=320, column_config={
            "Topik": st.column_config.TextColumn(width=60),
            "Label": st.column_config.TextColumn(width=290),
            "Kategori": st.column_config.TextColumn(width=210),
            "Kata kunci": st.column_config.TextColumn(width="large")})
        if len(ti):
            t = st.selectbox("Detail topik", ti.Topic.tolist(),
                             format_func=lambda t: f"T{t} · {topic_label(app, t)}", key=f"tp_{app}")
            r = ti.set_index("Topic").loc[t]
            k = st.container(key="kpi_topik").columns([1.8, 1, 1, 1])
            kpi_text(k[0], "Kategori", r.Kategori)
            kpi(k[1], "Jumlah ulasan", id_num(int(r.Count)))
            kpi(k[2], "Rating rata-rata", id_num(r["Rating rata-rata"], 2))
            kpi(k[3], "Skor ≤ 2", f"{id_num(r['Skor ≤ 2 (%)'], 2)}%")
            st.markdown("**Kata kunci c-TF-IDF (10 teratas):** " + ", ".join(ast.literal_eval(r.Representation)))
        st.caption("Teks ulasan pengguna tidak didistribusikan ulang pada repositori ini; yang ditampilkan hanya "
                   "statistik teragregasi dan kata kunci topik.")

    elif sec == "audit":
        o = csv("exp03_ablation_outliers")
        strat = {"O0_Retain": "O0 · outlier dipertahankan", "O1_Embed_th0.5": "O1 · penugasan ulang embedding (final)",
                 "O2_cTFIDF": "O2 · penugasan ulang c-TF-IDF"}
        o = with_app_label(o[o.outlier_strategy.isin(strat)])
        crit = o.groupby("aplikasi", sort=False).n_crit_total.first()
        ui.cards([dict(label=f"Keluhan kritis · {a}", value=id_num(int(n)), note="score ≤ 2 dengan ≥ 5 tanda suka",
                       icon="alert", color=APP_COLOR[a]) for a, n in crit.items()])
        l, r = st.columns([3, 2])
        with l:
            fig = px.bar(o.assign(strategi=o.outlier_strategy.map(strat)), x="aplikasi", y="n_crit_retained_pct",
                         color="strategi", barmode="group", title="Keluhan kritis yang tetap terpetakan ke topik (%)",
                         color_discrete_sequence=["#a3a3a3", "#1b64be", "#f47230"],
                         text=o.n_crit_retained_pct.map(lambda v: id_num(v, 1)), labels={"strategi": "Strategi"})
            fig.update_traces(textposition="outside")
            fig.update_layout(xaxis_title="", yaxis_title="% keluhan kritis", yaxis_range=[0, 110],
                              legend=dict(orientation="h", y=-0.2))
            plot(fig, 380)
        with r:
            tab = o.pivot_table(index="aplikasi", columns="outlier_strategy", values="n_crit_retained_pct", sort=False)
            tab = tab[list(strat)].rename(columns={"O0_Retain": "O0 (%)", "O1_Embed_th0.5": "O1 final (%)",
                                                   "O2_cTFIDF": "O2 (%)"}).reset_index()
            tab.insert(1, "Keluhan kritis", tab.aplikasi.map(crit))
            show(tab.rename(columns={"aplikasi": "Aplikasi"}))
        ap = with_app_label(csv("audit_o1_protocol_summary"))
        n_cand = int(ap.n_candidates_critical.sum())
        audit_2rater_table()
        st.info(f"**Protokol audit manual O1.** {int(ap.n_sample.sum())} sampel terstratifikasi "
                f"({int(ap.n_sample.iloc[0])} per aplikasi) diambil dengan seed tetap dari {id_num(n_cand)} kandidat "
                "keluhan kritis yang semula outlier lalu ditugaskan ulang oleh O1 ("
                + ", ".join(f"{r.aplikasi} {id_num(int(r.n_candidates_critical))}" for r in ap.itertuples())
                + "). Dua penilai menilai setiap sampel secara independen, lalu perbedaannya diselesaikan melalui "
                "konsensus. Sampel beserta teks ulasannya disimpan secara internal dan tidak ditampilkan di sini.")
        st.caption("Retensi tinggi menunjukkan keluhan tidak hilang dari analisis; ketepatan topik hasil penugasan "
                   "ulang diukur terpisah melalui audit dua penilai tersebut.")

    elif sec == "ews":
        c1, c2, c3 = st.columns(3)
        z = c1.slider("Ambang z-score lonjakan volume", 1.5, 5.0, 2.0, 0.1)
        h = c2.slider("Ambang |Cohen's h| pergeseran topik", 0.20, 0.60, 0.20, 0.05)
        cs = c3.slider("Ambang kemiripan kosinus isu sistemik", 0.80, 1.00, 0.90, 0.01)
        al = ews_alerts(z, h, cs)
        n = lambda j: int((al.Jenis == j).sum()) if len(al) else 0
        ui.cards([
            dict(label="Peringatan aktif", value=id_num(len(al)), note="lintas 3 aplikasi", icon="bell", color="#1b64be"),
            dict(label="Lonjakan volume", value=id_num(n("Lonjakan volume")), note=f"z ≥ {id_num(z, 1)}", icon="activity",
                 color="#d93025"),
            dict(label="Pergeseran topik pascarilis", value=id_num(n("Pergeseran topik pascarilis")),
                 note=f"p-adj < 0,05 dan |h| ≥ {id_num(h, 2)}", icon="trending", color="#f47230"),
            dict(label="Isu lintas instansi", value=id_num(n("Isu sistemik lintas instansi")),
                 note=f"kosinus ≥ {id_num(cs, 2)}", icon="link", color="#7b3fe4"),
        ])
        if len(al):
            show(al.sort_values(["Jenis", "Skor"], ascending=[True, False]),
                         height=440)
        pur90 = csv("exp06_threshold_calibration").set_index("threshold").loc[0.9, "same_category_purity_pct"]
        st.caption("Simulasi berbasis hasil historis 2023–2026. Lonjakan volume memakai skor z retrospektif 48 bulan; "
                   "pergeseran topik tetap mensyaratkan p-adj < 0,05. Untuk isu lintas instansi, ambang bawaan "
                   f"kosinus ≥ 0,90 (kemurnian kategori {id_num(pur90, 2)}%) disarankan untuk forum SPBE, dengan urutan prioritas: "
                   "aplikasi lambat/error dan kendala pendaftaran/antrean, disusul login/OTP, pembaruan versi, serta "
                   "pembayaran.")

    else:
        st.info("Simulasi triase ringan berbasis TF-IDF dari kata kunci c-TF-IDF dan label topik untuk kebutuhan demo "
                "interaktif, bukan inferensi ulang model neural embedding BERTopic. Tombol contoh berisi kalimat "
                "ilustrasi sintetis, bukan ulasan pengguna.")
        ex0 = qp("example", "")
        if "triage_text" not in st.session_state:
            st.session_state.triage_text, st.session_state.triage_app = (EXAMPLES[ex0][1], EXAMPLES[ex0][0]) \
                if ex0 in EXAMPLES else ("", "access_kai")
        b = st.columns(3)
        for col, key, name in zip(b, ["kai", "jkn", "paspor"], ["Contoh KAI", "Contoh JKN", "Contoh M-Paspor"]):
            if col.button(name, width="stretch"):
                st.session_state.triage_app, st.session_state.triage_text = EXAMPLES[key]
        app = st.selectbox("Aplikasi tujuan", APPS, index=APPS.index(st.session_state.triage_app),
                           format_func=APP_LABEL.get)
        text = st.text_area("Tulis ulasan (Bahasa Indonesia)", key="triage_text", height=110)
        if text.strip():
            res = triage(app, text)
            if res["Skor kemiripan"].iloc[0] <= 0:
                st.warning("Tidak ada kata kunci yang cocok dengan topik mana pun.")
            else:
                top = res.iloc[0]
                st.success(f"**Topik terdekat:** {top.Topik}  ·  kategori *{top.Kategori}*  ·  "
                           f"skor {id_num(top['Skor kemiripan'], 3)}\n\n**Rekomendasi:** {top['Rekomendasi tindakan']}")
                show(res.drop(columns=["Rekomendasi tindakan"]))  # rekomendasi sudah tampil di atas


# ----------------------------------------------------------------------------- halaman 7: monitor (replay)
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
         "November", "Desember"]

def month_name(ym: str) -> str:
    y, m = ym.split("-")
    return f"{BULAN[int(m) - 1]} {y}"


@st.cache_data
def monitor_events() -> pd.DataFrame:
    """Peristiwa replay dari tabel hasil: bulan anomali, transisi rilis kritis, dan rekap isu sistemik tahunan."""
    ms, rel = csv("monthly_summary"), csv("release_events")
    rt, sh, cs = csv("exp04_release_rating_tests"), csv("exp04_release_topic_shifts"), csv("exp06_cross_sector_persistence")
    rows = []
    # Peringatan replay memakai skor z kausal (expanding window): bulan t hanya dibandingkan dengan bulan 1..t-1.
    for r in ms[ms.z_score_causal >= 1.5].itertuples():
        rows.append(dict(ym=r.year_month, kind="anomali", app=r.app_key,
                         title=f"Lonjakan volume · {APP_LABEL[r.app_key]}",
                         body=f"{id_num(r.n_clean)} ulasan (z kausal = {id_num(r.z_score_causal, 2)}); "
                              f"score ≤ 2 = {id_num(r.neg_pct, 1)}%."))
    for r in rel.merge(rt, on=["app_key", "transition"]).itertuples():
        s = sh[(sh.app_key == r.app_key) & (sh.transition == r.transition) & sh.significant_and_meaningful]
        up = s[s.delta_pp > 0].sort_values("delta_pp", ascending=False)
        naik = (f" Topik naik terbesar: T{up.iloc[0].topic_id} {topic_label(r.app_key, up.iloc[0].topic_id)} "
                f"(+{id_num(up.iloc[0].delta_pp, 1)} pp).") if len(up) else ""
        rows.append(dict(ym=r.year_month, kind="rilis", app=r.app_key,
                         title=f"Rilis {r.transition.split(' -> ')[1]} · {APP_LABEL[r.app_key]}",
                         body=f"{r.label}: rating {id_num(r.mean_prev, 2)} → {id_num(r.mean_curr, 2)} "
                              f"(Cliff's δ {id_num(r.cliffs_delta, 3)}); {len(s)} topik bergeser bermakna.{naik}"))
    for y, g in cs.groupby("year"):
        best = g.loc[g.cosine_sim.idxmax()]
        a, b = best.pair.split(" vs ")
        rows.append(dict(ym=f"{y}-12", kind="sistemik", app="",
                         title=f"Rekap {y}: {len(g)} pasangan isu sistemik",
                         body=f"Kemiripan kosinus ≥ 0,80 antaraplikasi. Tertinggi: {topic_label(a, parse_topic(best.topic_a))} "
                              f"≈ {topic_label(b, parse_topic(best.topic_b))} ({id_num(best.cosine_sim, 3)})."))
    order = {"rilis": 0, "anomali": 1, "sistemik": 2}
    return pd.DataFrame(rows).assign(o=lambda d: d.kind.map(order)).sort_values(["ym", "o"]).reset_index(drop=True)


@st.cache_data
def monitor_payload() -> dict:
    """Seluruh data replay dari CSV hasil eksperimen, dikirim sekali ke browser."""
    ms = csv("monthly_summary")
    months = sorted(ms.year_month.unique())
    idx = {m: i for i, m in enumerate(months)}
    tv = csv("exp05_monthly_topic_evolution")
    apps = []
    for app in APPS:
        d = ms[ms.app_key == app].set_index("year_month").reindex(months)
        topics = []
        for tid, g in tv[tv.app_key == app].groupby("topic_id"):
            share = g.set_index("year_month").share_pct.reindex(months).fillna(0.0)
            topics.append({"label": f"T{tid} · {topic_label(app, tid)}", "share": [round(float(v), 3) for v in share]})
        apps.append({"key": app, "name": APP_LABEL[app], "color": APP_COLOR[APP_LABEL[app]],
                     "n": [int(v) for v in d.n_clean], "score": [round(float(v), 4) for v in d.mean_score],
                     "neg": [round(float(v), 3) for v in d.neg_pct], "z": [None if pd.isna(v) else round(float(v), 4) for v in d.z_score_causal],
                     "topics": topics})
    ev = monitor_events()
    rel = csv("release_events")
    short = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    return {
        "months": months, "full": [month_name(m) for m in months],
        "short": [f"{short[int(m[5:]) - 1]} {m[:4]}" for m in months],
        "years": sorted({m[:4] for m in months}), "apps": apps, "zthr": 1.5, "autoplay": True,
        "events": [{"i": idx[r.ym], "kind": r.kind, "title": r.title, "body": r.body} for r in ev.itertuples()],
        "releases": [{"i": idx[r.year_month], "app": APPS.index(r.app_key), "v": r.transition.split(" -> ")[1]}
                     for r in rel.itertuples()],
    }


def page_monitor() -> None:
    ui.hero("Monitor Early Warning",
            "Replay hasil eksperimen Januari 2023–Desember 2026. Lonjakan dinilai dengan skor z kausal (expanding "
            "window, warm-up 6 bulan): setiap bulan hanya dibandingkan dengan bulan-bulan sebelumnya. Data historis "
            "diputar ulang; ini bukan aliran data waktu nyata.",
            "SIMULASI PEMANTAUAN HISTORIS", ("48 bulan", "3 aplikasi", "z kausal ≥ 1,5", "lonjakan · rilis · isu lintas instansi"))
    pay = dict(monitor_payload())
    # ?month=YYYY-MM&autoplay=0 membuka replay pada bulan tertentu dalam keadaan jeda (untuk tangkapan layar).
    m0 = qp("month", "")
    pay["start"] = pay["months"].index(m0) if m0 in pay["months"] else 0
    pay["autoplay"] = qp("autoplay", "1") != "0"
    live_v3.render(pay, height=1190)
    st.caption("Skor z lonjakan dihitung secara kausal (expanding window): volume bulan berjalan hanya dibandingkan "
               "dengan rata-rata dan simpangan baku bulan-bulan sebelumnya, dengan warm-up 6 bulan (Januari–Juni 2023 "
               "belum dinilai). Status WASPADA dan titik merah muncul bila z kausal ≥ 1,5, sehingga replay Desember 2024 "
               "hanya memakai data sampai November 2024. Simulasi ini bukan pengujian lead time terhadap log insiden "
               "internal instansi.")
    st.caption("Sumber angka: ringkasan bulanan korpus bersih, uji release-impact, dan kemiripan lintas instansi dari "
               "hasil eksperimen; bulan rilis = bulan pertama versi baru muncul di ulasan.")


FULL_FOOTER_PAGES = {"1", "2"}  # Halaman 1 (Ringkasan) dan Halaman 3 di menu (Evaluasi Model, kunci "2")


def footer(page: str) -> None:
    st.divider()
    if page not in FULL_FOOTER_PAGES:
        st.caption("Prototipe riset berbasis hasil eksperimen historis 2023–2026; catatan metodologi dan rujukan "
                   "lengkap ada di Halaman 1 dan Halaman 3.")
        return
    ref = references()
    st.caption(
        "**Catatan metodologi.** CRISP-DM; BERTopic multilingual dengan decoupled preprocessing (P2) dan reduksi "
        "outlier O1_Embed; release-impact diuji dengan Mann–Whitney U / two-proportion z-test, koreksi FDR, Cliff's δ "
        "dan Cohen's h (asosiasi statistik, bukan kausal); score ≤ 2 = proksi ketidakpuasan eksplisit.")
    with st.expander("Rujukan utama (APA 7th)"):
        for k in ["egger", "grljevic", "hamid", "hananto", "oliveira", "uncovska", "alangari", "zhu", "xu"]:
            st.markdown(f"- {ref[k]}")


{"1": page_overview, "7": page_monitor, "2": page_models, "3": page_release, "4": page_dtm, "5": page_cross, "6": page_taxonomy}[choice]()
footer(choice)
