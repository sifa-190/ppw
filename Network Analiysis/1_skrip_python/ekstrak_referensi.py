"""Langkah 1 - Ekstraksi daftar referensi dari PDF jurnal hasil SLR (hasil_slr/pdf/*.pdf).

Alur per PDF:
  1. baca teks (PyMuPDF), cari bagian "References / Daftar Pustaka"
  2. pecah menjadi butir referensi (gaya bernomor [1] / 1. atau gaya penulis-tahun APA)
  3. identitas tiap referensi = DOI. Bila DOI ada di teks -> dipakai langsung;
     bila tidak ada -> dicari lewat Crossref (judul harus cocok dengan teks referensi)
  4. referensi yang tidak teridentifikasi tidak ikut dihitung (dicatat di referensi_teks.csv)

Agar dua jurnal yang mengutip karya yang sama dikenali sebagai ko-sitasi, setiap karya perlu
identitas yang sama antarjurnal; itu sebabnya DOI dipakai sebagai kunci.

Keluaran (hasil_slr/referensi/):
  referensi.csv       : jurnal_pengutip -> referensi (dipakai langkah berikutnya)
  referensi_meta.csv  : judul, tahun, jurnal tiap karya yang dikutip
  referensi_teks.csv  : SEMUA teks referensi mentah + statusnya (untuk diperiksa/dilampirkan)
  ringkasan_pdf.csv   : kualitas ekstraksi per PDF
  tanpa_referensi.csv : PDF yang bagian referensinya tidak terbaca
"""
import argparse
import hashlib
import json
import os
import re
import time
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd
import requests

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None

BASE = Path(__file__).resolve().parent
HASIL = BASE / "hasil_slr"
PDF_DIR = HASIL / "pdf"
OUT = HASIL / "referensi"
CROSSREF = "https://api.crossref.org"
EMAIL = os.getenv("SLR_EMAIL", "")  # opsional: email Anda, membuat Crossref lebih ramah (polite pool)
JEDA = 0.12
UA = f"SLR-Kositasi/1.0 (tugas kuliah; mailto:{EMAIL or 'tidak-diisi'})"


# ------------------------------------------------------------------ utilitas
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")


def norm_doi(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ""
    s = str(x).strip().lower()
    for p in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if s.startswith(p):
            s = s[len(p):]
    s = s.strip().rstrip(".,;:)]}>'\"")
    return s if s.startswith("10.") else ""


def cari_doi(teks):
    hasil = []
    for m in DOI_RE.finditer(teks):
        d = norm_doi(m.group(0))
        if d and d not in hasil:
            hasil.append(d)
    return hasil


def kata(teks):
    return re.findall(r"[a-z0-9]+", teks.lower())


def api_get(url, params=None, coba=3):
    """GET JSON dengan percobaan ulang. Mengembalikan None jika gagal."""
    params = dict(params or {})
    if EMAIL:
        params["mailto"] = EMAIL
    for i in range(coba):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": UA}, timeout=25)
        except requests.RequestException:
            time.sleep(1.5 ** i)
            continue
        if r.status_code == 200:
            try:
                return r.json()
            except ValueError:
                return None
        if r.status_code == 429:
            time.sleep(float(r.headers.get("Retry-After", 2)) + 1)
            continue
        if r.status_code in (400, 404):
            return None
        time.sleep(1.5 ** i)
    return None


# ------------------------------------------------------------------ membaca PDF
def baca_teks(path):
    if fitz is None:
        raise SystemExit("Library PyMuPDF belum terpasang. Jalankan:  python -m pip install pymupdf")
    with fitz.open(path) as doc:
        teks = "\n".join(p.get_text() for p in doc)
    teks = teks.replace("­", "")
    return re.sub(r"-\n(?=[a-z])", "", teks)  # sambung kata yang terpotong di akhir baris


JUDUL_REF = re.compile(
    r"^\s*(?:\d{1,2}[.)]?\s*)?(?:references?(?:\s+list)?|bibliography|daftar\s+pustaka|referensi|"
    r"literature\s+cited|works\s+cited)\s*:?\s*$", re.I | re.M)
AKHIR_REF = re.compile(
    r"^\s*(?:appendix|appendices|supplementary|supporting\s+information|lampiran|"
    r"author\s+biograph|biograph(?:y|ies))", re.I | re.M)


def bagian_referensi(teks):
    for m in reversed(list(JUDUL_REF.finditer(teks))):
        isi = teks[m.end():]
        if len(isi.strip()) > 300:
            akhir = AKHIR_REF.search(isi)
            return isi[:akhir.start()] if akhir else isi
    return ""


NOMOR = re.compile(r"(?m)^[ \t]*(?:\[(\d{1,3})\]|(\d{1,3})[.)])[ \t]*\n?[ \t]*(?=\S)")
AUTOR = re.compile(r"^[A-ZÀ-Ý][A-Za-zÀ-ÿ'’`\-]+(?:\s[A-Za-zÀ-ÿ'’\-]+)?,\s+(?:[A-Z]\.|[A-Z][a-z]+\s)")
SAMBUNG_DOI = re.compile(r"(?:10\.\d{4,9}/\S*|doi\.org/?|doi:?)$", re.I)


def gabung_baris(blok):
    """Gabungkan baris sebuah referensi menjadi satu; DOI yang terpotong disambung tanpa spasi."""
    baris = [b.strip() for b in blok.splitlines() if b.strip()]
    hasil = ""
    for b in baris:
        if not hasil:
            hasil = b
        elif SAMBUNG_DOI.search(hasil):
            hasil += b
        else:
            hasil += " " + b
    return re.sub(r"\s+", " ", hasil).strip()


def pecah_bernomor(isi):
    cocok = [(m.start(), m.end(), int(m.group(1) or m.group(2))) for m in NOMOR.finditer(isi)]
    pilih, harap = [], None
    for s, e, n in cocok:
        if harap is None:
            if n <= 2:
                pilih.append((s, e)); harap = n + 1
        elif n == harap:
            pilih.append((s, e)); harap = n + 1
    if len(pilih) < 5:
        return None
    refs = []
    for i, (s, e) in enumerate(pilih):
        akhir = pilih[i + 1][0] if i + 1 < len(pilih) else len(isi)
        refs.append(gabung_baris(isi[e:akhir]))
    return refs


def pecah_penulis_tahun(isi):
    refs, buf = [], ""
    for b in (x.strip() for x in isi.splitlines()):
        if not b or re.fullmatch(r"\d{1,4}", b):  # baris kosong / nomor halaman
            continue
        if buf and AUTOR.match(b) and re.search(r"[.)\]\d]\s*$", buf) and len(buf) > 40:
            refs.append(gabung_baris(buf)); buf = b
        else:
            buf = f"{buf}\n{b}" if buf else b
    if buf:
        refs.append(gabung_baris(buf))
    return refs


def pecah_referensi(isi):
    refs = pecah_bernomor(isi) or pecah_penulis_tahun(isi)
    return [r for r in refs if len(r) >= 25]  # buang serpihan terlalu pendek


# ------------------------------------------------------------------ identitas PDF
def info_dari_nama(path):
    m = re.match(r"^(\d+)[_\-\s]+(.*)$", path.stem)
    kode, judul = (m.group(1), m.group(2)) if m else (path.stem, path.stem)
    return f"P{kode}", judul.replace("_", " ").strip()


def muat_gabungan():
    """Opsional: lengkapi judul/tahun/DOI dari hasil_gabungan.csv (dicocokkan lewat judul)."""
    f = HASIL / "hasil_gabungan.csv"
    if not f.exists():
        return []
    try:
        df = pd.read_csv(f, sep=None, engine="python", encoding="utf-8-sig", dtype=str).fillna("")
    except Exception:
        return []

    def kol(*nama):
        for n in nama:
            for c in df.columns:
                if str(c).strip().lower() == n:
                    return c
        return None
    kj, kt, kd = kol("title", "judul", "article title"), kol("year", "tahun", "publication year"), kol("doi")
    if kj is None:
        return []
    return [{"judul": r[kj], "tahun": r[kt] if kt else "", "doi": norm_doi(r[kd]) if kd else ""}
            for _, r in df.iterrows()]


def cocokkan(judul_nama, gabungan):
    kunci = " ".join(kata(judul_nama))[:60]
    if len(kunci) < 15:
        return None
    terbaik, skor = None, 0.0
    for g in gabungan:
        t = " ".join(kata(g["judul"]))[:len(kunci)]
        s = SequenceMatcher(None, kunci, t).ratio()
        if s > skor:
            terbaik, skor = g, s
    return terbaik if skor >= 0.9 else None


# ------------------------------------------------------------------ Crossref
def _meta_crossref(item):
    judul = (item.get("title") or [""])[0]
    tahun = ""
    try:
        tahun = (item.get("issued") or {}).get("date-parts", [[""]])[0][0] or ""
    except (IndexError, TypeError):
        pass
    return {"doi": norm_doi(item.get("DOI")), "judul": re.sub(r"<[^>]+>", "", judul), "tahun": tahun,
            "jurnal": (item.get("container-title") or [""])[0],
            "dikutip_global": item.get("is-referenced-by-count") or 0}


def cari_doi_crossref(teks_ref, cache):
    """Cari DOI untuk referensi tanpa DOI. Diterima hanya jika judul hasil cocok dengan teks referensi."""
    q = teks_ref[:300]
    h = hashlib.sha1(q.encode("utf-8")).hexdigest()
    res = cache.setdefault("resolusi", {})
    if h not in res:
        js = api_get(f"{CROSSREF}/works", {"query.bibliographic": q, "rows": 1,
                                           "select": "DOI,title,issued,container-title,is-referenced-by-count"})
        item = ((js or {}).get("message", {}).get("items") or [None])[0]
        hasil = None
        if item:
            m = _meta_crossref(item)
            kt, kr = set(kata(m["judul"])), set(kata(teks_ref))
            if len(kt) >= 3 and len(kt & kr) / len(kt) >= 0.8 and (not m["tahun"] or str(m["tahun"]) in teks_ref):
                hasil = m
        res[h] = hasil
        time.sleep(JEDA)
    return res[h]


def ambil_meta_doi(dois, cache):
    meta = cache.setdefault("meta", {})
    perlu = [d for d in dois if d not in meta and "," not in d]
    for i in range(0, len(perlu), 40):
        grup = perlu[i:i + 40]
        js = api_get(f"{CROSSREF}/works", {"filter": ",".join("doi:" + d for d in grup), "rows": 100,
                                           "select": "DOI,title,issued,container-title,is-referenced-by-count"})
        ada = {}
        for it in (js or {}).get("message", {}).get("items", []):
            m = _meta_crossref(it)
            ada[m["doi"]] = m
        for d in grup:
            meta[d] = ada.get(d)
        time.sleep(JEDA)


def muat_cache():
    f = OUT / "cache_api.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


# ------------------------------------------------------------------ utama
def main(argv=None):
    ap = argparse.ArgumentParser(description="Ekstrak referensi dari PDF jurnal hasil SLR.")
    ap.add_argument("--pdf-dir", default=str(PDF_DIR), help="folder PDF (default hasil_slr/pdf)")
    ap.add_argument("--tanpa-api", action="store_true",
                    help="jangan memakai Crossref (hanya referensi yang DOI-nya tertulis di PDF)")
    ap.add_argument("--maks", type=int, default=0, help="batasi jumlah PDF (uji coba)")
    a = ap.parse_args(argv)

    pdfs = sorted(Path(a.pdf_dir).glob("*.pdf"))
    if a.maks:
        pdfs = pdfs[:a.maks]
    if not pdfs:
        raise SystemExit(f"Tidak ada PDF di {a.pdf_dir}")
    OUT.mkdir(parents=True, exist_ok=True)
    cache = muat_cache()
    gabungan = muat_gabungan()
    print(f"PDF ditemukan: {len(pdfs)}  | mode Crossref: {'mati' if a.tanpa_api else 'hidup'}")

    teks_rows, ringkas, tanpa, per_sumber = [], [], [], []
    meta_out = {}
    for n, pdf in enumerate(pdfs, 1):
        kode, judul = info_dari_nama(pdf)
        g = cocokkan(judul, gabungan)
        tahun_s, doi_sendiri = (g["tahun"], g["doi"]) if g else ("", "")
        if g and g["judul"]:
            judul = g["judul"]
        try:
            teks = baca_teks(pdf)
        except Exception as e:
            tanpa.append({"berkas": pdf.name, "alasan": f"gagal dibaca: {str(e)[:80]}"})
            continue
        if not doi_sendiri:  # DOI jurnal itu sendiri biasanya ada di halaman awal
            awal = cari_doi(teks[:4000])
            doi_sendiri = awal[0] if awal else ""
        isi = bagian_referensi(teks)
        refs = pecah_referensi(isi) if isi else []
        if not refs:
            tanpa.append({"berkas": pdf.name, "alasan": "bagian referensi tidak ditemukan "
                                                        "(mungkin PDF hasil pindai/gambar)"})
            print(f"[{n}/{len(pdfs)}] {pdf.name[:60]}: referensi tidak terbaca")
            continue

        kunci_set, n_doi, n_cr = set(), 0, 0
        for i, r in enumerate(refs, 1):
            dois, status, m = cari_doi(r), "", None
            if dois:
                d, status, n_doi = dois[0], "doi_di_teks", n_doi + 1
            elif not a.tanpa_api:
                m = cari_doi_crossref(r, cache)
                d = m["doi"] if m else ""
                if d:
                    status, n_cr = "crossref", n_cr + 1
                    meta_out.setdefault(d, m)
            else:
                d = ""
            if not d:
                status = "tidak_teridentifikasi"
            elif d != doi_sendiri:
                kunci_set.add(d)
            teks_rows.append({"jurnal": pdf.name, "no": i, "teks_referensi": r, "doi": d, "status": status})

        per_sumber.append({"kunci": kode, "judul": judul, "tahun": tahun_s, "refs": kunci_set})
        ringkas.append({"berkas": pdf.name, "referensi_terdeteksi": len(refs), "doi_di_teks": n_doi,
                        "lewat_crossref": n_cr, "teridentifikasi": len(kunci_set)})
        print(f"[{n}/{len(pdfs)}] {pdf.name[:55]:55s} ref={len(refs):3d}  DOI={n_doi:3d}  crossref={n_cr:3d}")

    # metadata karya yang dikutip (judul/tahun/jurnal)
    semua = sorted({d for s in per_sumber for d in s["refs"]})
    if not a.tanpa_api:
        print(f"Mengambil metadata {len(semua)} karya yang dikutip ...")
        ambil_meta_doi([d for d in semua if d not in meta_out], cache)
        for d in semua:
            m = cache.get("meta", {}).get(d)
            if m and d not in meta_out:
                meta_out[d] = m
    (OUT / "cache_api.json").write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    baris = [{"sumber_kunci": s["kunci"], "sumber_judul": s["judul"], "sumber_tahun": s["tahun"], "ref_kunci": d}
             for s in per_sumber for d in sorted(s["refs"])]
    meta_rows = [{"kunci": d, "doi": d, **{k: (meta_out.get(d) or {}).get(k, "") for k in
                                           ("judul", "tahun", "jurnal", "dikutip_global")}} for d in semua]
    tulis = lambda rows, nama, kol=None: pd.DataFrame(rows, columns=kol).to_csv(
        OUT / nama, index=False, encoding="utf-8-sig")
    tulis(baris, "referensi.csv", ["sumber_kunci", "sumber_judul", "sumber_tahun", "ref_kunci"])
    tulis(meta_rows, "referensi_meta.csv", ["kunci", "doi", "judul", "tahun", "jurnal", "dikutip_global"])
    tulis(teks_rows, "referensi_teks.csv", ["jurnal", "no", "teks_referensi", "doi", "status"])
    tulis(ringkas, "ringkasan_pdf.csv", ["berkas", "referensi_terdeteksi", "doi_di_teks", "lewat_crossref",
                                         "teridentifikasi"])
    tulis(tanpa, "tanpa_referensi.csv", ["berkas", "alasan"])

    total = sum(r["referensi_terdeteksi"] for r in ringkas)
    ident = sum(r["doi_di_teks"] + r["lewat_crossref"] for r in ringkas)
    print(f"\nSelesai. PDF terbaca: {len(per_sumber)}/{len(pdfs)} | referensi terdeteksi: {total} "
          f"| teridentifikasi (punya DOI): {ident} ({100 * ident / max(total, 1):.0f}%) | karya unik: {len(semua)}")
    if tanpa:
        print(f"PDF tanpa referensi terbaca: {len(tanpa)} -> {OUT / 'tanpa_referensi.csv'}")
    return len(per_sumber)


if __name__ == "__main__":
    main()
