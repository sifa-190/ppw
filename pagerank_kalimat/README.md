# Ranking Kalimat: TF-IDF + Cosine Similarity + PageRank

## Cara menjalankan
    pip install -r requirements.txt
    python main.py                               # memakai data/dokumen.txt
    python main.py data/file_anda.pdf            # .txt, .docx, atau .pdf
    python main.py --threshold 0.2 --top-k 2     # batasi sisi lebih ketat

Hasil ada di folder output/: similarity.csv, ranking.csv, graf.png

## Versi web (Streamlit)
    pip install -r requirements.txt
    streamlit run app.py
