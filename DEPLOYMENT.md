# Deployment Options

## Option A: All-in-one on Vercel (Frontend + FastAPI Backend)

This repository includes [api/index.py](api/index.py), [requirements.txt](requirements.txt), and [vercel.json](vercel.json) so both the Vite frontend and FastAPI backend can deploy together on Vercel:

1. Import this GitHub repository in Vercel (or run `vercel --prod`).
2. Add `GEMINI_API_KEY` (and optional `GEMINI_MODEL=gemini-3.5-flash`) in Vercel **Environment Variables** — leave `VITE_API_URL` unset so the frontend calls `/api/*` on the same domain.
3. Deploy and verify `https://<your-app>.vercel.app/api/health` returns `{"status":"ok"}`.

---

## Option B: Vercel (frontend) + Render (backend)

Deploy the **backend first** so you have its URL for the frontend.

## 1. Backend on Render

1. Go to https://dashboard.render.com → **New → Blueprint** and pick this GitHub repo.
   Render reads `render.yaml` and creates the `studymate-ai-api` web service from the `backend/` folder.
2. When asked, fill in the secret values (table below). You can set `ALLOWED_ORIGINS` after the Vercel step.
3. Wait for the deploy, then open `https://<your-service>.onrender.com/api/health` — it should return `{"status":"ok"}`.

Manual setup instead of Blueprint: New → Web Service, Root Directory `backend`,
Build `pip install -r requirements.txt`, Start `uvicorn server:app --host 0.0.0.0 --port $PORT`.

### Render environment variables

| Name | Required | Example | Purpose |
|---|---|---|---|
| `GEMINI_API_KEY` | Yes | `AIza...` | Google Gemini key from https://aistudio.google.com/apikey. Keep secret. |
| `GEMINI_MODEL` | No | `gemini-3.5-flash` | Gemini model used for notes, quizzes and chat. |
| `ALLOWED_ORIGINS` | Yes | `https://studymate.vercel.app` | Comma-separated frontend URLs allowed to call the API (no trailing slash). Localhost is always allowed. |
| `PYTHON_VERSION` | No | `3.12.7` | Python version Render uses (set in `render.yaml`). |

## 2. Frontend on Vercel

1. Go to https://vercel.com/new and import this GitHub repo. Vercel detects Vite; `vercel.json` sets the build.
2. Add the environment variable below **before** deploying (Vite bakes it in at build time —
   if you change it later, redeploy).
3. Deploy, copy your `https://<project>.vercel.app` URL, and put it in `ALLOWED_ORIGINS` on Render.

### Vercel environment variables

| Name | Required | Example | Purpose |
|---|---|---|---|
| `VITE_API_URL` | Yes | `https://studymate-ai-api.onrender.com` | Public URL of the Render backend (no trailing slash). Not secret — it is visible in the browser. |

Never put `GEMINI_API_KEY` in Vercel: anything starting with `VITE_` is public.

## Known limitations

- **YouTube transcripts:** YouTube often blocks transcript requests from cloud servers such as Render,
  so the YouTube feature may show "YouTube is blocking transcript requests". Paste Text and document upload still work.
  Fixing this needs a residential proxy (supported by `youtube-transcript-api`).
- **Render free plan** sleeps after inactivity; the first request can take ~1 minute.
