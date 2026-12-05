import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import fitz
import pytest
import requests
from docx import Document
from fastapi.testclient import TestClient
from pptx import Presentation
from youtube_transcript_api import (
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402

client = TestClient(server.app)


def test_health_and_root():
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["message"] == "StudyMate AI API is running"

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=10", "dQw4w9WgXcQ"),
        ("https://m.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/live/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://vimeo.com/123456789", None),
        ("not-a-video", None),
        ("", None),
    ],
)
def test_extract_youtube_video_id(raw, expected):
    assert server.extract_youtube_video_id(raw) == expected


def test_parse_and_normalize_generated_material():
    fenced = '```json\n{"notes":{"title":"Test","sections":[{"heading":"H1","body":"B1"}]},"flashcards":[{"question":"Q","answer":"A"}],"quiz":[{"question":"QQ","options":["A","B","C","D"],"answer_index":9,"explanation":"Why"}]}\n```'
    parsed = server.parse_gemini_json(fenced)
    norm = server.normalize_generated_material(parsed, "Fallback")
    assert norm["notes"]["title"] == "Test"
    assert norm["notes"]["sections"] == [{"heading": "H1", "body": "B1"}]
    assert norm["flashcards"] == [{"question": "Q", "answer": "A"}]
    assert norm["quiz"][0]["answer_index"] == 3  # clamped to len(options) - 1


class FakeTranscript:
    def __init__(self, snippets, language_code="en", translatable=False):
        self._snippets = snippets
        self.language_code = language_code
        self.is_translatable = translatable
        self.translated_to = None

    def translate(self, lang):
        self.translated_to = lang
        return self

    def fetch(self):
        return [SimpleNamespace(text=t) for t in self._snippets]


class FakeTranscriptList:
    def __init__(self, tracks, find_raises=None):
        self._tracks = tracks
        self._find_raises = find_raises

    def find_transcript(self, langs):
        if self._find_raises:
            raise self._find_raises
        return self._tracks[0]

    def __iter__(self):
        return iter(self._tracks)


@pytest.mark.parametrize(
    "payload",
    [
        {"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        {"youtube_url": "https://youtu.be/dQw4w9WgXcQ"},
        {"video_url": "https://www.youtube.com/shorts/dQw4w9WgXcQ"},
        {"youtubeUrl": "https://m.youtube.com/watch?v=dQw4w9WgXcQ"},
        {"link": "https://www.youtube.com/live/dQw4w9WgXcQ"},
    ],
)
def test_youtube_transcript_accepts_canonical_and_alias_payloads(monkeypatch, payload):
    fake_track = FakeTranscript(["Hello   world", "from YouTube"])

    class FakeApi:
        def __init__(self, proxy_config=None, http_client=None):
            pass

        def list(self, video_id):
            assert video_id == "dQw4w9WgXcQ"
            return FakeTranscriptList([fake_track])

    monkeypatch.setattr(server, "YouTubeTranscriptApi", FakeApi)
    monkeypatch.setattr(server, "fetch_youtube_title", lambda vid, sess: "Lecture Title")

    resp = client.post("/api/youtube/transcript", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Lecture Title"
    assert body["video_id"] == "dQw4w9WgXcQ"
    assert body["transcript"] == "Hello world from YouTube"


def test_youtube_transcript_fallback_translation(monkeypatch):
    fake_track = FakeTranscript(["Translated text"], language_code="es", translatable=True)

    class FakeApi:
        def __init__(self, proxy_config=None, http_client=None):
            pass

        def list(self, video_id):
            return FakeTranscriptList(
                [fake_track],
                find_raises=NoTranscriptFound(video_id, ["en"], {}),
            )

    monkeypatch.setattr(server, "YouTubeTranscriptApi", FakeApi)
    monkeypatch.setattr(server, "fetch_youtube_title", lambda vid, sess: "YouTube lecture")

    resp = client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert resp.status_code == 200
    assert fake_track.translated_to == "en"
    assert resp.json()["transcript"] == "Translated text"


def test_youtube_transcript_error_cases(monkeypatch):
    # Invalid URL -> 400
    r_bad = client.post("/api/youtube/transcript", json={"url": "https://example.com/not-youtube"})
    assert r_bad.status_code == 400

    # Missing URL key -> 422
    r_missing = client.post("/api/youtube/transcript", json={"wrong_field": "abc"})
    assert r_missing.status_code == 422

    # TranscriptsDisabled -> 422
    class DisabledApi:
        def __init__(self, **kw):
            pass

        def list(self, video_id):
            raise TranscriptsDisabled(video_id)

    monkeypatch.setattr(server, "YouTubeTranscriptApi", DisabledApi)
    assert client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 422

    # VideoUnavailable -> 404
    class UnavailableApi:
        def __init__(self, **kw):
            pass

        def list(self, video_id):
            raise VideoUnavailable(video_id)

    monkeypatch.setattr(server, "YouTubeTranscriptApi", UnavailableApi)
    assert client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 404

    # RequestBlocked / IpBlocked -> 429
    class BlockedApi:
        def __init__(self, **kw):
            pass

        def list(self, video_id):
            raise IpBlocked(video_id)

    monkeypatch.setattr(server, "YouTubeTranscriptApi", BlockedApi)
    assert client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 429

    class ReqBlockedApi:
        def __init__(self, **kw):
            pass

        def list(self, video_id):
            raise RequestBlocked(video_id)

    monkeypatch.setattr(server, "YouTubeTranscriptApi", ReqBlockedApi)
    assert client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 429

    # Network timeout -> 504
    class TimeoutApi:
        def __init__(self, **kw):
            pass

        def list(self, video_id):
            raise requests.exceptions.ReadTimeout("timed out")

    monkeypatch.setattr(server, "YouTubeTranscriptApi", TimeoutApi)
    assert client.post("/api/youtube/transcript", json={"url": "https://youtu.be/dQw4w9WgXcQ"}).status_code == 504


def test_upload_txt_docx_pptx_pdf_and_rejections():
    # TXT
    r_txt = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"Eigenvalues satisfy Av = lambda v.", "text/plain")},
    )
    assert r_txt.status_code == 200
    assert "Eigenvalues" in r_txt.json()["text"]

    # DOCX
    doc_buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph("DOCX study paragraph")
    doc.save(doc_buf)
    r_docx = client.post(
        "/api/upload",
        files={"file": ("notes.docx", doc_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert r_docx.status_code == 200
    assert "DOCX study paragraph" in r_docx.json()["text"]

    # PPTX
    ppt_buf = io.BytesIO()
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "PPTX slide title"
    prs.save(ppt_buf)
    r_pptx = client.post(
        "/api/upload",
        files={"file": ("slides.pptx", ppt_buf.getvalue(), "application/vnd.openxmlformats-officedocument.presentationml.presentation")},
    )
    assert r_pptx.status_code == 200
    assert "PPTX slide title" in r_pptx.json()["text"]

    # PDF
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((72, 72), "PDF study line")
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()
    r_pdf = client.post(
        "/api/upload",
        files={"file": ("notes.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_pdf.status_code == 200
    assert "PDF study line" in r_pdf.json()["text"]

    # Empty text PDF -> 422
    empty_pdf = fitz.open()
    empty_pdf.new_page()
    empty_bytes = empty_pdf.tobytes()
    empty_pdf.close()
    r_empty = client.post("/api/upload", files={"file": ("scan.pdf", empty_bytes, "application/pdf")})
    assert r_empty.status_code == 422

    # Legacy .ppt -> 400
    r_ppt = client.post("/api/upload", files={"file": ("old.ppt", b"binary", "application/vnd.ms-powerpoint")})
    assert r_ppt.status_code == 400

    # Unsupported extension -> 400
    r_bad = client.post("/api/upload", files={"file": ("image.png", b"png", "image/png")})
    assert r_bad.status_code == 400


def test_generate_and_chat_endpoints(monkeypatch):
    # Empty text -> 400
    assert client.post("/api/generate", json={"text": "   "}).status_code == 400

    # Missing API key -> 503
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.post("/api/generate", json={"text": "Some study notes"}).status_code == 503
    assert client.post("/api/chat", json={"question": "What?", "context": "Notes"}).status_code == 503

    # Mock Gemini client
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")

    class FakeModels:
        def generate_content(self, model, contents, config=None):
            if config and config.get("response_mime_type") == "application/json":
                payload = {
                    "notes": {"title": "Physics", "sections": [{"heading": "1. Motion", "body": "F = ma"}]},
                    "flashcards": [{"question": "Newton 2nd law?", "answer": "F = ma"}],
                    "quiz": [
                        {
                            "question": "Formula for force?",
                            "options": ["F = ma", "E = mc2", "V = IR", "P = IV"],
                            "answer_index": 0,
                            "explanation": "Force equals mass times acceleration.",
                        }
                    ],
                }
                return SimpleNamespace(text=json.dumps(payload))
            return SimpleNamespace(text="Force equals mass times acceleration (F = ma).")

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(server.genai, "Client", FakeClient)

    r_gen = client.post("/api/generate", json={"text": "Newton's second law states F = ma.", "source_name": "Physics"})
    assert r_gen.status_code == 200
    data = r_gen.json()
    assert data["notes"]["title"] == "Physics"
    assert len(data["flashcards"]) == 1
    assert data["quiz"][0]["answer_index"] == 0

    # Chat validation
    assert client.post("/api/chat", json={"question": "", "context": "F = ma"}).status_code == 400
    assert client.post("/api/chat", json={"question": "Explain?", "context": ""}).status_code == 400

    # Chat success
    r_chat = client.post("/api/chat", json={"question": "What is F?", "context": "F = ma"})
    assert r_chat.status_code == 200
    assert "F = ma" in r_chat.json()["answer"]
