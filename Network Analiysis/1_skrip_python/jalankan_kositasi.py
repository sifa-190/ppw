"""Menjalankan seluruh alur ko-sitasi berurutan:
   baca PDF -> ekstrak referensi -> hitung ko-sitasi -> graf.

Contoh:
    python jalankan_kositasi.py
    python jalankan_kositasi.py --min-pasangan 2 --top-node 60
    python jalankan_kositasi.py --tanpa-api            (offline: hanya DOI yang tertulis di PDF)
    python jalankan_kositasi.py --lewati-ekstrak       (pakai referensi.csv yang sudah ada)
"""
import argparse

import analisis_kositasi
import ekstrak_referensi
import graf_kositasi


def main():
    ap = argparse.ArgumentParser(description="Alur ko-sitasi lengkap.")
    ap.add_argument("--pdf-dir", help="folder PDF (default: hasil_slr/pdf)")
    ap.add_argument("--tanpa-api", action="store_true", help="jangan memakai Crossref")
    ap.add_argument("--maks", type=int, default=0, help="batasi jumlah PDF (uji coba)")
    ap.add_argument("--min-pasangan", type=int, default=2)
    ap.add_argument("--top-node", type=int, default=60)
    ap.add_argument("--min-bobot", type=int, default=1, help="graf: gambar pasangan dengan ko-sitasi >= nilai ini")
    ap.add_argument("--lewati-ekstrak", action="store_true", help="pakai referensi.csv yang sudah ada")
    a = ap.parse_args()

    if not a.lewati_ekstrak:
        print("=== 1/3 Ekstrak referensi dari PDF ===")
        arg = []
        if a.pdf_dir:
            arg += ["--pdf-dir", a.pdf_dir]
        if a.tanpa_api:
            arg.append("--tanpa-api")
        if a.maks:
            arg += ["--maks", str(a.maks)]
        ekstrak_referensi.main(arg)
    print("\n=== 2/3 Analisis ko-sitasi ===")
    analisis_kositasi.main(["--min-pasangan", str(a.min_pasangan)])
    print("\n=== 3/3 Graf ko-sitasi ===")
    graf_kositasi.main(["--top-node", str(a.top_node), "--min-bobot", str(a.min_bobot)])


if __name__ == "__main__":
    main()
