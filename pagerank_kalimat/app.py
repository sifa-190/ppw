import html as _html
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from matplotlib.colors import LinearSegmentedColormap, to_hex
from pyvis.network import Network

from src.ekstraksi import baca_dokumen, pecah_kalimat
from src.graf import buat_graf
from src.pagerank import hitung_pagerank
from src.tfidf import buat_tfidf, hitung_similarity

DATA = Path(__file__).parent / "data"
CMAP = LinearSegmentedColormap.from_list(
    "modern", ["#c7d2fe", "#818cf8", "#6366f1", "#a855f7", "#ec4899"])

st.set_page_config(page_title="PageRank Kalimat", page_icon="✨", layout="wide")

# ----------------------------------------------------------------------------- gaya
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stApp { font-family: 'Inter', 'Segoe UI', sans-serif; }
.stApp { background: linear-gradient(180deg, #f5f7ff 0%, #ffffff 40%); }
.block-container { padding-top: 1.6rem; max-width: 1400px; }
#MainMenu, footer { visibility: hidden; }

.hero { background: linear-gradient(120deg, #6366f1 0%, #8b5cf6 50%, #ec4899 100%);
  border-radius: 22px; padding: 30px 36px; color: #fff; margin-bottom: 22px;
  box-shadow: 0 18px 40px rgba(99,102,241,.28); }
.hero h1 { margin: 0 0 6px 0; font-size: 30px; font-weight: 800; letter-spacing: -.5px; color: #fff; }
.hero p { margin: 0; opacity: .92; font-size: 14.5px; }
.chips { margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap; }
.chip { background: rgba(255,255,255,.18); border: 1px solid rgba(255,255,255,.35);
  padding: 4px 12px; border-radius: 999px; font-size: 12px; font-weight: 600; }

.kartu { background: #fff; border-radius: 18px; padding: 18px 20px; border: 1px solid #eef0f6;
  box-shadow: 0 6px 22px rgba(15,23,42,.06); position: relative; overflow: hidden; }
.kartu:before { content: ""; position: absolute; left: 0; top: 0; right: 0; height: 4px; background: var(--g); }
.kartu .lbl { font-size: 12px; color: #64748b; font-weight: 600; letter-spacing: .6px; text-transform: uppercase; }
.kartu .val { font-size: 32px; font-weight: 800; color: #0f172a; margin-top: 4px; letter-spacing: -.5px; }

.stTabs [data-baseweb="tab-list"] { gap: 8px; background: #eef0ff; padding: 6px; border-radius: 14px; }
.stTabs [data-baseweb="tab"] { height: 40px; border-radius: 10px; padding: 0 18px; font-weight: 600; color: #475569; }
.stTabs [aria-selected="true"] { background: #fff !important; color: #4f46e5 !important;
  box-shadow: 0 3px 10px rgba(79,70,229,.18); }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

section[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid #eef0f6; }
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 { color: #4f46e5; font-weight: 700; }
.stDownloadButton button { background: linear-gradient(120deg, #6366f1, #8b5cf6); color: #fff; border: 0;
  border-radius: 12px; font-weight: 600; padding: 8px 18px; }
.stDownloadButton button:hover { filter: brightness(1.08); color: #fff; }

.top3 { background: #fff; border: 1px solid #eef0f6; border-radius: 16px; padding: 16px 18px; height: 100%;
  box-shadow: 0 6px 20px rgba(15,23,42,.05); }
.top3 .rk { display: inline-block; background: linear-gradient(120deg,#6366f1,#ec4899); color: #fff;
  font-weight: 700; font-size: 12px; padding: 3px 11px; border-radius: 999px; margin-bottom: 8px; }
.top3 .sk { float: right; color: #6366f1; font-weight: 700; font-size: 13px; }
.top3 .tx { font-size: 13.5px; color: #334155; line-height: 1.55; }

.kal { background: #fff; border: 1px solid #eef0f6; border-radius: 12px; padding: 9px 14px; margin-bottom: 7px;
  font-size: 13.5px; color: #334155; line-height: 1.5; }
.kal b { color: #6366f1; margin-right: 8px; }

.legenda { display: flex; align-items: center; gap: 12px; font-size: 12.5px; color: #64748b; margin: 4px 0 10px; flex-wrap: wrap; }
.legenda .bar { width: 180px; height: 10px; border-radius: 999px;
  background: linear-gradient(90deg,#c7d2fe,#818cf8,#6366f1,#a855f7,#ec4899); }
</style>
""", unsafe_allow_html=True)


# ----------------------------------------------------------------------------- data
@st.cache_data(show_spinner="Membaca semua dokumen di folder data...")
def muat_kalimat():
    """Baca semua PDF di folder data, pecah per dokumen lalu gabungkan."""
    semua = []
    for p in sorted(DATA.glob("*.pdf")):
        try:
            semua += pecah_kalimat(baca_dokumen(p))
        except Exception:
            continue
    return semua


@st.cache_data(show_spinner="Menghitung TF-IDF, similarity, graf, dan PageRank...")
def hitung(threshold, top_k, damping):
    kalimat = muat_kalimat()
    matriks, kosakata = buat_tfidf(kalimat)
    sim = hitung_similarity(matriks)
    G = buat_graf(sim, threshold, top_k)
    skor, iterasi = hitung_pagerank(G, damping)
    n = max(G.number_of_nodes(), 1)
    pos = nx.spring_layout(G, seed=42, k=2.0 / np.sqrt(n), iterations=80)
    return matriks, kosakata, sim, G, skor, iterasi, pos


# ----------------------------------------------------------------------------- graf
def gambar_interaktif(G, pos, skor, kalimat, n_label, sembunyi_terisolasi, sim, top_k):
    nodes = [i for i in G.nodes if not (sembunyi_terisolasi and G.degree(i) == 0)]
    ada = set(nodes)

    # tetangga terdekat tiap kalimat -> menentukan arah panah (sama dengan aturan buat_graf)
    s = np.asarray(sim, dtype=float).copy()
    np.fill_diagonal(s, 0)
    k = max(1, min(top_k, len(s) - 1))
    idx = np.argpartition(-s, k - 1, axis=1)[:, :k]
    topk = [set(r.tolist()) for r in idx]

    maks = max(skor.values()) or 1
    teratas = set(sorted(nodes, key=lambda i: skor[i], reverse=True)[:n_label])

    net = Network(height="720px", width="100%", bgcolor="#fbfcff", font_color="#0f172a",
                  directed=True, notebook=False, cdn_resources="in_line")
    for i in nodes:
        t = (skor[i] / maks) ** 0.6
        net.add_node(
            int(i),
            label=f"K{i + 1}" if i in teratas else " ",
            title=f"K{i + 1} (PR {skor[i]:.4f})\n{kalimat[i][:160]}",
            x=float(pos[i][0]) * 2200, y=float(pos[i][1]) * 2200, physics=False,
            size=6 + 26 * t,
            color={"background": to_hex(CMAP(t)), "border": "#ffffff",
                   "highlight": {"background": "#f59e0b", "border": "#0f172a"}},
            borderWidth=1.5,
            font={"size": 16, "color": "#1e1b4b", "strokeWidth": 5, "strokeColor": "#ffffff"},
        )
    for u, v, d in G.edges(data=True):
        if u not in ada or v not in ada:
            continue
        arah = []
        if v in topk[u]:
            arah.append("to")      # u menunjuk ke v
        if u in topk[v]:
            arah.append("from")    # v menunjuk ke u
        net.add_edge(int(u), int(v), arrows=", ".join(arah) or "to",
                     width=0.6 + 3 * float(d["weight"]),
                     color={"color": "rgba(99,102,241,0.32)", "highlight": "#f59e0b"},
                     title=f"Similarity: {d['weight']:.3f}")

    net.set_options("""{
      "physics": {"enabled": false},
      "edges": {"smooth": false, "arrows": {"to": {"scaleFactor": 0.45}, "from": {"scaleFactor": 0.45}}},
      "interaction": {"hover": true, "navigationButtons": true, "hideEdgesOnDrag": true,
                      "tooltipDelay": 100, "zoomSpeed": 0.6}
    }""")
    hasil = net.generate_html()
    # hilangkan bingkai bawaan pyvis dan beri sudut membulat
    hasil = hasil.replace("border: 1px solid lightgray;", "border: none; border-radius: 18px;")
    return hasil


# ----------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Pengaturan")
    threshold = st.slider("Threshold similarity", 0.0, 1.0, 0.1, 0.01)
    top_k = st.slider("Top-k tetangga", 1, 10, 3)
    damping = st.slider("Damping factor", 0.50, 0.99, 0.85, 0.01)
    st.header("Tampilan graf")
    n_label = st.slider("Jumlah label node", 0, 100, 25, 5)
    sembunyi = st.checkbox("Sembunyikan node tanpa tetangga", value=False)

kalimat = muat_kalimat()
if len(kalimat) < 2:
    st.error("Tidak ada kalimat yang terbaca. Pastikan folder data berisi file PDF.")
    st.stop()

matriks, kosakata, sim, G, skor, iterasi, pos = hitung(threshold, top_k, damping)
label = [f"K{i + 1}" for i in range(len(kalimat))]

# ----------------------------------------------------------------------------- header
st.markdown(f"""
<div class="hero">
  <h1>Ranking Kalimat</h1>
  <p>Menemukan kalimat paling penting dari kumpulan jurnal dengan TF-IDF, cosine similarity, dan PageRank.</p>
  <div class="chips">
    <span class="chip">threshold {threshold:.2f}</span>
    <span class="chip">top-k {top_k}</span>
    <span class="chip">damping {damping:.2f}</span>
  </div>
</div>
""", unsafe_allow_html=True)

warna = ["linear-gradient(90deg,#6366f1,#8b5cf6)", "linear-gradient(90deg,#06b6d4,#3b82f6)",
         "linear-gradient(90deg,#ec4899,#f43f5e)", "linear-gradient(90deg,#f59e0b,#f97316)"]
for kolom, (nama, nilai), g in zip(st.columns(4), [
        ("Kalimat", len(kalimat)), ("Kosakata", len(kosakata)),
        ("Sisi", G.number_of_edges()), ("Iterasi", iterasi)], warna):
    kolom.markdown(f'<div class="kartu" style="--g:{g}"><div class="lbl">{nama}</div>'
                   f'<div class="val">{nilai:,}</div></div>'.replace(",", "."),
                   unsafe_allow_html=True)

st.write("")
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Ranking", "Graph", "Kalimat", "TF-IDF", "Cosine similarity"])

# ----------------------------------------------------------------------------- tab
with tab1:
    urut = sorted(skor, key=skor.get, reverse=True)
    for kolom, i, r in zip(st.columns(3), urut[:3], (1, 2, 3)):
        teks = _html.escape(kalimat[i][:230]) + ("..." if len(kalimat[i]) > 230 else "")
        kolom.markdown(f'<div class="top3"><span class="rk">#{r} &middot; K{i + 1}</span>'
                       f'<span class="sk">{skor[i]:.4f}</span><div class="tx">{teks}</div></div>',
                       unsafe_allow_html=True)
    st.write("")
    df = pd.DataFrame({"Peringkat": range(1, len(urut) + 1), "ID": [label[i] for i in urut],
                       "PageRank": [round(skor[i], 4) for i in urut],
                       "Kalimat": [kalimat[i] for i in urut]})
    st.dataframe(
        df, hide_index=True, height=420, use_container_width=True,
        column_config={
            "PageRank": st.column_config.ProgressColumn(
                "PageRank", format="%.4f", min_value=0.0, max_value=float(df["PageRank"].max())),
            "Kalimat": st.column_config.TextColumn("Kalimat", width="large"),
        })
    st.download_button("Unduh ranking.csv", df.to_csv(index=False), "ranking.csv", "text/csv")

with tab2:
    st.markdown(
        '<div class="legenda"><span>PageRank rendah</span><span class="bar"></span><span>tinggi</span>'
        '<span>&nbsp;|&nbsp; Panah A → B: B tetangga terdekat A &nbsp;|&nbsp; Panah dua arah: saling terdekat</span></div>',
        unsafe_allow_html=True)
    st.caption("Scroll untuk zoom, geser untuk menggerakkan, arahkan kursor ke node atau garis. "
               "Ukuran dan warna node menunjukkan PageRank.")
    components.html(
        gambar_interaktif(G, pos, skor, kalimat, n_label, sembunyi, sim, top_k),
        height=740, scrolling=False)

with tab3:
    with st.container(height=520):
        st.markdown("".join(f'<div class="kal"><b>{nama}</b>{_html.escape(k)}</div>'
                            for nama, k in zip(label, kalimat)), unsafe_allow_html=True)

with tab4:
    st.caption(f"Ukuran tabel: {matriks.shape[0]} kalimat x {matriks.shape[1]} kata. "
               "Tampilan dibatasi 300 baris x 200 kolom agar ringan; perhitungan memakai semua data.")
    sub = matriks[:300, :200].toarray()
    st.dataframe(pd.DataFrame(sub, index=label[:300], columns=list(kosakata)[:200]).round(4),
                 height=420, use_container_width=True)

with tab5:
    st.caption(f"Ukuran tabel: {len(kalimat)} x {len(kalimat)}. "
               "Tampilan dibatasi 300 x 300 agar ringan; perhitungan memakai semua data.")
    sim_arr = np.asarray(sim)[:300, :300]
    st.dataframe(pd.DataFrame(sim_arr, index=label[:300], columns=label[:300]).round(4),
                 height=420, use_container_width=True)