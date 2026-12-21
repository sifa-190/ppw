import argparse
import csv
from pathlib import Path

from src.ekstraksi import baca_dokumen, pecah_kalimat
from src.tfidf import buat_tfidf, hitung_similarity
from src.graf import buat_graf, gambar_graf
from src.pagerank import hitung_pagerank


def main():
    ap = argparse.ArgumentParser(description="Ranking kalimat dengan TF-IDF + PageRank")
    ap.add_argument("dokumen", nargs="?", default="data/dokumen.txt")
    ap.add_argument("--threshold", type=float, default=0.1, help="similarity minimum")
    ap.add_argument("--top-k", type=int, default=3, help="tetangga terdekat per kalimat")
    ap.add_argument("--damping", type=float, default=0.85)
    args = ap.parse_args()

    kalimat = pecah_kalimat(baca_dokumen(args.dokumen))
    if len(kalimat) < 2:
        raise SystemExit("Dokumen harus berisi minimal 2 kalimat.")

    matriks, kosakata = buat_tfidf(kalimat)
    sim = hitung_similarity(matriks)
    G = buat_graf(sim, args.threshold, args.top_k)
    skor, iterasi = hitung_pagerank(G, args.damping)
    ranking = sorted(skor, key=skor.get, reverse=True)

    out = Path("output")
    out.mkdir(exist_ok=True)
    with open(out / "similarity.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([""] + [f"K{i + 1}" for i in range(len(kalimat))])
        for i, baris in enumerate(sim):
            w.writerow([f"K{i + 1}"] + [f"{v:.4f}" for v in baris])
    with open(out / "ranking.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["peringkat", "id", "pagerank", "kalimat"])
        for r, i in enumerate(ranking, 1):
            w.writerow([r, f"K{i + 1}", f"{skor[i]:.4f}", kalimat[i]])
    gambar_graf(G, skor, out / "graf.png")

    print(f"Jumlah kalimat : {len(kalimat)}")
    print(f"Jumlah kosakata: {len(kosakata)}")
    print(f"Jumlah sisi    : {G.number_of_edges()}")
    print(f"Iterasi        : {iterasi}\n")
    print("RANKING PAGERANK")
    for r, i in enumerate(ranking, 1):
        print(f"{r:>2}. K{i + 1:<3} {skor[i]:.4f}  {kalimat[i]}")


if __name__ == "__main__":
    main()
