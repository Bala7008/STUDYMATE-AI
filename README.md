# StudyMate AI — Intelligent Study Assistant

> **Tagline:** *Study Smarter. Learn Faster.*

StudyMate AI is a full-stack, AI-powered personal tutor and exam preparation platform built for college students. It combines a **React + Tailwind CSS** dashboard, a **FastAPI** backend with **MySQL** persistence, a **multi-provider AI abstraction layer** (OpenAI, Anthropic Claude, Google Gemini + transparent Demo Mode), and a **page-referenced RAG (Retrieval-Augmented Generation)** engine for studying directly from uploaded PDF lecture notes.

---

## 1. Project Abstract

College students frequently juggle scattered PDF slides, handwritten notes, textbooks, and practice tests across multiple subjects. StudyMate AI unifies learning, revision, assessment, and planning into a single intelligent workspace. Students can chat with an AI tutor across multiple LLM providers, upload PDFs for page-cited RAG question answering, generate university-style 2/6/12/16-mark exam notes, practice adaptive quizzes, review 3D spaced-repetition flashcards, schedule revision plans, and monitor learning analytics on interactive charts.

---

## 2. Problem Statement

Traditional study workflows suffer from three core gaps:
1. **Passive Revision:** Re-reading PDFs lacks active recall, immediate feedback, and exam-oriented structuring.
2. **Unreliable General Chatbots:** Standalone AI chats hallucinate answers outside course syllabi and do not cite textbook pages.
3. **Fragmented Tooling:** Notes, quizzes, flashcards, schedules, and performance tracking live in disconnected apps.

---

## 3. Objectives

- Deliver a secure, authenticated full-stack study platform backed by **MySQL (`studymate_ai`)**.
- Provide a unified AI provider abstraction supporting **OpenAI**, **Anthropic Claude**, and **Google Gemini** with strict server-side key isolation and a clearly labeled **Demo Mode** when API keys are absent.
- Implement an end-to-end **RAG pipeline** with PDF extraction, page-preserving chunking, embeddings, vector similarity retrieval, and source page citations.
- Support exam-oriented **Notes Generation** (Short, Detailed, Definitions, Key Points, 2M/6M/12M/16M answers).
- Provide automated **Quiz Generation**, grading, explanations, and **Flashcard Spaced Revision**.
- Offer **Study Planning** (subjects, goals, deadlines, auto revision schedules) and **Performance Analytics**.

---

## 4. Existing System vs. Proposed System

| Dimension | Existing System | StudyMate AI (Proposed System) |
|---|---|---|
| Study Materials | Static PDF readers; manual search | Indexed PDFs with page-cited RAG Q&A & summaries |
| AI Assistance | Single vendor, no syllabus grounding | Multi-provider (OpenAI / Claude / Gemini / Demo) with Document-Grounded vs General AI labels |
| Exam Prep | Manual note condensing | Instant 2/6/12/16-mark answers, definitions & key points |
| Assessment | Static question banks | AI-generated MCQ, True/False & Short-Answer quizzes with grading & explanations |
| Retention | Paper flashcards | Interactive 3D flip cards with Easy/Medium/Hard mastery scheduling |
| Analytics | None / spreadsheets | Live MySQL-backed KPI cards and weekly Recharts visualizations |

---

## 5. Technologies Used

- **Frontend:** React 18, Vite, Tailwind CSS, Lucide Icons, Recharts, HTML5, CSS3, JavaScript (ES6+)
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, PyMySQL
- **Database:** MySQL 8.0+ (`studymate_ai`, 13 core tables + `document_chunks` vector table)
- **AI Integration:** OpenAI API, Anthropic Claude API, Google Gemini API, transparent local Demo Mode
- **Document & RAG:** PyPDF, NumPy, scikit-learn TF-IDF cosine vector indexing (+ OpenAI/Gemini dense embeddings when configured)
- **Security:** Bcrypt password hashing, JWT Bearer auth, file magic-byte validation, upload size limits, sliding-window rate limiting, SQLAlchemy parameterized queries

---

## 6. System Architecture

```mermaid
flowchart LR
    U[Student Browser] --> FE[React + Tailwind Dashboard]
    FE -->|REST API + JWT Bearer| API[FastAPI Backend]
    API --> AUTH[Auth & Rate Limiter]
    API --> AI[AI Provider Abstraction]
    API --> DOC[PDF Processor & RAG Service]
    API --> DB[(MySQL: studymate_ai)]
    DOC --> VEC[(Vector Index: uploads/vector_index)]
    AI --> OAI[OpenAI API]
    AI --> CLD[Anthropic Claude API]
    AI --> GEM[Google Gemini API]
    AI --> DEMO[Transparent Demo Mode]
```

---

## 7. Database ER Diagram

```mermaid
erDiagram
    users ||--o{ subjects : owns
    users ||--o{ uploaded_documents : uploads
    users ||--o{ conversations : starts
    users ||--o{ generated_notes : saves
    users ||--o{ quizzes : creates
    users ||--o{ quiz_attempts : submits
    users ||--o{ flashcards : reviews
    users ||--o{ study_plans : tracks
    users ||--o{ study_sessions : schedules
    users ||--o{ user_progress : logs
    subjects ||--o{ uploaded_documents : tags
    subjects ||--o{ conversations : categorizes
    subjects ||--o{ generated_notes : categorizes
    subjects ||--o{ quizzes : categorizes
    subjects ||--o{ flashcards : categorizes
    subjects ||--o{ study_plans : organizes
    subjects ||--o{ study_sessions : organizes
    uploaded_documents ||--o{ document_chunks : splits_into
    uploaded_documents ||--o{ conversations : grounds
    uploaded_documents ||--o{ generated_notes : informs
    uploaded_documents ||--o{ quizzes : informs
    uploaded_documents ||--o{ flashcards : informs
    conversations ||--o{ messages : contains
    quizzes ||--o{ quiz_questions : has
    quizzes ||--o{ quiz_attempts : records
    study_plans ||--o{ study_sessions : schedules
```

---

## 8. AI Workflow & RAG Architecture

1. **Upload & Validation:** Student uploads a `.pdf`, `.txt`, or `.md` file (max 20 MB; PDF header verified).
2. **Page-Aware Extraction:** `PyPDF` extracts text page-by-page, preserving `page_number`.
3. **Chunking:** Text splits into overlapping chunks (`CHUNK_SIZE=900`, `CHUNK_OVERLAP=180`).
4. **Embeddings & Indexing:**
   - If `OPENAI_API_KEY` or `GEMINI_API_KEY` is configured, dense cloud embeddings are stored in `document_chunks.embedding_json`.
   - Local **TF-IDF cosine vector snapshots** are always written to `uploads/vector_index/doc_<id>.json` for fast zero-cost offline retrieval.
5. **Retrieval:** Query embeds and ranks top-K chunks via cosine similarity + keyword overlap boost.
6. **Grounded Generation:** Retrieved chunks are injected into the system prompt of the selected AI provider.
7. **Transparent Citation:** Responses clearly show whether they are **Document-Grounded RAG** or **General AI**, display the active provider, badge **DEMO MODE** when applicable, and list exact source page references.

---

## 9. Project Folder Structure

```text
studymate_ai/
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── src/
│       ├── assets/logo.svg
│       ├── components/{Layout.jsx, Charts.jsx, MarkdownView.jsx}
│       ├── pages/{AuthPage, DashboardPage, TutorPage, DocumentsPage, NotesPage, QuizPage, FlashcardsPage, PlannerPage, PerformancePage, SettingsPage}.jsx
│       ├── services/api.js
│       ├── styles/index.css
│       ├── App.jsx
│       └── main.jsx
├── backend/
│   ├── requirements.txt
│   ├── tests/test_api.py
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── database.py
│       ├── security.py
│       ├── seed.py
│       ├── models/{entities.py, schemas.py}
│       ├── routes/{auth, chat, documents, notes, quizzes, flashcards, planner, analytics}.py
│       └── services/{ai_service, openai_service, claude_service, gemini_service, document_service, rag_service, quiz_service, progress_service}.py
├── database/
│   ├── schema.sql
│   └── sample_data.sql
├── uploads/
├── .env.example
└── README.md
```

---

## 10. Windows Installation & Execution Instructions

### Prerequisites
- **Python 3.11+** (`python --version`)
- **Node.js 18+ LTS** (`node --version` and `npm --version` — download from https://nodejs.org if not installed)
- **MySQL Server 8.0 / 8.4** (e.g., `C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe`)

### Step 1: Set Up the MySQL Database

Open **Windows Command Prompt (`cmd`)**:

```bat
cd /d d:\PROJECTS\studymate_ai
"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" -u root -p < database\schema.sql
"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" -u root -p < database\sample_data.sql
```

*(If `mysql` is on your PATH, simply run `mysql -u root -p < database\schema.sql`.)*

### Step 2: Configure Environment Variables

```bat
cd /d d:\PROJECTS\studymate_ai
copy .env.example backend\.env
notepad backend\.env
```

Set your MySQL password in `DATABASE_URL` inside `backend\.env`.
*(For local testing without a running MySQL server, you can set `ALLOW_SQLITE_FALLBACK=true` in `backend\.env` — the `/api/health` endpoint explicitly reports whether MySQL or SQLite fallback is active.)*

### Step 3: API Provider Configuration (Server-Side Only)

In `backend\.env`, leave keys blank for **Demo Mode**, or populate any provider you want live:

```env
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=AIza...
DEFAULT_AI_PROVIDER=demo
```

**Important:** StudyMate AI never exposes API keys to the frontend and never fakes a provider being connected when its key is missing.

### Step 4: Run the FastAPI Backend

```bat
cd /d d:\PROJECTS\studymate_ai\backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Health: `http://127.0.0.1:8000/api/health`
- Interactive Swagger Docs: `http://127.0.0.1:8000/docs`

### Step 5: Run the React Frontend

Open a **second** Windows CMD window:

```bat
cd /d d:\PROJECTS\studymate_ai\frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### Pre-Seeded Demo Student Credentials
- **Email:** `student@studymate.ai`
- **Password:** `StudyMate@123`

---

## 11. Automated Testing

Run the end-to-end backend test suite covering registration, login/logout, provider honesty, AI chat, PDF upload, summarization, RAG Q&A with page references, notes generation (2/6/12/16-mark), quiz generation/grading, flashcards generation/review, study planner, and analytics:

```bat
cd /d d:\PROJECTS\studymate_ai\backend
venv\Scripts\activate
pytest tests\test_api.py -v
```

---

## 12. Security Features

- **Password Security:** Salted `bcrypt` hashing (12 rounds).
- **Authentication:** Signed HS256 JWT Bearer tokens with expiry validation and protected routes.
- **Upload Safety:** Extension allowlist (`.pdf`, `.txt`, `.md`), 20 MB limit, PDF magic-byte check, UUID filenames, path-traversal prevention.
- **API Key Isolation:** Keys live exclusively in backend `.env` / environment variables; never sent to browser JS.
- **SQL Injection Protection:** SQLAlchemy ORM parameterized queries across all endpoints.
- **Rate Limiting:** Global and AI-specific sliding-window rate limiters.
- **Security Headers:** `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.

---

## 13. Screenshots

*Screenshots are not yet added to this repository.* Once you capture screenshots from your running instance (`http://localhost:5173` or `http://127.0.0.1:5174`), save them under `docs/screenshots/` and link them here:

- Login & Registration Page — *(placeholder)*
- Student Dashboard & Weekly Activity Chart — *(placeholder)*
- AI Chat Tutor (General AI & Document-Grounded RAG badges) — *(placeholder)*
- PDF & Notes Analyzer with Page Citations — *(placeholder)*
- Quiz Generator & Score Summary — *(placeholder)*
- 3D Flashcards & Revision Progress — *(placeholder)*
- Study Planner & Auto Revision Schedule — *(placeholder)*
- Performance Analytics & Settings — *(placeholder)*

---

## 14. Future Enhancements

- **OCR Support:** Integrate Tesseract or cloud OCR for scanned/image-only PDF uploads.
- **Persistent Vector Database:** Optional pgvector, ChromaDB, or FAISS backend for large multi-document libraries.
- **Rich Export Formats:** Direct PDF/DOCX export for generated exam notes and study schedules.
- **Collaborative Study Rooms:** Shared decks, quizzes, and study groups among classmates.
- **Notifications & Reminders:** Email or web push reminders for upcoming deadlines and scheduled revision sessions.
- **Code Splitting & Recharts v3 Upgrade:** Reduce frontend bundle size via dynamic route imports and migrate from Recharts v2 to v3.

---

## 15. Author Information

- **Repository Owner:** `Bala7008`
- **GitHub Repository:** https://github.com/Bala7008/STUDYMATE-AI
- **Project:** StudyMate AI — *Study Smarter. Learn Faster.*

---

## 16. Results & Conclusion

StudyMate AI delivers a modular, full-stack AI tutoring platform tailored to college examinations. Automated end-to-end backend verification (`pytest tests/test_api.py -v`) passed for authentication, provider key-missing honesty, AI chat history, PDF upload/validation, page-referenced RAG Q&A, notes generation (including 16-mark format), quiz grading, flashcard spaced revision, study planning, and weekly analytics. The React + Tailwind CSS frontend builds cleanly via Vite (`npm run build`), giving students an integrated workspace to **Study Smarter. Learn Faster.**
