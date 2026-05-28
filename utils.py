#utils.py
from urllib.parse import urlparse


def clean_text(element):
    if not element:
        return "N/A"
    text = element.get_text(" ", strip=True)
    text = " ".join(text.split())
    return text if text else "N/A"


def extract_base_url(url):
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"