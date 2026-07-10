from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from core.logic import SfaChatbot
import os
import uuid

app = FastAPI(title="SFA Chatbot API", description="API untuk SFA Chatbot (LangChain & Ollama)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request Models
class ChatRequest(BaseModel):
    user_input: str
    session_id: str = None
    region: str = "Bandung"

class ChatResponse(BaseModel):
    answer: str
    sql: str
    data: list
    columns: list
    session_id: str

class TitleRequest(BaseModel):
    text: str
    region: str = "Bandung"

class TitleResponse(BaseModel):
    title: str

# In-memory bot instances per region
bot_instances = {}

def get_bot(region: str) -> SfaChatbot:
    if region not in bot_instances:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        db_path = os.path.join(base_dir, "database", "sfa.db")
        bot_instances[region] = SfaChatbot(user_region=region, db_path=db_path)
    return bot_instances[region]

@app.get("/")
def health_check():
    return {"status": "ok", "service": "SFA Chatbot Backend"}

@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest):
    try:
        session_id = req.session_id or str(uuid.uuid4())
        bot = get_bot(req.region)
        
        result = bot.chat(
            user_input=req.user_input,
            session_id=session_id
        )
        
        return ChatResponse(
            answer=result.get("answer", "Maaf, terjadi kesalahan."),
            sql=result.get("sql", ""),
            data=result.get("data", []),
            columns=result.get("columns", []),
            session_id=session_id
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/title", response_model=TitleResponse)
def title_endpoint(req: TitleRequest):
    try:
        bot = get_bot(req.region)
        title = bot.generate_title(req.text)
        return TitleResponse(title=title)
    except Exception as e:
        return TitleResponse(title="Percakapan Baru")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
