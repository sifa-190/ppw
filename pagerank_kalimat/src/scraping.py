"""Mengambil teks paragraf dari halaman web."""
import requests
from bs4 import BeautifulSoup


def scrape_url(url):
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    soup = BeautifulSoup(r.content, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()
    akar = soup.find("article") or soup
    paragraf = [p.get_text(" ", strip=True) for p in akar.find_all("p")]
    return "\n".join(p for p in paragraf if p)
