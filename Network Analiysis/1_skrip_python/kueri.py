# =============================================================================
# kueri.py — Kueri pencarian SLR (dibaca otomatis oleh slr_fetch.py)
# Tulis kueri seperti biasa: tanda kutip ganda di dalam kueri TIDAK perlu di-escape.
# Setiap baris diapit tanda kutip tunggal '...', dan baris-baris itu otomatis tersambung.
# Jangan lupa spasi di akhir baris (sebelum tanda kutip penutup) agar kata tidak menempel.
# =============================================================================
# KATA KUNCI BARU (dari file "Kata Kunci baru.txt"):
#   (1) Data      : "Sentinel-2" OR "multispectral imagery" OR "optical satellite data" OR "agricultural fields"
#   (2) Metode    : "cloud removal" OR "cloud reconstruction" OR "gap-filling" OR "deep learning" OR "CNN" OR "GAN" OR "Transformer"
#   (3) Pembanding: "traditional methods" OR "cloud masking" OR "without cloud removal" OR "statistical methods"
#   (4) Metrik    : "classification accuracy" OR "Overall Accuracy" OR "OA" OR "F1-Score" OR "Kappa coefficient" OR "performance improvement"
#   (5) Domain    : "agricultural land cover classification" OR "crop type mapping" OR "precision agriculture" OR "remote sensing"
# =============================================================================

TAHUN_MULAI = 2019
TAHUN_AKHIR = 2026

# --- Scopus (LIMIT-TO tidak berlaku di API; pakai DOCTYPE() dan LANGUAGE()) ---
SCOPUS = (
    'TITLE-ABS-KEY(("clinic information system" OR "clinic management system" '
    'OR "electronic medical record" OR "health information system") '
    'AND ("web-based" OR "web application" OR "integrated system") '
    'AND ("system development" OR "system design" OR "usability" '
    'OR "user acceptance" OR "implementation")) '
    'AND (DOCTYPE(ar) OR DOCTYPE(cp)) AND LANGUAGE(english)'
)

# --- Web of Science (TS = Topic) ---
WOS = (
    'TS=("clinic information system" OR "clinic management system" '
    'OR "electronic medical record" OR "health information system") '
    'AND TS=("web-based" OR "web application" OR "integrated system") '
    'AND TS=("system development" OR "system design" OR "usability" '
    'OR "user acceptance" OR "implementation")'
)

# --- ScienceDirect: field "title" (judul) AND "qs" (isi lengkap), masing-masing maks 250 karakter.
#     ScienceDirect juga membatasi jumlah operator Boolean per field (sekitar 8),
#     jadi kueri dipecah menjadi 2 bagian; hasilnya digabung & duplikat dihapus oleh slr_fetch.py.
#     Kelompok (3) dan (4) tidak dimasukkan karena batas operator -> laporkan di bagian Metode.
SCIENCEDIRECT = [
    {   # Bagian A: sistem informasi klinik + berbasis web
        "title": (
            '"clinic information system" OR "clinic management system" '
            'OR "electronic medical record" OR "health information system"'
        ),
        "qs": (
            '("web-based" OR "web application") '
            'AND ("system development" OR "system design" OR "implementation" OR "usability")'
        ),
    },
    {   # Bagian B: konteks layanan primer / praktik bersama
        "title": (
            '"outpatient clinic" OR "primary care" OR "group practice" '
            'OR "healthcare service management"'
        ),
        "qs": (
            '("clinic information system" OR "electronic medical record" '
            'OR "clinic management system") '
            'AND ("web-based" OR "web application" OR "integrated system")'
        ),
    },
]