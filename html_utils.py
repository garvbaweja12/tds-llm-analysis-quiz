import re
from bs4 import BeautifulSoup

def extract_submit_url(html):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ")

    match = re.search(r"https?://[^\s\"']+/submit", text)
    return match.group(0) if match else None


def extract_file_urls(html):
    soup = BeautifulSoup(html, "html.parser")
    links = soup.find_all("a")

    files = []
    for a in links:
        href = a.get("href")
        if not href:
            continue
        if href.lower().endswith((".csv", ".pdf", ".json", ".xlsx", ".zip")):
            files.append(href)

    return files


def build_answer_payload(plan, files, email, secret, url):
    # SIMPLE demo mode — replace later with real LLM output
    return {
        "email": email,
        "secret": secret,
        "url": url,
        "answer": "auto-generated"
    }
