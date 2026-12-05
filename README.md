# MindCare AI — Conversational AI Platform for Mental Health Screening and Early Psychological Support

MindCare AI is a full-stack, privacy-first mental well-being support platform combining an empathetic **Llama 3** conversational companion (via **Ollama**), genuine **Retrieval-Augmented Generation (RAG)** with **ChromaDB** and **all-MiniLM-L6-v2** semantic embeddings, standardized **PHQ-9** and **GAD-7** preliminary screenings, interactive **CBT and self-help exercises**, **mood tracking**, **progress visualizations**, **consent-controlled conversation memory**, and a **safety-first crisis support system**.

> **Important Disclaimer:** MindCare AI is a mental well-being support and psychoeducational application. It is **NOT** a medical diagnostic system or a replacement for psychologists, psychiatrists, or emergency services. If you are in immediate danger in India, call **Tele-MANAS (`14416`)** or **National Emergency Services (`112`)**.

---

## 1. Main Features

- **JWT Authentication & Strict User Isolation**: Secure registration (with mandatory privacy consent and optional memory consent), bcrypt password hashing, JWT authentication, profile updates, full JSON data export, and permanent account deletion.
- **Personalized Database-Driven Dashboard**: Displays authenticated greeting, real mood summary, latest PHQ-9 & GAD-7 results, exercise activity, Recharts mood trend, and unified recent activity—with meaningful empty states for new users.
- **Intelligent AI Support Chatbot (Central Intelligence)**:
  - 10-step Python AI orchestration pipeline (`ai_service.py`).
  - Safety checks run **before** RAG and LLM generation.
  - Retrieves authorized user context (mood, screening summaries, consent-approved memories), conversation history, and ChromaDB semantic knowledge chunks.
  - Powered by **Llama 3** via local **Ollama** (`/api/chat`).
  - Surfaces expandable RAG source references and contextual CBT exercise or screening recommendations.
- **PHQ-9 & GAD-7 Mental Health Screening**:
  - One-question-at-a-time flow with progress bar, previous/next navigation, answer review/confirmation, and deterministic Python backend scoring.
  - **Independent PHQ-9 Item 9 Safety Signal**: Any non-zero response on Question 9 triggers an immediate safety support alert with Tele-MANAS (`14416`) and Emergency (`112`) resources.
- **CBT & Self-Help Exercise Library**:
  - **Thought Record**: Situation, automatic thought, emotion, evidence for/against, balanced thought, and reflection.
  - **Behavioral Activation**: Activity identification, realistic goal setting, planned date, status tracking, and linked `ActivityPlan` records.
  - **Breathing & Relaxation**: Interactive Start/Pause/Reset Box Breathing (4-4-4-4) timer and grounding notes.
  - **Mood Journaling**: Mood selection, free-form journal, triggers, and personal reflection.
- **Mood Tracking & Progress Visualizations**: Recharts mood trend and screening history charts, 7/30/90-day windows, weekly summary metrics, trigger breakdown, and factual observations derived solely from recorded database rows.
- **RAG Knowledge Support**: Curated markdown knowledge base (10 evidence-informed guides) ingested into persistent ChromaDB storage via an independent ingestion script.
- **Safety & Crisis Support System**: Rule-based pattern matching + transformer-based classification (`martin-ha/toxic-comment-model` or ONNX fallback `Xenova/toxic-bert`), configurable crisis templates, and India-specific helplines (`14416`, `112`, `1800-599-0019`).
- **Consent-Controlled Conversation Memory**: Users can enable/disable memory, review saved summaries, add notes, or delete individual memories and conversations.

---

## 2. Technology Stack

- **Frontend**: React 18, Vite, JavaScript, Tailwind CSS v4, React Router, Axios, Recharts, Lucide React
- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, PyJWT, bcrypt, httpx
- **AI / LLM**: Llama 3 via Ollama (`http://localhost:11434`)
- **RAG**: ChromaDB (`PersistentClient`), `all-MiniLM-L6-v2` semantic embeddings (`sentence-transformers` with automatic `onnxruntime` + `tokenizers` fallback on Windows Smart App Control environments)
- **Safety**: Rule-based pattern detector + transformer text classifier + Python safety orchestration
- **Database**: SQLite (`mindcare.db`) with PostgreSQL-compatible SQLAlchemy ORM models

---

## 3. System Architecture

```text
React Frontend (Vite + Tailwind + Recharts)
        │  REST / JWT (Axios)
        ▼
FastAPI Backend (/api/*)
  ├── Auth, Users, Privacy & Data Export (/api/auth, /api/users, /api/memory)
  ├── Dashboard, Mood & Progress (/api/dashboard, /api/mood, /api/progress)
  ├── PHQ-9 / GAD-7 Screening Engine (/api/assessments)
  ├── CBT Exercises & Activity Plans (/api/exercises)
  └── AI Support Chat Orchestrator (/api/chat)
        ├── 1. SafetyService (Rule-based + Transformer Classifier) [PRIORITY 1]
        ├── 2. MemoryService (Consent-gated history, mood & assessment context)
        ├── 3. RAGService (all-MiniLM-L6-v2 embeddings -> ChromaDB vector search)
        └── 4. Ollama Client (Llama 3 /api/chat)
```

---

## 4. Project Folder Structure

```text
CDAC/
├── README.md
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── security.py
│   │   ├── database/
│   │   │   ├── database.py
│   │   │   └── models.py
│   │   ├── schemas/
│   │   │   ├── assessments.py
│   │   │   ├── auth.py
│   │   │   ├── chat.py
│   │   │   └── wellness.py
│   │   ├── api/
│   │   │   ├── assessments.py
│   │   │   ├── auth.py
│   │   │   ├── chat.py
│   │   │   ├── dashboard.py
│   │   │   ├── exercises.py
│   │   │   ├── memory.py
│   │   │   ├── mood.py
│   │   │   ├── progress.py
│   │   │   └── users.py
│   │   └── services/
│   │       ├── ai_service.py
│   │       ├── exercise_catalog.py
│   │       ├── memory_service.py
│   │       ├── progress_service.py
│   │       ├── rag_service.py
│   │       ├── safety_service.py
│   │       └── screening_service.py
│   ├── knowledge_base/          # 10 curated psychoeducational documents (.md)
│   ├── chroma_db/               # Persistent ChromaDB vector store
│   ├── scripts/
│   │   └── ingest_documents.py  # Standalone knowledge-base ingestion script
│   └── tests/                   # Pytest unit and integration test suite
└── frontend/
    ├── .env.example
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── context/
        │   ├── AuthContext.jsx
        │   └── ToastContext.jsx
        ├── services/
        │   ├── api.js
        │   ├── assessmentService.js
        │   ├── authService.js
        │   ├── chatService.js
        │   ├── exerciseService.js
        │   ├── moodService.js
        │   ├── profileService.js
        │   ├── progressService.js
        │   └── wellnessService.js
        ├── components/
        │   ├── common/
        │   │   ├── CrisisBanner.jsx
        │   │   └── UI.jsx
        │   └── layout/
        │       ├── AppShell.jsx
        │       └── ProtectedRoute.jsx
        └── pages/
            ├── Assessments.jsx
            ├── AssessmentSession.jsx
            ├── Chat.jsx
            ├── Dashboard.jsx
            ├── Exercises.jsx
            ├── ExerciseSession.jsx
            ├── Login.jsx
            ├── Profile.jsx
            ├── Progress.jsx
            └── Register.jsx
```

---

## 5. Prerequisites

- **Python** 3.11+
- **Node.js** 18+ and **npm**
- **Ollama** installed and running locally with **Llama 3** (`llama3`)

---

## 6. Setup Instructions (Windows PowerShell)

### 6.1 Ollama & Llama 3 Setup

```powershell
# Verify Ollama installation
ollama --version

# Pull Llama 3 model (if not already installed)
ollama pull llama3

# Verify available models and that Ollama server responds on port 11434
ollama list
Invoke-RestMethod -Uri "http://localhost:11434/api/tags"
```

### 6.2 Backend Python Environment & Dependencies

```powershell
cd backend

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# (Note for Windows Smart App Control environments)
# If SQLAlchemy Cython extensions are blocked by OS policy, install pure-Python SQLAlchemy:
pip install "sqlalchemy==2.0.36" --no-binary sqlalchemy --force-reinstall
```

### 6.3 Environment Configuration

```powershell
# Backend
cd backend
Copy-Item .env.example .env

# Frontend
cd ..\frontend
Copy-Item .env.example .env
```

Key backend `.env` variables:
- `DATABASE_URL`: Defaults to `sqlite:///./mindcare.db` (supports PostgreSQL URLs such as `postgresql+psycopg2://...`).
- `JWT_SECRET_KEY`: Set a strong random secret in production.
- `OLLAMA_BASE_URL`: `http://localhost:11434`
- `OLLAMA_MODEL`: `llama3`
- `EMBEDDING_MODEL`: `all-MiniLM-L6-v2`
- `CHROMA_PERSIST_DIR`: `./chroma_db`
- `SAFETY_CLASSIFIER_MODEL`: `martin-ha/toxic-comment-model` (automatically uses ONNX `Xenova/toxic-bert` if PyTorch DLLs are restricted)

### 6.4 ChromaDB & Knowledge Base Ingestion

Run the standalone ingestion script before starting the chat server:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\ingest_documents.py
```

To rebuild the vector index from scratch after updating knowledge documents:

```powershell
.\venv\Scripts\python.exe scripts\ingest_documents.py --rebuild
```

### 6.5 Database Initialization

Tables are created automatically via SQLAlchemy `Base.metadata.create_all()` on FastAPI startup (`app/main.py` lifespan).

### 6.6 Frontend Setup

```powershell
cd frontend
npm install
```

---

## 7. Running the Application (Separate Terminals)

### Terminal 1 — Start Backend (FastAPI)

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API base URL: `http://127.0.0.1:8000/api`
- Interactive Swagger docs: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

### Terminal 2 — Start Frontend (React + Vite)

```powershell
cd frontend
npm run dev
```

- Application URL: `http://127.0.0.1:5173`

---

## 8. API Overview

| Group | Endpoints |
|---|---|
| Health | `GET /api/health` |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` |
| Profile & Data | `GET/PUT /api/users/profile`, `GET/PUT /api/users/preferences`, `GET /api/users/export`, `DELETE /api/users/account` |
| Dashboard | `GET /api/dashboard` |
| AI Support Chat | `POST /api/chat/message`, `GET /api/chat/conversations`, `GET/DELETE /api/chat/conversations/{id}` |
| Screenings | `POST /api/assessments/start`, `POST /api/assessments/{id}/answer`, `POST /api/assessments/{id}/complete`, `GET /api/assessments/history`, `GET /api/assessments/{id}` |
| CBT Exercises | `GET /api/exercises`, `POST /api/exercises/sessions`, `PUT /api/exercises/sessions/{id}`, `GET /api/exercises/history`, `GET /api/exercises/plans`, `PUT /api/exercises/plans/{id}` |
| Mood Tracking | `POST /api/mood`, `GET /api/mood/history` |
| Progress | `GET /api/progress/overview`, `GET /api/progress/weekly` |
| Memory | `GET /api/memory`, `POST /api/memory`, `PUT /api/memory/preferences`, `DELETE /api/memory/{id}` |

---

## 9. Running Tests

```powershell
cd backend
.\venv\Scripts\python.exe -m pytest -v
```

Frontend production build verification:

```powershell
cd frontend
npm run build
```

---

## 10. Troubleshooting

1. **Ollama connection error in Chat**: Ensure Ollama is running (`ollama serve`) and `llama3` is downloaded (`ollama pull llama3`). Check `GET /api/health`.
2. **Windows Smart App Control DLL errors (`WinError 4551`)**: On Windows machines with Smart App Control enabled, PyTorch or gRPC C-extensions may be blocked. MindCare AI automatically uses pure-Python SQLAlchemy (`2.0.36 --no-binary sqlalchemy`) and `onnxruntime` + `tokenizers` for `all-MiniLM-L6-v2` embeddings and safety classification, while persisting vectors in `ChromaDB`.
3. **Empty RAG sources in Chat**: Run `python scripts/ingest_documents.py` from `backend/` so `chroma_db/` is populated.
