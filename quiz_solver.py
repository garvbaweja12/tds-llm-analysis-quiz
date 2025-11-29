# quiz_solver.py

import json
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import aiohttp

from llm import analyze_quiz_page, ask_answer_value
from file_utils import build_files_summary, download_file


# ----------------------------------------------------------
# URL / TEXT HELPERS
# ----------------------------------------------------------

def _extract_submit_url(page_text: str, page_url: str) -> Optional[str]:
    """
    Try to find a submit URL on the page.

    Handles:
      1. Absolute: https://.../submit or https://.../submit?foo=bar
      2. Relative: /submit or /submit?foo=bar
    """
    # 1) Absolute
    m = re.search(r"https?://[^\s\"']+/submit\b[^\s\"']*", page_text)
    if m:
        return m.group(0)

    # 2) Relative
    m = re.search(r"(/submit[^\s\"']*)", page_text)
    if m:
        rel = m.group(1)
        return urljoin(page_url, rel)

    return None


def _extract_file_urls(page_text: str) -> List[str]:
    """
    Find obvious data file links (csv, tsv, txt, json, pdf, xlsx, xls).
    """
    pattern = r"https?://[^\s\"']+\.(?:csv|tsv|txt|json|pdf|xlsx?|xls)"
    urls = re.findall(pattern, page_text, flags=re.IGNORECASE)

    seen: Dict[str, bool] = {}
    out: List[str] = []
    for u in urls:
        if u not in seen:
            seen[u] = True
            out.append(u)
    return out


def _clean_json_block(block: str) -> str:
    """
    Remove JS-style comments and trailing commas from JSON-like blocks.
    """
    lines = []
    for line in block.splitlines():
        line = re.sub(r"//.*", "", line)  # remove // comments
        lines.append(line)
    cleaned = "\n".join(lines)

    # remove trailing commas before } or ]
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    return cleaned


def _extract_answer_template(page_text: str) -> Tuple[Optional[Dict[str, Any]], str]:
    """
    Try to find a JSON template with "email" and "answer".
    Returns (template_dict or None, pretty_json_str).
    """
    candidates = re.findall(
        r"\{[^{}]*\"email\"[^{}]*\"answer\"[^{}]*\}",
        page_text,
        flags=re.DOTALL,
    )

    for cand in candidates:
        cleaned = _clean_json_block(cand)
        try:
            obj = json.loads(cleaned)
            pretty = json.dumps(obj, indent=2)
            return obj, pretty
        except json.JSONDecodeError:
            continue

    return None, ""


async def _fetch_text(url: str, timeout: int = 40) -> str:
    """
    Simple helper to GET a URL and return its text body.
    Used for things like /demo-scrape-data?...
    """
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=timeout) as resp:
            return await resp.text()


def _extract_demo_scrape_data_url(page_text: str, page_url: str) -> Optional[str]:
    """
    Special helper for the demo quiz second page.

    Looks for a relative URL like /demo-scrape-data?email=...
    and returns an absolute URL.
    """
    m = re.search(r"(/demo-scrape-data\?[^\"'\s]+)", page_text)
    if not m:
        return None
    rel = m.group(1)
    return urljoin(page_url, rel)


def _extract_secret_number(text: str) -> Optional[int]:
    """
    Demo data page looks like: "Secret code is 26243 and not 26632."
    Extracts the first integer after 'Secret code is'.
    """
    m = re.search(r"Secret code is\s+(\d+)", text)
    if m:
        return int(m.group(1))
    return None


def _looks_like_placeholder_answer(val: Any) -> bool:
    """
    Heuristic: check if a template 'answer' value is just a placeholder
    like 'anything you want', 'your answer', etc.
    If it's a placeholder, we should NOT trust it and should ask the LLM
    to compute the actual answer instead.
    """
    if not isinstance(val, str):
        return False
    s = val.strip().lower()
    placeholders = [
        "anything you want",
        "your answer",
        "the secret code you scraped",
        "the answer",
    ]
    return any(p in s for p in placeholders)


# ----------------------------------------------------------
# MAIN SOLVER
# ----------------------------------------------------------

async def solve_quiz_page(
    email: str,
    secret: str,
    url: str,
    text: str,
    html: str,
) -> Dict[str, Any]:
    """
    Main per-page solver.

    Returns:
      - {"status": "no-submit-url", "url": url, "plan": "..."}  if it's only instructions
      - {"status": "ok", "submit_url": "...", "answer_payload": {...}} otherwise
    """
    print(f"[QUIZ] Solving page: {url}")

    soup = BeautifulSoup(html, "html.parser")
    page_text = soup.get_text("\n", strip=True)

    # 1. Find submit URL (absolute OR relative)
    submit_url = _extract_submit_url(page_text, url)
    if not submit_url:
        # No submit endpoint => treat as info-only (like an explanation page)
        plan = analyze_quiz_page(text, html)
        print("\n[QUIZ] PLAN FROM LLM:")
        print(plan)
        return {
            "status": "no-submit-url",
            "url": url,
            "plan": plan,
        }

    print(f"[QUIZ] Submit URL: {submit_url}")

    # 2. Data files (CSV, PDF, etc.)
    file_urls = _extract_file_urls(page_text)
    print(f"[QUIZ] Found file URLs: {file_urls}")

    file_paths: List[str] = []
    for f_url in file_urls:
        try:
            local_path, _ = await download_file(f_url)
            file_paths.append(local_path)
        except Exception as e:
            print(f"[QUIZ] Download failed for {f_url}: {e}")

    files_summary = build_files_summary(file_paths)

    # --------------------------------------------------
    # 3. SPECIAL CASE: demo-scrape-data (secret code)
    #    - Fully automatic
    #    - No LLM needed
    # --------------------------------------------------
    demo_data_url = _extract_demo_scrape_data_url(page_text, url)
    if demo_data_url:
        print(f"[QUIZ] Detected demo-scrape-data URL: {demo_data_url}")
        try:
            extra_data_text = await _fetch_text(demo_data_url)
            print(f"[QUIZ] Fetched demo-scrape-data (len={len(extra_data_text)})")
            code = _extract_secret_number(extra_data_text)
            if code is None:
                raise RuntimeError("Could not extract secret code from demo-scrape-data page")

            answer_payload = {
                "email": email,
                "secret": secret,
                "url": url,
                "answer": code,
            }

            return {
                "status": "ok",
                "submit_url": submit_url,
                "answer_payload": answer_payload,
            }

        except Exception as e:
            # If something goes wrong, fall back to generic LLM path below
            print(f"[QUIZ] Demo scrape handling failed: {e}")

    # --------------------------------------------------
    # 4. Generic LLM-based solver for all other pages
    # --------------------------------------------------

    # Combine all data context for the LLM
    data_context = files_summary

    # 4a. Extract JSON answer template (or create a default one)
    template_dict, template_str = _extract_answer_template(page_text)
    if not template_dict:
        template_dict = {
            "email": email,
            "secret": secret,
            "url": url,
            "answer": None,
        }
        template_str = json.dumps(template_dict, indent=2)

    # 4b. Decide how to get "answer"
    answer_value: Any

    # If template already has a concrete, non-placeholder answer
    # AND we have no extra data files, we can trust it as-is.
    # (This covers the demo first page: "answer": "anything you want"
    #  BUT that's a placeholder -> handled by _looks_like_placeholder_answer)
    current_answer = template_dict.get("answer", None)
    if current_answer is not None and not _looks_like_placeholder_answer(current_answer) and not file_paths:
        answer_value = current_answer
    else:
        # Otherwise ask the LLM to compute/decide the answer
        answer_value = ask_answer_value(
            question_context=page_text,
            data_context=data_context,
            answer_template=template_str,
        )

    # 4c. Build final answer payload
    template_dict["email"] = email
    template_dict["secret"] = secret
    template_dict["url"] = url
    template_dict["answer"] = answer_value

    return {
        "status": "ok",
        "submit_url": submit_url,
        "answer_payload": template_dict,
    }
