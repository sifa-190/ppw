"""Langkah 2 - Analisis ko-sitasi.

Ko-sitasi: dua karya A dan B dikatakan ko-sitasi bila keduanya muncul bersama di daftar
referensi SATU jurnal yang sama. Jumlah ko-sitasi(A,B) = banyaknya jurnal dalam korpus yang
mengutip A dan B sekaligus. Makin tinggi, makin kuat hubungan topik A dan B.

Keluaran (hasil_slr/kositasi/):
  pasangan_kositasi.csv   : semua pasangan karya diurutkan dari ko-sitasi tertinggi
  peringkat_kositasi.csv  : peringkat per karya (total kekuatan ko-sitasi dengan karya lain)
"""
import argparse
import itertools
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
HASIL = BASE / "hasil_slr"
REF = HASIL / "referensi"
OUT = HASIL / "kositasi"


def hitung_kositasi(refs_per_sumber, min_pasangan=2):
    """refs_per_sumber: {id_jurnal: set(id_referensi)} -> (frekuensi_kutipan, {(a,b): jumlah})."""
    freq = Counter(r for refs in refs_per_sumber.values() for r in refs)
    layak = {r for r, c in freq.items() if c >= min_pasangan}  # pasangan butuh >= min_pasangan kutipan
    pasangan = Counter()
    for refs in refs_per_sumber.values():
        for a, b in itertools.combinations(sorted(refs & layak), 2):
            pasangan[(a, b)] += 1
    return freq, {p: c for p, c in pasangan.items() if c >= min_pasangan}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Hitung ko-sitasi dari referensi hasil ekstraksi.")
    ap.add_argument("--min-pasangan", type=int, default=2,
                    help="ko-sitasi minimum agar pasangan dicatat (default 2)")
    ap.add_argument("--top", type=int, default=10, help="jumlah baris teratas yang dicetak")
    a = ap.parse_args(argv)

    if not (REF / "referensi.csv").exists():
        raise SystemExit("referensi.csv belum ada. Jalankan ekstrak_referensi.py terlebih dahulu.")
    OUT.mkdir(parents=True, exist_ok=True)

    ref = pd.read_csv(REF / "referensi.csv", encoding="utf-8-sig", dtype=str)
    meta = pd.read_csv(REF / "referensi_meta.csv", encoding="utf-8-sig", dtype=str).fillna("")
    info = {r.kunci: r for r in meta.itertuples()}

    refs_per_sumber = defaultdict(set)
    for r in ref.itertuples():
        refs_per_sumber[r.sumber_kunci].add(r.ref_kunci)
    print(f"Jurnal pengutip: {len(refs_per_sumber)} | referensi unik: {len(set(ref.ref_kunci))}")

    freq, pasangan = hitung_kositasi(refs_per_sumber, a.min_pasangan)
    if not pasangan:
        raise SystemExit("Tidak ada pasangan ko-sitasi. Korpus mungkin terlalu kecil atau referensinya jarang "
                         "beririsan; coba --min-pasangan 1 atau tambah jurnal di SLR.")

    def j(k, f, default=""):
        return getattr(info.get(k), f, default) if k in info else default

    # --- pasangan
    baris = [{"kunci_a": x, "judul_a": j(x, "judul"), "tahun_a": j(x, "tahun"),
              "kunci_b": y, "judul_b": j(y, "judul"), "tahun_b": j(y, "tahun"), "jumlah_kositasi": c}
             for (x, y), c in pasangan.items()]
    dfp = pd.DataFrame(baris).sort_values("jumlah_kositasi", ascending=False).reset_index(drop=True)
    dfp.index += 1
    dfp.index.name = "peringkat"
    dfp.to_csv(OUT / "pasangan_kositasi.csv", encoding="utf-8-sig")

    # --- peringkat per karya
    kekuatan, mitra, maks = Counter(), defaultdict(set), Counter()
    for (x, y), c in pasangan.items():
        for p, q in ((x, y), (y, x)):
            kekuatan[p] += c
            mitra[p].add(q)
            maks[p] = max(maks[p], c)
    dfk = pd.DataFrame([{
        "kunci": k, "judul": j(k, "judul"), "tahun": j(k, "tahun"), "jurnal": j(k, "jurnal"),
        "dikutip_oleh_korpus": freq[k], "jumlah_mitra": len(mitra[k]),
        "kekuatan_kositasi": kekuatan[k], "kositasi_maks": maks[k]} for k in kekuatan]
    ).sort_values(["kekuatan_kositasi", "dikutip_oleh_korpus"], ascending=False).reset_index(drop=True)
    dfk.index += 1
    dfk.index.name = "peringkat"
    dfk.to_csv(OUT / "peringkat_kositasi.csv", encoding="utf-8-sig")

    pd.set_option("display.width", 200, "display.max_colwidth", 55)
    print(f"\nPasangan ko-sitasi: {len(dfp)} | karya yang terlibat: {len(dfk)}")
    teratas = dfp.iloc[0]
    print(f"\n>>> Ko-sitasi TERTINGGI: {teratas.jumlah_kositasi} jurnal mengutip keduanya:")
    print(f"    A: {teratas.judul_a or teratas.kunci_a} ({teratas.tahun_a})")
    print(f"    B: {teratas.judul_b or teratas.kunci_b} ({teratas.tahun_b})")
    print(f"\n{a.top} pasangan teratas:")
    print(dfp.head(a.top)[["judul_a", "judul_b", "jumlah_kositasi"]].to_string())
    print(f"\n{a.top} karya dengan kekuatan ko-sitasi tertinggi:")
    print(dfk.head(a.top)[["judul", "tahun", "dikutip_oleh_korpus", "jumlah_mitra", "kekuatan_kositasi"]].to_string())
    print(f"\nTersimpan di: {OUT}")


if __name__ == "__main__":
    main()
