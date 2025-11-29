from typing import Any, Dict, List, Optional

from scraper import scrape_page
from quiz_solver import solve_quiz_page
from submitter import submit_answer


async def run_quiz_loop(
    email: str,
    secret: str,
    start_url: str,
    max_steps: int = 5,
) -> Dict[str, Any]:
    """
    High-level engine:
      - Follows quiz URL -> solve -> submit -> next URL
      - Stops when no new URL, or on error, or when max_steps reached.
    """
    logs: List[Dict[str, Any]] = []
    current_url: Optional[str] = start_url
    step = 0

    while current_url and step < max_steps:
        step += 1
        logs.append({"event": "step_start", "url": current_url, "step": step})
        print(f"\n--- QUIZ STEP {step} ---")
        print(f"[QUIZ] Fetching: {current_url}")

        # 1. Scrape page (sync function)
        text, html = await scrape_page(current_url)
        logs.append({"event": "scrape_ok", "chars": len(text)})

        # 2. Solve that page
        solve_result = await solve_quiz_page(email, secret, current_url, text, html)

        # If no submit URL: nothing to POST, just return plan
        if solve_result.get("status") == "no-submit-url":
            logs.append({"event": "no_submit_url", "url": current_url})
            return {
                "status": "no-submit-url",
                "url": current_url,
                "plan": solve_result.get("plan"),
                "log": logs,
            }

        submit_url = solve_result["submit_url"]
        payload = solve_result["answer_payload"]

        # 3. Submit answer
        try:
            submit_response = await submit_answer(submit_url, payload)
        except Exception as e:
            logs.append(
                {
                    "event": "submit_error",
                    "error": str(e),
                    "submit_url": submit_url,
                }
            )
            return {
                "status": "submit-error",
                "error": str(e),
                "submit_url": submit_url,
                "log": logs,
            }

        logs.append({"event": "submit_ok", "response": submit_response})

        # Check if there is a next URL
        next_url = submit_response.get("url")
        correct = submit_response.get("correct")

        if not next_url:
            # Quiz finished on this step
            return {
                "status": "done",
                "correct": correct,
                "final_url": current_url,
                "submit_url": submit_url,
                "submit_response": submit_response,
                "log": logs,
            }

        # Otherwise continue loop with new URL
        current_url = next_url

    # Hit max_steps
    return {
        "status": "max-steps-reached",
        "last_url": current_url,
        "log": logs,
    }
