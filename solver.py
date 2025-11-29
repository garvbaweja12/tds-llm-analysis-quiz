import requests
from scraper import scrape_page
from llm import analyze_quiz_page

def solve_quiz_task(url, email, secret):
    print(f"\n[QUIZ] Solving: {url}")

    # STEP 1 — SCRAPE PAGE
    text, html = scrape_page(url)

    # STEP 2 — GET PLAN FROM LLM
    plan = analyze_quiz_page(text, html)

    print("\n[QUIZ] PLAN FROM LLM:")
    print(plan)

    # STEP 3 — GENERATE ANSWER USING LLM
    answer = {"answer": "demo-answer", "note": "Replace later"}
    
    # STEP 4 — FIND SUBMIT URL FROM PAGE
    import re
    m = re.search(r'https://[^\s"]+/submit', html)

    if not m:
        # No submit URL on example.com (expected)
        print("[QUIZ] No submit URL found — returning plan only (OK for testing)")
        return {
            "status": "no-submit-url",
            "plan": plan,
            "note": "This is normal for example.com; real quiz pages include a submit URL."
        }

    submit_url = m.group(0)


    # STEP 5 — POST ANSWER
    payload = {
        "email": email,
        "secret": secret,
        "url": url,
        "answer": answer
    }

    print(f"[QUIZ] Sending answer → {submit_url}")
    resp = requests.post(submit_url, json=payload)
    print("[QUIZ] Response:", resp.text)

    return resp.json()
