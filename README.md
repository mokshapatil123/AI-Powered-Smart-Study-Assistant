<<<<<<< HEAD
# StudyMate AI

A hackathon-ready starter project for an AI-powered study assistant.

## Included screens

1. Home / Dashboard – YouTube URL, Documents and Paste Text inputs
2. Document Upload – PDF, PPTX, DOCX and TXT upload
3. Smart Notes – structured notes with a print/download option
4. Flashcards – reveal answer, previous and next
5. MCQ Quiz – selectable answers, scoring and explanations
6. AI Study Chat – chat interface

The frontend runs in demo mode with sample learning content. Connect the backend and Gemini API key for real AI generation.

## Requirements

- Node.js LTS and npm
- Python 3.11+
- VS Code
- Git (for GitHub submission)

## Run the frontend

Open a terminal in the project root:

```bash
npm install
npm run dev
```

Open the URL shown by Vite, usually http://localhost:5173.

## Run the backend

Open a second terminal:

```bash
cd backend
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Windows Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

Install packages:

```bash
pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and add your Gemini API key:

```env
GEMINI_API_KEY=your_real_key_here
GEMINI_MODEL=gemini-2.0-flash
```

Start the backend from the `backend` folder:

```bash
uvicorn server:app --reload
```

Backend health check: http://127.0.0.1:8000/api/health

## Important notes

- Never upload your `.env` file or expose your Gemini API key in frontend code or GitHub.
- YouTube transcript extraction works only when captions/transcripts are available and accessible.
- This starter uses the YouTube Transcript API's basic transcript retrieval method. YouTube may restrict access or change availability.
- PDF text extraction works for text-based PDFs. Scanned/image PDFs need OCR, not included here.
- Legacy `.ppt` files are not supported by the backend parser; save them as `.pptx`.
- The chat screen currently shows a demo response. The `/api/chat` endpoint is provided; connect it to the frontend to enable grounded Gemini chat.
- Quiz screen currently demonstrates sample questions. The backend returns generated quiz data; wire it into the UI as a next enhancement.
- The app has not been production security-reviewed. Add authentication, rate limiting, upload scanning, stricter CORS, and deployment secrets before public production use.

## Suggested hackathon next steps

1. Test all six screens locally.
2. Connect the generated quiz and chat endpoints to the UI.
3. Add error/loading states and empty-state validation.
4. Add README screenshots and architecture diagram.
5. Push source code to GitHub.
6. Deploy frontend to Vercel and backend to Render (set environment variables there).
=======
# AI-Powered-Smart-Study-Assistant
This repo for AI-Powered smart study assistance project.
>>>>>>> fa2896a18ab7a36c3d7257a842c01fd7a08a2f68
