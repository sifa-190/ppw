"""Graph antar kalimat dengan pembatasan sisi."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx


def buat_graf(sim, threshold=0.1, top_k=3):
    """Sisi dibuat jika similarity >= threshold dan termasuk
    top_k tetangga terdekat dari salah satu kalimat."""
    n = len(sim)
    G = nx.Graph()
    G.add_nodes_from(range(n))
    for i in range(n):
        kandidat = [(sim[i][j], j) for j in range(n)
                    if j != i and sim[i][j] >= threshold and sim[i][j] > 0]
        for bobot, j in sorted(kandidat, reverse=True)[:top_k]:
            G.add_edge(i, j, weight=float(bobot))
    return G


def gambar_graf(G, skor, path):
    plt.figure(figsize=(10, 8))
    pos = nx.spring_layout(G, seed=42, k=1.2)
    nx.draw_networkx_nodes(G, pos, node_size=[skor[i] * 8000 for i in G.nodes],
                           node_color="#9ecae1", edgecolors="#08519c")
    nx.draw_networkx_edges(G, pos, width=[d["weight"] * 6 for _, _, d in G.edges(data=True)],
                           edge_color="#999999")
    nx.draw_networkx_labels(G, pos, {i: f"K{i + 1}" for i in G.nodes})
    label = {(u, v): f"{d['weight']:.2f}" for u, v, d in G.edges(data=True)}
    nx.draw_networkx_edge_labels(G, pos, label, font_size=8)
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
