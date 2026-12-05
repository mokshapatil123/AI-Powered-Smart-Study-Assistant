import os
import re
import tempfile
from pathlib import Path
from typing import Optional

import fitz
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pptx import Presentation
from pydantic import BaseModel
from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
)

load_dotenv()

# Comma-separated list of deployed frontend URLs, e.g. https://studymate.vercel.app
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]

app = FastAPI(title="StudyMate AI API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    text: str
    source_name: Optional[str] = "Study material"

class YouTubeRequest(BaseModel):
    url: str

def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with fitz.open(path) as doc:
            return "\n".join(page.get_text() for page in doc)
    if suffix in (".ppt", ".pptx"):
        if suffix == ".ppt":
            raise ValueError("Legacy .ppt files are not supported by this prototype. Save as .pptx and upload again.")
        prs = Presentation(path)
        chunks = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    chunks.append(shape.text)
        return "\n".join(chunks)
    if suffix == ".docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError("Supported formats: PDF, PPTX, DOCX and TXT.")

def gemini_json(prompt: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Gemini API key missing. Add GEMINI_API_KEY to backend/.env.")
    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    import json
    raw = response.text or "{}"
    return json.loads(raw)

@app.get("/")
def root():
    return {"message": "StudyMate AI API is running"}

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".pptx", ".docx", ".txt"}:
        raise HTTPException(status_code=400, detail="Please upload PDF, PPTX, DOCX or TXT.")
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File is larger than 15 MB.")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(data)
            temp_path = Path(tmp.name)
        text = extract_text(temp_path)
        if not text.strip():
            raise HTTPException(status_code=422, detail="No readable text found. Scanned PDFs need OCR, which is not included in this prototype.")
        return {"filename": file.filename, "text": text[:50000]}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

@app.post("/api/youtube/transcript")
def youtube_transcript(payload: YouTubeRequest):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", payload.url)
    if not match:
        raise HTTPException(status_code=400, detail="Could not identify a YouTube video ID.")
    video_id = match.group(1)
    api = YouTubeTranscriptApi()
    try:
        transcript_list = api.list(video_id)
        try:
            transcript = transcript_list.find_transcript(["en", "en-US", "en-GB", "hi"])
        except NoTranscriptFound:
            # Fall back to any available caption track (manual or auto-generated).
            transcript = next(iter(transcript_list))
            if transcript.is_translatable and not transcript.language_code.startswith("en"):
                transcript = transcript.translate("en")
        fetched = transcript.fetch()
        text = " ".join(snippet.text for snippet in fetched).replace("\n", " ")
    except (TranscriptsDisabled, NoTranscriptFound, StopIteration):
        raise HTTPException(status_code=422, detail="This video has no captions or transcript available. Try another video, or use Paste Text.")
    except VideoUnavailable:
        raise HTTPException(status_code=404, detail="This video is unavailable, private, or the link is wrong.")
    except (RequestBlocked, IpBlocked):
        raise HTTPException(status_code=429, detail="YouTube is blocking transcript requests from this network. Try again later or from another network.")
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not fetch the transcript: {exc}")
    if not text.strip():
        raise HTTPException(status_code=422, detail="The transcript for this video is empty.")
    return {"title": "YouTube lecture", "transcript": text[:50000]}

@app.post("/api/generate")
def generate_material(payload: GenerateRequest):
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Study text is empty.")
    if len(text) > 50000:
        text = text[:50000]
    prompt = f"""
You are StudyMate AI, a careful educational tutor. Use ONLY the source content below.
Create a valid JSON object with:
- notes: {{ "title": string, "sections": [{{"heading": string, "body": string, "detail": optional string}}] }}
- flashcards: [{{"question": string, "answer": string}}] (5 concise cards)
- quiz: [{{"question": string, "options": [4 strings], "answer_index": integer 0-3, "explanation": string}}] (5 questions)
Keep explanations clear for students. Do not invent facts absent from source. If the source is unclear, say so in notes.
Source name: {payload.source_name}
SOURCE MATERIAL:
{text}
"""
    return gemini_json(prompt)

@app.post("/api/chat")
def study_chat(payload: dict):
    question = str(payload.get("question", "")).strip()
    context = str(payload.get("context", "")).strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is empty.")
    if not context:
        raise HTTPException(status_code=400, detail="Please provide study material context.")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Gemini API key missing.")
    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    response = client.models.generate_content(
        model=model,
        contents=f"Answer the student's question using ONLY the study material. If not covered, say it is not in the provided material. Explain simply.\n\nSTUDY MATERIAL:\n{context[:30000]}\n\nQUESTION:\n{question}"
    )
    return {"answer": response.text or "I could not generate an answer."}
