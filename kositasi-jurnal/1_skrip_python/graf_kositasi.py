"""Langkah 3 - Graf ko-sitasi.

Simpul = karya yang dikutip; sisi = dua karya dikutip bersama (tebal = ko-sitasi makin tinggi).
Ukuran simpul = total kekuatan ko-sitasi; warna = klaster topik (deteksi komunitas Louvain).

Keluaran (hasil_slr/kositasi/): graf_kositasi.html (interaktif) dan graf_kositasi.png (statis, latar putih)
"""
import argparse
import json
import math
import webbrowser
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "hasil_slr" / "kositasi"
PALET = ["#14b8a6", "#f59e0b", "#ef4444", "#3b82f6", "#8b5cf6", "#22c55e", "#ec4899", "#f97316"]


# ----------------------------------------------------------------------------- data
def label_pendek(judul, tahun, kunci, maks=40):
    teks = judul or kunci
    teks = teks if len(teks) <= maks else teks[:maks - 3] + "..."
    return f"{teks} ({tahun})" if tahun else teks


def bangun_graf(dfp, dfk, top_node, min_bobot=1):
    """Graf dari top_node karya berkekuatan ko-sitasi tertinggi + sisi di antara mereka."""
    pilih = set(dfk.head(top_node)["kunci"])
    G = nx.Graph()
    info = {r.kunci: r for r in dfk.itertuples()}
    for r in dfp.itertuples():
        if r.kunci_a in pilih and r.kunci_b in pilih and r.jumlah_kositasi >= min_bobot:
            for k in (r.kunci_a, r.kunci_b):
                if k not in G:
                    G.add_node(k, judul=info[k].judul, tahun=info[k].tahun,
                               kekuatan=int(info[k].kekuatan_kositasi),
                               dikutip=int(info[k].dikutip_oleh_korpus))
            G.add_edge(r.kunci_a, r.kunci_b, weight=int(r.jumlah_kositasi))
    return G


def bangun_graf_otomatis(dfp, dfk, top_node, min_bobot, max_sisi):
    """Jika min_bobot tidak ditentukan, naikkan ambang sampai jumlah sisi <= max_sisi."""
    if min_bobot is not None:
        return bangun_graf(dfp, dfk, top_node, min_bobot), min_bobot
    ambang = 1
    G = bangun_graf(dfp, dfk, top_node, ambang)
    bobot_maks = int(dfp["jumlah_kositasi"].max()) if len(dfp) else 1
    while G.number_of_edges() > max_sisi and ambang < bobot_maks:
        ambang += 1
        G_baru = bangun_graf(dfp, dfk, top_node, ambang)
        if G_baru.number_of_nodes() == 0:
            ambang -= 1
            break
        G = G_baru
    return G, ambang


def beri_klaster(G):
    if G.number_of_edges() == 0:
        return {n: 0 for n in G}
    komunitas = nx.community.louvain_communities(G, weight="weight", seed=42)
    komunitas = sorted(komunitas, key=len, reverse=True)
    return {n: i for i, c in enumerate(komunitas) for n in c}


def ukuran(G, n, lo, hi, kecil=12, besar=38):
    t = (G.nodes[n]["kekuatan"] - lo) / (hi - lo) if hi > lo else 0.5
    return kecil + besar * (t ** 0.6)


# ----------------------------------------------------------------------------- HTML
TEMPLATE_HTML = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Graf Ko-sitasi</title>
<style>
  :root{--bg:#f8fafc;--panel:#ffffff;--line:#e2e8f0;--text:#0f172a;--muted:#64748b;--accent:#3b82f6}
  *{box-sizing:border-box}
  html,body{height:100%;margin:0;background:var(--bg);color:var(--text);
    font-family:Inter,"Segoe UI",system-ui,-apple-system,Roboto,sans-serif}
  .app{display:grid;grid-template-columns:340px 1fr;height:100vh}
  aside{background:var(--panel);border-right:1px solid var(--line);padding:22px 20px;overflow-y:auto;
    box-shadow:2px 0 18px rgba(15,23,42,.05);z-index:2}
  h1{font-size:20px;margin:0 0 4px;font-weight:700;color:#0f172a}
  .sub{color:var(--muted);font-size:12.5px;line-height:1.55;margin-bottom:18px}
  .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:20px}
  .stat{background:#eff6ff;border:1px solid #dbeafe;border-radius:12px;padding:9px 6px;text-align:center}
  .stat:nth-child(2){background:#fef3c7;border-color:#fde68a}
  .stat:nth-child(3){background:#dcfce7;border-color:#bbf7d0}
  .stat:nth-child(4){background:#fce7f3;border-color:#fbcfe8}
  .stat b{display:block;font-size:17px}
  .stat span{font-size:10.5px;color:var(--muted)}
  h2{font-size:11px;text-transform:uppercase;letter-spacing:1.2px;color:var(--muted);margin:20px 0 9px;font-weight:700}
  input[type=search]{width:100%;padding:10px 12px;border-radius:12px;border:1px solid var(--line);
    background:#fff;color:var(--text);font-size:13.5px;outline:none}
  input[type=search]:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(59,130,246,.15)}
  .chips{display:flex;flex-direction:column;gap:6px}
  .chip{display:flex;align-items:center;gap:10px;padding:9px 11px;border-radius:12px;cursor:pointer;
    border:1px solid var(--line);background:#fff;font-size:13px;user-select:none;transition:.15s}
  .chip:hover{border-color:#94a3b8;transform:translateY(-1px)}
  .chip.off{opacity:.4}
  .dot{width:13px;height:13px;border-radius:50%;flex:none}
  .chip small{margin-left:auto;color:var(--muted)}
  .row{display:flex;align-items:center;justify-content:space-between;font-size:13px;padding:5px 0}
  .switch{position:relative;width:38px;height:22px;flex:none}
  .switch input{opacity:0;width:0;height:0}
  .slider{position:absolute;inset:0;background:#cbd5e1;border-radius:22px;cursor:pointer;transition:.2s}
  .slider:before{content:"";position:absolute;width:16px;height:16px;left:3px;top:3px;background:#fff;
    border-radius:50%;transition:.2s;box-shadow:0 1px 3px rgba(0,0,0,.25)}
  .switch input:checked+.slider{background:var(--accent)}
  .switch input:checked+.slider:before{transform:translateX(16px)}
  button.btn{width:100%;margin-top:8px;padding:10px;border-radius:12px;border:0;
    background:var(--accent);color:#fff;cursor:pointer;font-size:13px;font-weight:600}
  button.btn:hover{background:#2563eb}
  #detail{background:#f8fafc;border:1px solid var(--line);border-radius:14px;padding:14px;font-size:13px;line-height:1.55}
  #detail .ttl{font-weight:600;font-size:14px;margin-bottom:8px}
  #detail .meta{color:var(--muted);font-size:12px}
  #detail .meta b{color:var(--text)}
  .nb{display:block;padding:7px 9px;margin-top:5px;border-radius:9px;background:#fff;border:1px solid var(--line);
    cursor:pointer;font-size:12px}
  .nb:hover{border-color:var(--accent);background:#eff6ff}
  .nb i{float:right;font-style:normal;color:#f59e0b;font-weight:700}
  main{position:relative}
  #net{position:absolute;inset:0;background:radial-gradient(circle at 50% 40%,#ffffff 0%,#eef4ff 100%)}
  .hint{position:absolute;left:16px;bottom:14px;color:var(--muted);font-size:12px;pointer-events:none}
  div.vis-tooltip{background:#fff!important;color:var(--text)!important;border:1px solid var(--line)!important;
    border-radius:12px!important;padding:10px 12px!important;font:12.5px/1.5 "Segoe UI",system-ui,sans-serif!important;
    max-width:320px;white-space:normal!important;box-shadow:0 10px 30px rgba(15,23,42,.18)!important}
  @media(max-width:800px){.app{grid-template-columns:1fr;grid-template-rows:auto 70vh}aside{border-right:0}}
</style>
</head>
<body>
<div class="app">
  <aside>
    <h1>Graf Ko-sitasi</h1>
    <div class="sub">Dua karya terhubung bila dikutip bersama oleh jurnal yang sama. Warna = klaster topik, ukuran = kekuatan ko-sitasi.</div>
    <div class="stats" id="stats"></div>

    <h2>Cari karya</h2>
    <input type="search" id="cari" autocomplete="off" placeholder="Ketik judul atau kata kunci...">

    <h2>Klaster (klik untuk tampil/sembunyi)</h2>
    <div class="chips" id="chips"></div>

    <h2>Tampilan</h2>
    <div class="row">Tampilkan semua label
      <label class="switch"><input type="checkbox" id="semuaLabel" autocomplete="off"><span class="slider"></span></label></div>
    <div class="row">Fisika (geser simpul)
      <label class="switch"><input type="checkbox" id="fisika" autocomplete="off"><span class="slider"></span></label></div>
    <button class="btn" id="reset">Reset tampilan</button>

    <h2>Detail karya</h2>
    <div id="detail"><span class="meta">Klik sebuah simpul untuk melihat detail dan karya yang sering dikutip bersamanya.</span></div>
  </aside>
  <main>
    <div id="net"></div>
    <div class="hint">Scroll = zoom &middot; seret = geser &middot; klik simpul = sorot</div>
  </main>
</div>

__VIS__
<script>
const D = __DATA__;
const byId = {}; D.nodes.forEach(n => byId[n.id] = n);
const adj = {}; D.nodes.forEach(n => adj[n.id] = []);
D.edges.forEach(e => { adj[e.from].push({id: e.to, w: e.w}); adj[e.to].push({id: e.from, w: e.w}); });

// browser kadang mengingat status toggle lama -> paksa mati
document.getElementById("semuaLabel").checked = false;
document.getElementById("fisika").checked = false;
document.getElementById("cari").value = "";

const BG = "#ffffff";
const INK = "#0f172a";
const EDGE = "rgba(100,116,139,0.20)";
const EDGE_ON = "#f59e0b";
const rgba = (hex, a) => {
  const v = parseInt(hex.slice(1), 16);
  return `rgba(${v >> 16 & 255},${v >> 8 & 255},${v & 255},${a})`;
};
const colorObj = (bg, border) => ({background: bg, border: border,
  highlight: {background: bg, border: INK}, hover: {background: bg, border: INK}});
const warna = n => D.palet[n.klaster % D.palet.length];
const fontObj = (c, s) => ({color: c, size: s, strokeWidth: 5, strokeColor: "#ffffff", vadjust: -2,
                            face: "Segoe UI, Inter, sans-serif"});
const edgeColor = c => ({color: c, highlight: EDGE_ON, hover: EDGE_ON, inherit: false});

function tip(n) {
  const el = document.createElement("div");
  const t = document.createElement("b"); t.textContent = n.judul || n.id; el.appendChild(t);
  const m = document.createElement("div");
  m.style.color = "#64748b";
  m.textContent = `Tahun ${n.tahun || "-"}  |  Klaster ${n.klaster + 1}  |  Ko-sitasi ${n.kekuatan}`;
  el.appendChild(m);
  return el;
}

const nodes = new vis.DataSet(D.nodes.map(n => ({
  id: n.id, label: n.top ? n.label : "", size: n.size, shape: "dot",
  color: colorObj(warna(n), BG), borderWidth: 2, borderWidthSelected: 3, title: tip(n),
  font: fontObj(INK, 12)
})));
const edges = new vis.DataSet(D.edges.map((e, i) => ({
  id: i, from: e.from, to: e.to, width: e.w0, color: edgeColor(EDGE), smooth: false
})));

const network = new vis.Network(document.getElementById("net"), {nodes, edges}, {
  physics: {
    solver: "forceAtlas2Based",
    forceAtlas2Based: {gravitationalConstant: -170, centralGravity: 0.015, springLength: 150,
                       springConstant: 0.07, damping: 0.55, avoidOverlap: 1},
    stabilization: {iterations: 400, fastStabilization: false}
  },
  interaction: {hover: true, tooltipDelay: 120, hideEdgesOnDrag: true, zoomSpeed: 0.6},
  nodes: {shape: "dot"}, edges: {selectionWidth: 1.5}
});

function selesai() {
  network.setOptions({physics: false});
  network.redraw();
  network.fit({animation: false});
}
network.once("stabilizationIterationsDone", () => setTimeout(selesai, 50));
window.addEventListener("resize", () => network.fit({animation: false}));

// ---------- sorot simpul + tetangga
function sorot(id) {
  if (id === null) {
    nodes.update(D.nodes.map(n => ({id: n.id, color: colorObj(warna(n), BG),
      label: (document.getElementById("semuaLabel").checked || n.top) ? n.label : "",
      font: fontObj(INK, 12)})));
    edges.update(D.edges.map((e, i) => ({id: i, width: e.w0, color: edgeColor(EDGE)})));
    return;
  }
  const nb = new Set(adj[id].map(x => x.id)); nb.add(id);
  nodes.update(D.nodes.map(n => {
    const on = nb.has(n.id);
    return {id: n.id,
      color: colorObj(on ? warna(n) : rgba(warna(n), 0.15), n.id === id ? INK : BG),
      label: (on || n.top) ? n.label : "",
      font: fontObj(on ? INK : "rgba(15,23,42,0.18)", on ? 13 : 12)};
  }));
  edges.update(D.edges.map((e, i) => {
    const on = e.from === id || e.to === id;
    return {id: i, width: on ? e.w0 * 1.8 + 0.6 : e.w0,
      color: edgeColor(on ? EDGE_ON : "rgba(100,116,139,0.05)")};
  }));
}

function detail(id) {
  const box = document.getElementById("detail");
  if (id === null) { box.innerHTML = '<span class="meta">Klik sebuah simpul untuk melihat detail dan karya yang sering dikutip bersamanya.</span>'; return; }
  const n = byId[id];
  box.innerHTML = "";
  const t = document.createElement("div"); t.className = "ttl"; t.textContent = n.judul || n.id; box.appendChild(t);
  const m = document.createElement("div"); m.className = "meta";
  m.innerHTML = `Tahun: <b>${n.tahun || "-"}</b><br>Klaster: <b>${n.klaster + 1}</b><br>` +
                `Dikutip korpus: <b>${n.dikutip}</b><br>Kekuatan ko-sitasi: <b>${n.kekuatan}</b><br>` +
                `Terhubung dengan: <b>${adj[id].length}</b> karya`;
  box.appendChild(m);
  const h = document.createElement("div"); h.className = "meta"; h.style.marginTop = "10px";
  h.textContent = "Sering dikutip bersama:"; box.appendChild(h);
  adj[id].slice().sort((a, b) => b.w - a.w).slice(0, 8).forEach(x => {
    const a = document.createElement("a"); a.className = "nb";
    a.textContent = byId[x.id].label; const i = document.createElement("i"); i.textContent = x.w + "x"; a.appendChild(i);
    a.onclick = () => pilih(x.id); box.appendChild(a);
  });
}

function pilih(id) {
  sorot(id); detail(id);
  network.selectNodes([id]);
  network.focus(id, {scale: 1.1, animation: {duration: 500}});
}
network.on("click", p => {
  if (p.nodes.length) { sorot(p.nodes[0]); detail(p.nodes[0]); }
  else { sorot(null); detail(null); network.unselectAll(); }
});

// ---------- statistik + legenda klaster
document.getElementById("stats").innerHTML =
  [["simpul", D.nodes.length], ["sisi", D.edges.length], ["klaster", D.klaster.length], ["ambang", "≥" + D.ambang]]
  .map(s => `<div class="stat"><b>${s[1]}</b><span>${s[0]}</span></div>`).join("");

const hidden = new Set();
const chips = document.getElementById("chips");
D.klaster.forEach(k => {
  const c = document.createElement("div"); c.className = "chip";
  c.innerHTML = `<span class="dot" style="background:${D.palet[k.id % D.palet.length]}"></span>
                 <span>Klaster ${k.id + 1}</span><small>${k.jumlah} karya</small>`;
  c.onclick = () => {
    hidden.has(k.id) ? hidden.delete(k.id) : hidden.add(k.id);
    c.classList.toggle("off", hidden.has(k.id));
    nodes.update(D.nodes.map(n => ({id: n.id, hidden: hidden.has(n.klaster)})));
  };
  chips.appendChild(c);
});

// ---------- kontrol
document.getElementById("semuaLabel").onchange = e => {
  nodes.update(D.nodes.map(n => ({id: n.id, label: (e.target.checked || n.top) ? n.label : ""})));
};
document.getElementById("fisika").onchange = e => network.setOptions({physics: e.target.checked});
document.getElementById("reset").onclick = () => {
  hidden.clear(); document.querySelectorAll(".chip").forEach(c => c.classList.remove("off"));
  nodes.update(D.nodes.map(n => ({id: n.id, hidden: false})));
  document.getElementById("cari").value = ""; sorot(null); detail(null);
  network.unselectAll(); network.fit({animation: {duration: 500}});
};
document.getElementById("cari").addEventListener("input", e => {
  const q = e.target.value.trim().toLowerCase();
  if (!q) { sorot(null); detail(null); return; }
  const cocok = D.nodes.filter(n => (n.judul || n.id).toLowerCase().includes(q));
  if (cocok.length) pilih(cocok[0].id);
});
</script>
</body>
</html>
"""


def baca_vis():
    """Sisipkan vis-network dari paket pyvis (agar jalan offline); jika tak ada, pakai CDN."""
    try:
        import pyvis
        for p in sorted((Path(pyvis.__file__).parent / "lib").glob("vis-*/vis-network.min.js")):
            return "<script>" + p.read_text(encoding="utf-8") + "</script>"
    except Exception:
        pass
    return '<script src="https://unpkg.com/vis-network@9.1.9/standalone/umd/vis-network.min.js"></script>'


def tulis_html(G, klaster, path, label_top=15, ambang=1):
    ks = [d["kekuatan"] for _, d in G.nodes(data=True)]
    lo, hi = min(ks), max(ks)
    berlabel = set(sorted(G.nodes, key=lambda n: G.nodes[n]["kekuatan"], reverse=True)[:label_top])
    data = {
        "palet": PALET,
        "ambang": ambang,
        "nodes": [{"id": n, "judul": d["judul"], "tahun": d["tahun"], "klaster": klaster[n],
                   "kekuatan": d["kekuatan"], "dikutip": d["dikutip"],
                   "size": round(ukuran(G, n, lo, hi, kecil=9, besar=22), 1),
                   "label": label_pendek(d["judul"], d["tahun"], n), "top": n in berlabel}
                  for n, d in G.nodes(data=True)],
        "edges": [{"from": a, "to": b, "w": d["weight"],
                   "w0": round(min(0.6 + 0.8 * math.log(d["weight"] + 1), 3.5), 2)}
                  for a, b, d in G.edges(data=True)],
        "klaster": [{"id": k, "jumlah": sum(1 for v in klaster.values() if v == k)}
                    for k in sorted(set(klaster.values()))],
    }
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE_HTML.replace("__VIS__", baca_vis()).replace("__DATA__", js)
    Path(path).write_text(html, encoding="utf-8")


# ----------------------------------------------------------------------------- PNG
def tulis_png(G, klaster, path, label_top=12):
    ks = [d["kekuatan"] for _, d in G.nodes(data=True)]
    lo, hi = min(ks), max(ks)
    pos = nx.spring_layout(G, k=1.6 / math.sqrt(max(len(G), 1)), seed=42, weight="weight", iterations=200)
    fig, ax = plt.subplots(figsize=(13, 9), facecolor="white")
    ax.set_facecolor("white")
    lebar = [min(0.4 + 0.6 * math.log(d["weight"] + 1), 3) for _, _, d in G.edges(data=True)]
    nx.draw_networkx_edges(G, pos, ax=ax, width=lebar, edge_color="#94a3b8", alpha=0.25)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=[ukuran(G, n, lo, hi) * 9 for n in G],
                           node_color=[PALET[klaster[n] % len(PALET)] for n in G],
                           edgecolors="white", linewidths=1.2)
    teratas = sorted(G.nodes, key=lambda n: G.nodes[n]["kekuatan"], reverse=True)[:label_top]
    atas = {n: (pos[n][0], pos[n][1] + 0.05) for n in teratas}
    nx.draw_networkx_labels(G, atas, {n: label_pendek(G.nodes[n]["judul"], G.nodes[n]["tahun"], n, 34)
                                      for n in teratas}, ax=ax, font_size=7, font_color="#1e293b",
                            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#e2e8f0", alpha=0.9))
    jml = len(set(klaster.values()))
    ax.set_title(f"Graf Ko-sitasi ({G.number_of_nodes()} karya, {G.number_of_edges()} pasangan, {jml} klaster)",
                 color="#1e293b", fontsize=13)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


# ----------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Gambar graf ko-sitasi.")
    ap.add_argument("--top-node", type=int, default=60, help="jumlah karya teratas yang digambar (default 60)")
    ap.add_argument("--min-bobot", type=int, default=None,
                    help="gambar hanya pasangan dengan ko-sitasi >= nilai ini "
                         "(default: otomatis, dinaikkan sampai sisi <= --max-sisi)")
    ap.add_argument("--max-sisi", type=int, default=300, help="batas sisi untuk mode otomatis (default 300)")
    ap.add_argument("--label-top", type=int, default=15, help="jumlah simpul teratas yang diberi label (default 15)")
    ap.add_argument("--no-buka", action="store_true", help="jangan buka browser otomatis")
    a = ap.parse_args(argv)

    if not (OUT / "pasangan_kositasi.csv").exists():
        raise SystemExit("Hasil ko-sitasi belum ada. Jalankan analisis_kositasi.py terlebih dahulu.")
    dfp = pd.read_csv(OUT / "pasangan_kositasi.csv", encoding="utf-8-sig", dtype=str).fillna("")
    dfp["jumlah_kositasi"] = dfp["jumlah_kositasi"].astype(int)
    dfk = pd.read_csv(OUT / "peringkat_kositasi.csv", encoding="utf-8-sig", dtype=str).fillna("")
    for k in ("kekuatan_kositasi", "dikutip_oleh_korpus"):
        dfk[k] = dfk[k].astype(int)

    G, ambang = bangun_graf_otomatis(dfp, dfk, a.top_node, a.min_bobot, a.max_sisi)
    if G.number_of_nodes() == 0:
        raise SystemExit("Graf kosong: tidak ada pasangan di antara karya teratas.")
    klaster = beri_klaster(G)

    path_html = OUT / "graf_kositasi.html"
    path_png = OUT / "graf_kositasi.png"
    tulis_html(G, klaster, path_html, a.label_top, ambang)
    tulis_png(G, klaster, path_png, min(a.label_top, 12))

    print(f"Graf: {G.number_of_nodes()} simpul, {G.number_of_edges()} sisi, "
          f"{len(set(klaster.values()))} klaster (ambang ko-sitasi >= {ambang})")
    print(f"Tersimpan: {path_html} dan {path_png}")

    if not a.no_buka:
        webbrowser.open(path_html.resolve().as_uri())


if __name__ == "__main__":
    main()