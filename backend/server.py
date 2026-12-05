import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import fitz
import requests
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pptx import Presentation
from pydantic import BaseModel, model_validator
from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
)
from youtube_transcript_api.proxies import GenericProxyConfig

load_dotenv()

# Comma-separated list of deployed frontend URLs, e.g. https://studymate.vercel.app
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
YOUTUBE_REQUEST_TIMEOUT = 12
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
    "youtu.be",
    "www.youtu.be",
}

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

    @model_validator(mode="before")
    @classmethod
    def normalize_url_field(cls, data: Any) -> Any:
        """Accept common URL field aliases so clients do not fail with 422 on key naming."""
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "url" not in normalized or normalized.get("url") is None:
            for alias in ("youtube_url", "video_url", "youtubeUrl", "videoUrl", "link"):
                if alias in normalized and normalized[alias] is not None:
                    normalized["url"] = normalized[alias]
                    break
        if isinstance(normalized.get("url"), str):
            normalized["url"] = normalized["url"].strip()
        return normalized


class ChatRequest(BaseModel):
    question: str
    context: str

def extract_youtube_video_id(raw_url: str) -> Optional[str]:
    """Extract an 11-character YouTube video ID from a YouTube URL."""
    value = (raw_url or "").strip()
    if not value:
        return None
    candidate = value if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value) else f"https://{value}"
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").lower()
    if host not in YOUTUBE_HOSTS:
        return None
    if host in {"youtu.be", "www.youtu.be"}:
        part = parsed.path.lstrip("/").split("/")[0]
        return part if re.fullmatch(r"[A-Za-z0-9_-]{11}", part) else None
    qs_v = parse_qs(parsed.query).get("v", [])
    if qs_v and re.fullmatch(r"[A-Za-z0-9_-]{11}", qs_v[0]):
        return qs_v[0]
    match = re.search(r"/(?:shorts|embed|live|v)/([A-Za-z0-9_-]{11})(?:[/?#]|$)", parsed.path)
    if match:
        return match.group(1)
    return None


def _create_youtube_session() -> requests.Session:
    """Create a requests.Session with a bounded default timeout."""
    session = requests.Session()
    orig_request = session.request

    def timed_request(method: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", YOUTUBE_REQUEST_TIMEOUT)
        return orig_request(method, url, **kwargs)

    session.request = timed_request  # type: ignore[method-assign]
    return session


def fetch_youtube_title(video_id: str, session: requests.Session) -> str:
    """Best-effort lookup of the YouTube video title via oEmbed."""
    try:
        resp = session.get(
            "https://www.youtube.com/oembed",
            params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            timeout=3,
        )
        if resp.ok:
            title = str(resp.json().get("title", "")).strip()
            if title:
                return title
    except Exception:
        pass
    return "YouTube lecture"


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


def get_gemini_client_and_model() -> tuple[genai.Client, str]:
    """Return an initialized Gemini client and configured model name."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "put_your_gemini_api_key_here":
        raise HTTPException(status_code=503, detail="Gemini API key missing. Add GEMINI_API_KEY to backend/.env.")
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    return genai.Client(api_key=api_key), model


def parse_gemini_json(raw: str) -> dict:
    """Strip optional markdown code fences and parse JSON from Gemini."""
    cleaned = (raw or "{}").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    return json.loads(cleaned)


def normalize_generated_material(data: Any, fallback_title: str) -> dict:
    """Normalize generated notes, flashcards, and quiz payloads for the UI."""
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object from AI.")
    notes_raw = data.get("notes") if isinstance(data.get("notes"), dict) else {}
    sections_raw = notes_raw.get("sections") if isinstance(notes_raw.get("sections"), list) else []
    sections = []
    for item in sections_raw:
        if isinstance(item, dict) and str(item.get("body", "")).strip():
            entry: dict[str, str] = {
                "heading": str(item.get("heading") or "Key Concept").strip(),
                "body": str(item.get("body", "")).strip(),
            }
            if item.get("detail"):
                entry["detail"] = str(item["detail"]).strip()
            sections.append(entry)
    notes = {
        "title": str(notes_raw.get("title") or fallback_title).strip(),
        "sections": sections,
    }

    flashcards = []
    for card in data.get("flashcards") if isinstance(data.get("flashcards"), list) else []:
        if isinstance(card, dict) and card.get("question") and card.get("answer"):
            flashcards.append({
                "question": str(card["question"]).strip(),
                "answer": str(card["answer"]).strip(),
            })

    quiz = []
    for q in data.get("quiz") if isinstance(data.get("quiz"), list) else []:
        if not isinstance(q, dict):
            continue
        options = [str(opt).strip() for opt in (q.get("options") or []) if str(opt).strip()]
        if not q.get("question") or len(options) < 2:
            continue
        try:
            idx = int(q.get("answer_index", 0))
        except (TypeError, ValueError):
            idx = 0
        idx = max(0, min(idx, len(options) - 1))
        quiz.append({
            "question": str(q["question"]).strip(),
            "options": options,
            "answer_index": idx,
            "explanation": str(q.get("explanation") or "Review the notes for details.").strip(),
        })

    return {"notes": notes, "flashcards": flashcards, "quiz": quiz}


def gemini_json(prompt: str, fallback_title: str = "Study material") -> dict:
    client, model = get_gemini_client_and_model()
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        parsed = parse_gemini_json(response.text or "{}")
        return normalize_generated_material(parsed, fallback_title)
    except HTTPException:
        raise
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"AI returned an invalid study format: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini request failed: {exc}")


@app.get("/")
def root():
    return {"message": "StudyMate AI API is running"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".ppt", ".pptx", ".docx", ".txt"}:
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
    video_id = extract_youtube_video_id(payload.url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Could not identify a YouTube video ID. Check the link and try again.")
    session = _create_youtube_session()
    proxy_url = os.getenv("YOUTUBE_PROXY_URL", "").strip()
    proxy_config = GenericProxyConfig(https_url=proxy_url) if proxy_url else None
    api = YouTubeTranscriptApi(proxy_config=proxy_config, http_client=session)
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
        text = re.sub(r"\s+", " ", " ".join(snippet.text for snippet in fetched)).strip()
    except (TranscriptsDisabled, NoTranscriptFound, StopIteration):
        raise HTTPException(status_code=422, detail="This video has no captions or transcript available. Try another video, or use Paste Text.")
    except VideoUnavailable:
        raise HTTPException(status_code=404, detail="This video is unavailable, private, or the link is wrong.")
    except (RequestBlocked, IpBlocked):
        raise HTTPException(status_code=429, detail="YouTube is blocking transcript requests from this network. Try again later or use Paste Text.")
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
        raise HTTPException(status_code=504, detail="Could not reach YouTube from this server (connection timed out or blocked). Try Paste Text or upload a document instead.")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Could not fetch the transcript: {exc}")
    if not text:
        raise HTTPException(status_code=422, detail="The transcript for this video is empty.")
    title = fetch_youtube_title(video_id, session)
    return {"title": title, "video_id": video_id, "transcript": text[:50000]}


@app.post("/api/generate")
def generate_material(payload: GenerateRequest):
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Study text is empty.")
    if len(text) > 50000:
        text = text[:50000]
    source_name = (payload.source_name or "Study material").strip() or "Study material"
    prompt = f"""
You are StudyMate AI, a careful educational tutor. Use ONLY the source content below.
Create a valid JSON object with:
- notes: {{ "title": string, "sections": [{{"heading": string, "body": string, "detail": optional string}}] }}
- flashcards: [{{"question": string, "answer": string}}] (5 concise cards)
- quiz: [{{"question": string, "options": [4 strings], "answer_index": integer 0-3, "explanation": string}}] (5 questions)
Keep explanations clear for students. Do not invent facts absent from source. If the source is unclear, say so in notes.
Source name: {source_name}
SOURCE MATERIAL:
{text}
"""
    return gemini_json(prompt, fallback_title=source_name)


@app.post("/api/chat")
def study_chat(payload: ChatRequest):
    question = payload.question.strip()
    context = payload.context.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is empty.")
    if not context:
        raise HTTPException(status_code=400, detail="Please provide study material context.")
    client, model = get_gemini_client_and_model()
    try:
        response = client.models.generate_content(
            model=model,
            contents=(
                "Answer the student's question using ONLY the study material. "
                "If not covered, say it is not in the provided material. Explain simply.\n\n"
                f"STUDY MATERIAL:\n{context[:30000]}\n\nQUESTION:\n{question}"
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini chat request failed: {exc}")
    return {"answer": (response.text or "").strip() or "I could not generate an answer."}
