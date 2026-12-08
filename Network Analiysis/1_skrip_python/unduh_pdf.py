"""
unduh_pdf.py - Unduh PDF open access dari hasil_slr/hasil_gabungan.csv
dan catat artikel yang PDF-nya tidak bisa diunduh.

Cara pakai (PowerShell, di folder yang sama dengan slr_fetch.py):
    python unduh_pdf.py --email anda@kampus.ac.id
Kalau tugas dibagi per mahasiswa (misal Anda orang ke-2 dari 5):
    python unduh_pdf.py --email anda@kampus.ac.id --bagian 2 --jumlah 5

Hasil:
    hasil_slr/pdf/            -> file PDF yang berhasil diunduh
    hasil_slr/pdf_berhasil.csv
    hasil_slr/pdf_gagal.csv   -> daftar referensi yang PDF-nya tidak bisa diunduh
"""
import argparse
import csv
import os
import re
import time

import requests

CSV_MASUK = os.path.join("hasil_slr", "hasil_gabungan.csv")
FOLDER_PDF = os.path.join("hasil_slr", "pdf")
HEADERS = {"User-Agent": "Mozilla/5.0 (SLR-student-script)"}


def cari_kolom(header, kandidat):
    for h in header:
        if h.strip().lower() in kandidat:
            return h
    return None


def nama_file_aman(teks, maks=80):
    teks = re.sub(r"[^\w\s-]", "", teks or "").strip()
    return re.sub(r"\s+", "_", teks)[:maks] or "tanpa_judul"


def url_unpaywall(doi, email):
    try:
        r = requests.get(f"https://api.unpaywall.org/v2/{doi}",
                         params={"email": email}, timeout=30)
        if r.status_code != 200:
            return []
        data = r.json()
        urls = []
        for loc in [data.get("best_oa_location")] + (data.get("oa_locations") or []):
            if loc and loc.get("url_for_pdf"):
                urls.append(loc["url_for_pdf"])
        return urls
    except Exception:
        return []


def url_openalex(doi, email):
    try:
        r = requests.get(f"https://api.openalex.org/works/doi:{doi}",
                         params={"mailto": email}, timeout=30)
        if r.status_code != 200:
            return []
        data = r.json()
        urls = []
        best = data.get("best_oa_location") or {}
        if best.get("pdf_url"):
            urls.append(best["pdf_url"])
        for loc in data.get("locations") or []:
            if loc.get("pdf_url"):
                urls.append(loc["pdf_url"])
        return urls
    except Exception:
        return []


def coba_unduh(url, tujuan):
    try:
        r = requests.get(url, headers=HEADERS, timeout=60, allow_redirects=True)
        if r.status_code == 200 and r.content[:4] == b"%PDF":
            with open(tujuan, "wb") as f:
                f.write(r.content)
            return True
    except Exception:
        pass
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--email", required=True, help="email kampus (wajib untuk Unpaywall)")
    p.add_argument("--csv", default=CSV_MASUK)
    p.add_argument("--bagian", type=int, default=1, help="nomor bagian Anda (mulai 1)")
    p.add_argument("--jumlah", type=int, default=1, help="jumlah total pembagian")
    a = p.parse_args()

    with open(a.csv, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        baris = list(reader)

    k_doi = cari_kolom(header, {"doi"})
    k_judul = cari_kolom(header, {"title", "judul", "ti"})
    k_tahun = cari_kolom(header, {"year", "tahun", "py", "publication_year"})
    k_penulis = cari_kolom(header, {"authors", "author", "penulis", "au"})
    k_sumber = cari_kolom(header, {"source", "database", "sumber", "db"})
    if not k_doi:
        raise SystemExit(f"Kolom DOI tidak ditemukan. Kolom yang ada: {header}")

    # Pembagian berurutan supaya tiap mahasiswa tahu rentang nomornya
    n = len(baris)
    ukuran = -(-n // a.jumlah)
    mulai = (a.bagian - 1) * ukuran
    akhir = min(mulai + ukuran, n)
    print(f"Total {n} artikel. Bagian {a.bagian}/{a.jumlah}: nomor {mulai + 1}–{akhir}")

    os.makedirs(FOLDER_PDF, exist_ok=True)
    berhasil, gagal = [], []

    for i in range(mulai, akhir):
        b = baris[i]
        no = i + 1
        doi = (b.get(k_doi) or "").strip().replace("https://doi.org/", "")
        judul = b.get(k_judul, "") if k_judul else ""
        info = {
            "No": no,
            "Judul": judul,
            "Penulis": b.get(k_penulis, "") if k_penulis else "",
            "Tahun": b.get(k_tahun, "") if k_tahun else "",
            "DOI": doi,
            "Database": b.get(k_sumber, "") if k_sumber else "",
        }
        if not doi:
            gagal.append({**info, "Keterangan": "Tidak ada DOI"})
            print(f"[{no}] GAGAL - tidak ada DOI")
            continue

        tujuan = os.path.join(FOLDER_PDF, f"{no:04d}_{nama_file_aman(judul)}.pdf")
        if os.path.exists(tujuan):
            berhasil.append({**info, "File": os.path.basename(tujuan)})
            continue

        urls = list(dict.fromkeys(url_unpaywall(doi, a.email) + url_openalex(doi, a.email)))
        ok = any(coba_unduh(u, tujuan) for u in urls)
        if ok:
            berhasil.append({**info, "File": os.path.basename(tujuan)})
            print(f"[{no}] OK")
        else:
            ket = "Tidak open access (paywall)" if not urls else "Link OA ada tapi gagal diunduh"
            gagal.append({**info, "Keterangan": ket, "Link": f"https://doi.org/{doi}"})
            print(f"[{no}] GAGAL - {ket}")
        time.sleep(1)

    akhiran = f"_bagian{a.bagian}" if a.jumlah > 1 else ""
    for nama, data in [("pdf_berhasil", berhasil), ("pdf_gagal", gagal)]:
        if not data:
            continue
        path = os.path.join("hasil_slr", f"{nama}{akhiran}.csv")
        kolom = list(dict.fromkeys(k for d in data for k in d))
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=kolom)
            w.writeheader()
            w.writerows(data)
        print(f"Disimpan: {path} ({len(data)} artikel)")


if __name__ == "__main__":
    main()
    