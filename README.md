# 📄 AI Resume Analyzer: ATS Checker with RAG

Upload a resume and paste a job description. A **Retrieval-Augmented Generation (RAG)** pipeline
checks every job requirement against evidence retrieved from the resume, then an LLM gives a match
score, missing skills, and stronger, job-tailored bullet points without making anything up.

**Stack:** Python · FastAPI · ChromaDB (vector database) · OpenRouter (embeddings + LLM) · React (Vite)

![Upload screen](docs/upload.png)

<details><summary>Results page (click to expand)</summary>

![Results](docs/results.png)
</details>

## Features
- **ATS score out of 100**, combining three parts:
  - **Semantic match (45%)**: meaning-level match via embeddings + vector search
  - **Keyword match (35%)**: the exact skills an ATS scans for (120+ skills with aliases, e.g. `React.js` → React)
  - **Formatting (20%)**: 10 rule-based checks (contact info, LinkedIn/GitHub, standard headings, length,
    quantified bullets, action verbs, weak phrases, pronouns, readability, file type)
- **Requirement-by-requirement breakdown**: matched / partial / missing, with the exact resume lines
  retrieved as evidence and their similarity scores
- **Skill gap analysis**: matched, missing (★ = must-have) and extra skills; understands
  "FastAPI, Flask *or* Django" means any one is enough
- **AI bullet rewrites**: before/after with action verbs, impact and job keywords, using `[X%]`
  placeholders instead of invented numbers
- **Tailored professional summary** and how to close each skill gap
- **Ask your resume**: chat that answers questions using retrieved resume chunks with citations
- PDF / DOCX / TXT upload, downloadable report, **demo mode** with no API key

## How the RAG pipeline works
```
 Resume (PDF/DOCX) ─► parse ─► section-aware chunks ─► embeddings ─► ChromaDB
                                                                        │
 Job description ─► LLM extracts requirements (must/nice + keywords)    │
                       │                                                │
                       └──► embed each requirement ──► top-k retrieval ◄┘
                                     │
               similarity + keyword evidence ─► matched / partial / missing
                                     │
            requirements + retrieved evidence ─► LLM ─► feedback (JSON)
                                                     missing skills, rewrites, summary
```
1. **Parse & chunk:** the resume is split into bullets/lines labelled by section (projects, experience,
   skills…); project title lines are detected separately.
2. **Index:** chunks are embedded (`text-embedding-3-small` via OpenRouter) into a ChromaDB collection.
3. **Extract:** the LLM turns the job description into 5–12 structured requirements.
4. **Retrieve:** each requirement is embedded and the top-3 most similar resume chunks are retrieved.
   Similarity is blended with keyword evidence to decide the status.
5. **Generate:** only the retrieved evidence is passed to the LLM, which keeps feedback grounded in
   what the resume actually says.

## Setup
**Requirements:** Python 3.10+, Node.js 18+

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # Windows: copy .env.example .env
# put your key from https://openrouter.ai/keys in .env
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### Frontend
```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173
```
Sample files to try are in `samples/`.

### Production (single server)
```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --port 8000   # serves the app + API
```

## Configuration (`backend/.env`)
| Variable | Default | |
|---|---|---|
| `OPENROUTER_API_KEY` | – | empty = demo mode (offline hashing embeddings, template feedback) |
| `LLM_MODEL` | `openai/gpt-4o-mini` | any OpenRouter chat model |
| `EMBED_MODEL` | `openai/text-embedding-3-small` | any OpenRouter embedding model |

## API
| Method | Path | Body |
|---|---|---|
| GET | `/api/health` | – |
| POST | `/api/analyze` | multipart: `resume` (file), `job_description` (text) |
| POST | `/api/ask` | JSON: `session_id`, `question` |

## Project structure
```
backend/app/
  main.py          FastAPI routes
  analyzer.py      RAG pipeline: index → extract → retrieve → score → generate
  parser.py        PDF/DOCX/TXT extraction, section detection, chunking
  vectorstore.py   ChromaDB store (NumPy fallback if ChromaDB isn't installed)
  llm.py           OpenRouter chat + embeddings (stdlib HTTP), demo fallbacks
  skills.py        skill dictionary + alias-aware keyword matching
  ats_checks.py    formatting checks, weak-bullet detection
  prompts.py       LLM prompts (requirement extraction, feedback, Q&A)
frontend/src/
  components/UploadForm.jsx   upload + job description
  components/Results.jsx      score, requirements, skills, checks, rewrites
  components/AskChat.jsx      ask-your-resume chat
samples/           example resume and job description
```

## Privacy
Resumes are processed in memory and never written to disk. Vector collections are kept only for the
follow-up chat and evicted after 50 newer analyses.
