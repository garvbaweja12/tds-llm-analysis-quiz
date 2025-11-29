from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from solver_engine import run_quiz_loop

app = FastAPI()

class QuizRequest(BaseModel):
    email: str
    secret: str
    url: str

@app.post("/quiz")
async def process_quiz(req: QuizRequest):

    print("\n--- QUIZ PROCESS STARTED ---")
    print(f"[QUIZ] START URL: {req.url}")

    if req.secret != "tds_quiz_secret_22f3001401_X9A7":
        raise HTTPException(status_code=403, detail="Invalid secret")

    try:
        result = await run_quiz_loop(
            email=req.email,
            secret=req.secret,
            start_url=req.url,
            max_steps=5
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")

    return {
        "email": req.email,
        "result": result
    }
