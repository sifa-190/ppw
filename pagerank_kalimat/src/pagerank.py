"""PageRank berbobot (power iteration).

PR(i) = (1-d)/N + d * [ sum_j (w_ji / total_bobot_j) * PR(j) + dangling/N ]
"""


def hitung_pagerank(G, d=0.85, maks_iterasi=100, tol=1e-8):
    n = G.number_of_nodes()
    pr = {i: 1 / n for i in G.nodes}
    total = {i: G.degree(i, weight="weight") for i in G.nodes}
    for iterasi in range(1, maks_iterasi + 1):
        # skor kalimat tanpa sisi dibagi rata ke semua kalimat
        dangling = sum(pr[i] for i in G.nodes if total[i] == 0)
        baru = {}
        for i in G.nodes:
            masuk = sum(G[j][i]["weight"] / total[j] * pr[j] for j in G.neighbors(i))
            baru[i] = (1 - d) / n + d * (masuk + dangling / n)
        selisih = sum(abs(baru[i] - pr[i]) for i in G.nodes)
        pr = baru
        if selisih < tol:
            break
    return pr, iterasi
