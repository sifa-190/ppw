"""Embedding TF-IDF dan matriks cosine similarity."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOPWORDS = [
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "dalam", "pada",
    "adalah", "ini", "itu", "juga", "atau", "oleh", "dapat", "akan", "namun",
    "secara", "satu", "salah", "perlu", "semakin", "banyak",
]


def buat_tfidf(kalimat):
    vectorizer = TfidfVectorizer(lowercase=True, stop_words=STOPWORDS)
    matriks = vectorizer.fit_transform(kalimat)
    return matriks, vectorizer.get_feature_names_out()


def hitung_similarity(matriks):
    return cosine_similarity(matriks)
