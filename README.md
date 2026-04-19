# Enterprise Healthcare Compliance Analyzer (EHCA)

> **Agentic RAG-Powered Multi-Tenant Healthcare Compliance Intelligence Platform**

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Streamlit Frontend (8501)                     │
│  Login │ Dashboard │ Documents │ Query │ Reports │ Admin        │
├─────────────────────────────────────────────────────────────────┤
│                    FastAPI Gateway (8000)                        │
│  Auth │ Documents │ Queries │ Reports │ Admin │ Health          │
├────────────┬──────────────────────┬─────────────────────────────┤
│  Ingestion │   Agentic RAG        │  Reporting                  │
│  Pipeline  │   Pipeline           │  Engine                     │
│            │                      │                             │
│  • Extract │  • Query Router      │  • Data Aggregation         │
│  • PII Det │  • Query Expansion   │  • Template Rendering       │
│  • Chunk   │  • Vector Search     │  • S3 Upload                │
│  • Enrich  │  • BM25 Search       │                             │
│  • Embed   │  • RRF Fusion        │                             │
│  • Index   │  • CRAG Grading      │                             │
│            │  • Reranking         │                             │
│            │  • LLM Generation    │                             │
│            │  • Self-RAG Verify   │                             │
│            │  • Confidence Score  │                             │
├────────────┴──────────────────────┴─────────────────────────────┤
│  PostgreSQL 15  │  Qdrant Vectors  │  Redis 7  │  MinIO S3      │
└─────────────────┴──────────────────┴───────────┴────────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API | FastAPI 0.110+, Pydantic v2, SQLAlchemy 2.0 async |
| Database | PostgreSQL 15 with Row-Level Security |
| Vector DB | Qdrant (384-dim MiniLM embeddings, cosine) |
| Cache | Redis 7 (sessions, rate-limiting, JWT blacklist) |
| Object Store | MinIO (S3-compatible document storage) |
| Task Queue | Celery 5.x (ingestion, reports, maintenance) |
| Frontend | Streamlit (dark glassmorphic design) |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| Reranking | cross-encoder/ms-marco-MiniLM-L-6-v2 |
| Auth | JWT (HS256), bcrypt, RBAC (ADMIN/ANALYST/VIEWER) |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local development)

### 1. Clone & Configure

```bash
git clone https://github.com/ARPANPATRA111/HCA.git
cd HCA/ehca-system
cp .env.example .env
# Edit .env with your secrets
```

### 2. Start with Docker Compose

```bash
# Production
docker compose up -d

# Development (with hot-reload)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up
```

### 3. Run Database Migrations

```bash
docker compose exec api alembic upgrade head
```

### 4. Seed Initial Data

```bash
docker compose exec api python -m scripts.seed
```

### 5. Access

| Service | URL |
|---------|-----|
| Frontend | http://localhost:8501 |
| API Docs | http://localhost:8000/docs |
| API ReDoc | http://localhost:8000/redoc |
| MinIO Console | http://localhost:9001 |
| Qdrant Dashboard | http://localhost:6333/dashboard |

### Default Credentials

| User | Email | Password |
|------|-------|----------|
| Admin | admin@ehca.local | Admin@EHCA2024! |
| Analyst | analyst@ehca.local | Analyst@EHCA2024! |

## Local Development

```bash
# Create virtualenv
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install dependencies
pip install -e ".[all]"

# Start infrastructure only
docker compose up postgres redis qdrant minio -d

# Run API server
uvicorn api.main:create_app --factory --reload

# Run Celery worker
celery -A worker.celery_app:celery worker --loglevel=info

# Run frontend
streamlit run frontend/app.py

# Run tests
pytest tests/ -v
```

## Project Structure

```
ehca-system/
├── api/
│   ├── core/           # Config, DB, Redis, security, middleware, exceptions
│   ├── models/         # SQLAlchemy ORM models (tenant, user, document, chunk, query, report)
│   ├── schemas/        # Pydantic v2 request/response schemas
│   ├── routers/        # FastAPI route handlers (auth, documents, queries, reports, admin)
│   ├── services/
│   │   ├── auth/       # Registration, login, JWT, RBAC
│   │   ├── ingestion/  # File processing, PII detection, chunking, embedding, indexing
│   │   ├── retrieval/  # Query routing, expansion, vector/BM25 search, RRF, reranking, CRAG
│   │   ├── generation/ # Prompt templates, LLM generation, Self-RAG verification, confidence
│   │   ├── reporting/  # Report generation and S3 upload
│   │   └── admin/      # User management, audit logs, analytics
│   ├── utils/          # File utils, text processing, S3 client, LLM client
│   └── main.py         # FastAPI app factory with lifespan, middleware, routers
├── worker/
│   ├── celery_app.py   # Celery configuration, task routing, beat schedule
│   └── tasks.py        # Async tasks: document processing, reports, cleanup
├── frontend/
│   ├── app.py          # Streamlit entry point
│   ├── api_client.py   # Backend HTTP client
│   ├── styles.py       # Dark glassmorphic CSS theme
│   ├── components.py   # Reusable UI components
│   └── pages/          # Login, Dashboard, Documents, Query, Reports, Admin
├── tests/
│   ├── conftest.py     # Shared fixtures
│   ├── test_*.py       # Unit & integration tests
│   └── eval_ragas.py   # RAGAS-style pipeline evaluation
├── alembic/            # Database migration scripts
├── scripts/            # Seed data, utilities
├── docker-compose.yml  # Full-stack production deployment
├── Dockerfile          # API + Worker image
├── Dockerfile.frontend # Streamlit image
└── pyproject.toml      # Python project config
```

## Agentic RAG Pipeline

The 8-step Agentic RAG pipeline provides intelligent, verifiable compliance answers:

1. **Query Routing** — LLM classifies domain, type, complexity, search strategy
2. **Query Expansion** — Multi-reformulation for broader retrieval coverage
3. **Hybrid Search** — Dense (Qdrant) + Sparse (BM25) with Reciprocal Rank Fusion
4. **CRAG Grading** — Corrective RAG relevance assessment per chunk
5. **Cross-Encoder Reranking** — Fine-grained relevance scoring
6. **LLM Generation** — Context-grounded answer synthesis
7. **Self-RAG Verification** — Hallucination detection and support assessment
8. **Confidence Scoring** — Heuristic + LLM confidence blend with risk level

## Security Features

- JWT authentication with token blacklisting and rotation
- bcrypt password hashing (12 rounds)
- Account lockout after 5 failed login attempts
- Input sanitization middleware (XSS, SQL injection prevention)
- Rate limiting (Redis-backed, per-user)
- Row-Level Security for multi-tenant data isolation
- PII/PHI detection and redaction (Presidio-based)
- RBAC: ADMIN, ANALYST, VIEWER roles with granular permissions
- Request ID tracking and comprehensive audit logging

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/auth/register | Register new user |
| POST | /api/v1/auth/login | Login |
| POST | /api/v1/auth/refresh | Refresh token |
| POST | /api/v1/auth/logout | Logout |
| GET | /api/v1/auth/me | Get profile |
| POST | /api/v1/documents/upload | Upload document |
| GET | /api/v1/documents | List documents |
| GET | /api/v1/documents/{id}/status | Document status |
| DELETE | /api/v1/documents/{id} | Delete document |
| POST | /api/v1/queries | Submit query |
| GET | /api/v1/queries | Query history |
| POST | /api/v1/queries/{id}/feedback | Submit feedback |
| POST | /api/v1/reports | Generate report |
| GET | /api/v1/reports | List reports |
| GET | /api/v1/admin/analytics | System analytics |
| GET | /api/v1/admin/audit-logs | Audit trail |
| GET | /api/v1/health | Health check |

## License

MIT
