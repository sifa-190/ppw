import re
from pathlib import Path
from pypdf import PdfReader


def baca_dokumen(sumber):
    """Baca teks dari PDF/TXT (path atau file upload Streamlit)."""
    nama = getattr(sumber, "name", str(sumber)).lower()
    if nama.endswith(".pdf"):
        teks = "\n".join((h.extract_text() or "") for h in PdfReader(sumber).pages)
    elif hasattr(sumber, "read"):
        teks = sumber.read().decode("utf-8", errors="ignore")
    else:
        teks = Path(sumber).read_text(encoding="utf-8", errors="ignore")

    teks = re.sub(r"-\n", "", teks)            # sambung kata yang terpotong di akhir baris
    teks = re.sub(r"\s+", " ", teks)           # rapikan spasi dan baris baru
    # buang daftar pustaka (ambil kemunculan terakhir agar daftar isi tidak ikut terpotong)
    m = list(re.finditer(r"\b(References|REFERENCES|Daftar Pustaka|DAFTAR PUSTAKA)\b", teks))
    if m and m[-1].start() > len(teks) * 0.5:
        teks = teks[: m[-1].start()]
    return teks


def pecah_kalimat(teks, min_kata=6, maks_kata=60):
    """Pecah teks menjadi kalimat dan buang yang terlalu pendek atau panjang."""
    bagian = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", teks)
    hasil = []
    for k in bagian:
        k = k.strip()
        if min_kata <= len(k.split()) <= maks_kata:
            hasil.append(k)
    return hasil