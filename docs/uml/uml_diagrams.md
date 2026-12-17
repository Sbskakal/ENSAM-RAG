# UML Diagrams — RAG Université

UML documentation of the project: actors/use cases, components, domain classes,
chat and ingestion sequences, chat pipeline states, database ER model,
deployment and the evaluation pipeline.

A rendered version is available in [`uml_diagrams.html`](./uml_diagrams.html)
(offline, uses the bundled `mermaid.min.js`) and [`uml_diagrams.pdf`](./uml_diagrams.pdf).

---

## 1. Use Case Diagram

```mermaid
flowchart LR
  Visitor(["Visiteur"])
  User(["Utilisateur"])
  Admin(["Administrateur"])
  OpenRouter(["OpenRouter API<br/>Jev + LLM + Embeddings"])

  subgraph SYS["RAG Université"]
    UC1(("S'authentifier"))
    UC2(("Consulter / gérer ses discussions"))
    UC3(("Poser une question RAG"))
    UC4(("Consulter sources et citations"))
    UC5(("Gérer les utilisateurs"))
    UC6(("Gérer les documents"))
    UC7(("Téléverser / indexer des PDF"))
    UC8(("Reindexer / remplacer un PDF"))
    UC9(("Consulter le tableau de bord"))
  end

  Visitor --> UC1
  User --> UC1
  User --> UC2
  User --> UC3
  User --> UC4
  Admin --> UC1
  Admin --> UC5
  Admin --> UC6
  Admin --> UC7
  Admin --> UC8
  Admin --> UC9
  UC3 -.->|Jev + LLM| OpenRouter
  UC7 -.->|Embeddings + LLM + Jev| OpenRouter

  classDef actor fill:#eef2ff,stroke:#4f46e5,stroke-width:2px,color:#1e1b4b;
  classDef uc fill:#ffffff,stroke:#94a3b8,stroke-width:1px,color:#0f172a;
  classDef ext fill:#f8fafc,stroke:#0ea5e9,stroke-dasharray:4 3,color:#0f172a;
  class Visitor,User,Admin actor;
  class UC1,UC2,UC3,UC4,UC5,UC6,UC7,UC8,UC9 uc;
  class OpenRouter ext;
```

## 2. Component Diagram

```mermaid
flowchart TB
  subgraph Client["Frontend — React 19 + Vite + Tailwind"]
    UI["Pages<br/>LoginPage · ChatPage · AdminPages"]
    Ctx["AuthContext"]
    API["api/client.js"]
    Comp["Components<br/>Sidebar · AdminShell · WelcomeBanner · ui"]
  end

  subgraph Backend["Backend — FastAPI / uvicorn :8000"]
    Routers["Routers<br/>auth · users · documents · ingestion · chat · histories"]
    Deps["deps.py<br/>JWT · get_db · current_user"]
    Schemas["schemas.py<br/>Pydantic contracts"]
    Services["services/<br/>documents.py · ingestion.py"]

    subgraph RAG["rag/"]
      ChatGraph["chat_graph.py<br/>LangGraph chat pipeline"]
      Chat["chat.py<br/>prompt + generation"]
      Decision["decision.py<br/>JevDecisionClient"]
      Rewrite["rewrite.py<br/>query rewrite"]
      IngestGraph["graph.py<br/>LangGraph ingestion"]
      Store["store.py<br/>PgVectorIndex"]
      Embeddings["embeddings.py"]
      LLM["llm.py"]
      Meta["metadata.py · validation.py"]
    end
  end

  subgraph Data["Data Layer"]
    PG[("PostgreSQL 18 + pgvector<br/>users · documents · history<br/>messages · citation · chunks")]
    PDF[("Disk storage<br/>pdf/sha256.pdf")]
  end

  subgraph External["External Services"]
    Jev["Jev Decisions API<br/>typesafe/jev-1.14"]
    LLMAPI["Chat LLM API<br/>rewrite · answers · metadata"]
    EmbAPI["Embeddings API"]
  end

  UI --> API
  Comp --> API
  Ctx --> API
  API -->|"HTTP /api/* (Vite proxy)"| Routers
  Routers --> Deps
  Routers --> Schemas
  Routers --> Services
  Routers --> ChatGraph
  Services --> IngestGraph
  Services --> PG
  Services --> PDF
  ChatGraph --> Decision
  ChatGraph --> Rewrite
  ChatGraph --> Store
  ChatGraph --> Chat
  ChatGraph --> LLM
  IngestGraph --> Meta
  IngestGraph --> Embeddings
  IngestGraph --> LLM
  IngestGraph --> Decision
  IngestGraph --> Store
  Store --> Embeddings
  Store --> PG
  Decision --> Jev
  LLM --> LLMAPI
  Rewrite --> LLM
  Embeddings --> EmbAPI
```

## 3. Class Diagram — Domain and RAG Services

```mermaid
classDiagram
  class User {
    +int id
    +string name
    +string role
    +string email
    +string password
    +datetime created_at
  }

  class Document {
    +int id
    +string name
    +string filiere
    +string encadrant
    +string author
    +int year
    +string company
    +string status
    +string metadata_mode
    +string keywords
    +bool validated
    +string file_path
    +string file_name
    +int file_size
    +string sha256
    +datetime uploaded_at
  }

  class History {
    +int id
    +string titre
    +datetime creation_date
    +int user_id
  }

  class Message {
    +int id
    +int id_history
    +datetime date_creation
    +string message
    +string sender
    +int meta_data
  }

  class Citation {
    +int id
    +int document_id
    +string document1
    +string filiere
    +string encadrant
    +int page
  }

  class Chunk {
    +string id
    +int document_id
    +int page
    +string content
    +string sha256
    +vector embedding
  }

  class JevDecisionClient {
    +bool enabled
    +string model
    +float threshold
    +judge(message, history) JudgeDecision
    +classify_filiere(text) FiliereDecision
    +grade(question, results) GateDecision
  }

  class JudgeDecision {
    +bool needs_context
    +bool conversational
  }

  class GateDecision {
    +tuple relevant
    +bool sufficient
    +int citation
  }

  class FiliereDecision {
    +string filiere
    +float confidence
  }

  class PgVectorIndex {
    +query_chunks(query, n_results) dict
    +search_documents(filters) list
    +delete_document(document_id) int
  }

  class OpenAICompatibleLLM {
    +string name
    +chat(messages) str
    +stream(messages) iterator
  }

  class EmbeddingProvider {
    <<interface>>
    +string name
    +encode(texts) list
  }

  class SentenceTransformerEmbeddings
  class OpenRouterEmbeddings
  class FakeEmbeddings

  class ChatState {
    +string question
    +list history
    +int top_k
    +string route
    +string standalone_query
    +dict filters
    +list results
    +list relevant
    +bool sufficient
    +string answer
    +int citation_index
  }

  User "1" --> "0..*" History : owns
  User "1" --> "0..*" Document : uploads
  History "1" --> "0..*" Message : contains
  Message "0..*" --> "0..1" Citation : meta_data
  Citation "0..*" --> "0..1" Document : cites
  Document "1" --> "0..*" Chunk : indexed as

  JevDecisionClient ..> JudgeDecision : produces
  JevDecisionClient ..> GateDecision : produces
  JevDecisionClient ..> FiliereDecision : produces
  PgVectorIndex --> EmbeddingProvider : uses
  PgVectorIndex ..> Chunk : reads/writes
  ChatGraph ..> ChatState : state
  EmbeddingProvider <|.. SentenceTransformerEmbeddings
  EmbeddingProvider <|.. OpenRouterEmbeddings
  EmbeddingProvider <|.. FakeEmbeddings
```

## 4. Sequence Diagram — Chat / RAG Workflow (`POST /chat/stream`)

```mermaid
sequenceDiagram
  actor U as Utilisateur
  participant FE as React ChatPage
  participant API as FastAPI /chat/stream
  participant G as Chat Graph (LangGraph)
  participant J as JevDecisionClient (OpenRouter)
  participant R as Rewrite / Smalltalk LLM
  participant E as Embeddings provider
  participant DB as PostgreSQL + pgvector
  participant L as Chat LLM

  U->>FE: Saisit une question
  FE->>API: POST /chat/stream (message, history, top_k=10, history_id)
  API->>API: Vérifie JWT + propriété de l'historique
  API->>DB: Charge les 10 derniers messages
  API-->>FE: SSE start (human message sauvegardé)

  API->>G: invoke(question, history, top_k=10)
  G->>G: guard — regex greetings / small talk

  alt Message = greeting pur (regex)
    G->>R: smalltalk_reply()
    R-->>G: réponse courte
  else Pas un greeting
    G->>J: judge(message, history) [needs_context, conversational]
    J-->>G: probabilités (seuil 0,5)
    alt conversational = true
      G->>R: smalltalk_reply()
      R-->>G: réponse courte
    else conversational = false
      G->>G: prepare — route et besoin de rewrite
      opt rewrite nécessaire (metadata cue ou history + needs_context)
        G->>R: rewrite_query(question, history)
        R-->>G: standalone_query + filtres (filière, année, encadrant, auteur)
      end
      alt Route metadata (filtre explicite)
        G->>DB: SQL search_documents(filters)
        DB-->>G: documents → chunks
      else Route rag
        G->>E: encode(standalone_query)
        E-->>G: vecteur requête
        G->>DB: pgvector top-k=10 (cosine)
        DB-->>G: chunks + distances
        G->>J: grade(question, passages)
        J-->>G: relevant, sufficient, citation
        alt sufficient = true
          Note over G: passages relevant transmis au générateur
        else sufficient = false
          G->>G: abstain (réponse no-context)
        end
      end
    end
  end

  API-->>FE: SSE meta (route, standalone_query, sufficient)
  API->>L: build_chat_messages + stream(question, relevant, history)
  L-->>API: tokens SSE
  API-->>FE: SSE token (delta)
  API->>DB: INSERT answer message + citation
  API-->>FE: SSE done (answer_message, results, history_id)
  FE->>FE: Rendu Markdown + KaTeX + cartes sources
```

## 5. Sequence Diagram — PDF Ingestion Pipeline

```mermaid
sequenceDiagram
  actor A as Administrateur
  participant FE as Admin UI (DocumentsPage)
  participant API as FastAPI (/add, /documents)
  participant SVC as services/documents.py + ingestion.py
  participant G as LangGraph ingestion graph
  participant L as LLM + Jev
  participant DB as PostgreSQL + pgvector
  participant FS as pdf/ disk

  A->>FE: Sélectionne PDF(s) + metadata_mode (auto/manual)
  FE->>API: POST /add ou /add/bulk (multipart)
  API->>SVC: Validation magic bytes PDF + taille ≤ 50 Mo
  SVC->>SVC: Calcul SHA-256 (doublon → 409)
  SVC->>FS: Écrit pdf/<sha256>.pdf
  SVC->>DB: INSERT documents (status=waiting, file_path, sha256…)
  API-->>FE: Document créé

  FE->>API: POST /documents/{id}/reindex
  API->>SVC: BackgroundTask reindex
  SVC->>DB: UPDATE status = running
  SVC->>G: invoke(ingest graph)

  G->>G: hash / duplicate check
  G->>G: load_text (PyMuPDF)
  alt PDF scanné ou peu de texte
    G->>G: load_ocr (RapidOCR)
  end
  alt metadata_mode = auto
    G->>L: propose_metadata (JSON LLM)
    G->>L: Jev classify_filiere (choice + biomedical)
    L-->>G: métadonnées + filière (UNKNOWN si confiance < 0.6)
  else metadata_mode = manual
    Note over G: métadonnées admin autoritaires
  end
  G->>G: split (1000 chars, overlap 150)
  G->>L: embed(chunks)
  G->>DB: DELETE anciens chunks + INSERT chunks (pgvector)
  G-->>SVC: n_pages, n_chunks, status_detail

  SVC->>DB: UPDATE status = indexed / error
  FE->>API: GET /documents/{id}/status (polling)
  API-->>FE: statut + status_detail
```

## 6. State Diagram — Chat Decision Pipeline

```mermaid
stateDiagram-v2
  [*] --> Guard
  Guard --> SmallTalk: regex greeting/thanks
  Guard --> Judge: sinon

  Judge --> SmallTalk: Jev conversational = true
  Judge --> Prepare: sinon (fail-open)

  Prepare --> MetadataSearch: filtre explicite (filière/encadrant/auteur)
  Prepare --> Retrieve: sinon (route RAG)

  Retrieve --> Grade: top_k=10 chunks pgvector
  Grade --> Generate: Jev sufficient = true
  Grade --> Abstain: Jev sufficient = false

  MetadataSearch --> Generate: documents trouvés
  MetadataSearch --> Abstain: aucun document

  SmallTalk --> [*]
  Generate --> [*]
  Abstain --> [*]

  note right of Judge
    Une seule requête Decisions :
    needs_context + conversational.
    Erreur/timeout → défauts (true, false).
  end note
  note right of Grade
    Jev note chaque passage (noul)
    et choisit la citation.
    Erreur/timeout → garde tout (fail-open).
  end note
```

## 7. Entity-Relationship Diagram — Database Schema

```mermaid
erDiagram
  USERS ||--o{ HISTORY : owns
  USERS ||--o{ DOCUMENTS : uploads
  HISTORY ||--o{ MESSAGES : contains
  CITATION ||--o{ MESSAGES : "meta_data cites"
  DOCUMENTS ||--o{ CITATION : "cited by"
  DOCUMENTS ||--o{ CHUNKS : indexed_as

  USERS {
    int id PK
    string name
    string role "admin | user"
    string email
    string password "bcrypt hash"
    datetime created_at
  }

  DOCUMENTS {
    int id PK
    string name
    string filiere "filiere_enum"
    string encadrant
    string author
    int year
    string company
    string status "document_status"
    string metadata_mode "auto | manual"
    string keywords
    bool validated
    jsonb status_detail
    string file_path
    string file_name
    bigint file_size
    string sha256 "UNIQUE"
    datetime uploaded_at
    int uploaded_by FK
  }

  HISTORY {
    int id PK
    string titre
    datetime creation_date
    int user_id FK
  }

  MESSAGES {
    int id PK
    int id_history FK
    datetime date_creation
    string message
    string sender "human | ai"
    int meta_data FK
  }

  CITATION {
    int id PK
    int document_id FK
    string document1
    string filiere "filiere_enum"
    string encadrant
    int page
  }

  CHUNKS {
    string id PK
    int document_id FK
    int page
    string content
    string sha256
    vector embedding "1024 dims (Qwen) / 384 (local)"
  }
```

## 8. Deployment Diagram

```mermaid
flowchart TB
  subgraph Client["Poste utilisateur"]
    Browser["Navigateur web<br/>SPA React (Vite build)"]
  end

  subgraph Host["Machine hôte Windows"]
    Vite["Vite dev server :5173<br/>proxy /api → 127.0.0.1:8000"]
    subgraph BackendProc["Processus backend"]
      FastAPI["uvicorn backend.main:app :8000<br/>FastAPI + LangGraph + Jev client"]
      Env[".env<br/>DATABASE_URL · JWT_SECRET · clés API"]
    end
    subgraph Docker["Docker container my-postgres"]
      PG[("PostgreSQL 18 + pgvector<br/>base rag_db :5432")]
    end
    Volume[("Volume bd/<br/>données PostgreSQL")]
    PDF[("Dossier pdf/<br/>PDF uploadés")]
    Eval["Évaluation<br/>DeepEval + rag_report.py"]
  end

  subgraph Cloud["Services externes (HTTPS)"]
    Jev["Jev Decisions API<br/>typesafe/jev-1.14"]
    LLM["OpenRouter / DeepSeek<br/>chat · rewrite"]
    Emb["Embeddings<br/>Qwen3-Embedding-8B ou local"]
  end

  Browser -->|"HTTP localhost:5173"| Vite
  Vite -->|"HTTP proxy /api → :8000"| FastAPI
  FastAPI -->|"psycopg TCP :5432"| PG
  PG --> Volume
  FastAPI -->|"lecture/écriture"| PDF
  FastAPI --> Env
  Eval -->|"invoke chat graph + DeepEval"| FastAPI
  FastAPI -->|HTTPS| Jev
  FastAPI -->|HTTPS| LLM
  FastAPI -->|HTTPS| Emb
```

## 9. Evaluation Pipeline — DeepEval + Reports

```mermaid
sequenceDiagram
  participant Bench as rag_benchmark.json
  participant Runner as run_deepeval.py
  participant Graph as Live chat graph (auto)
  participant Judge as DeepEval Judge (OpenRouter)
  participant Emb as Configured embeddings
  participant Metrics as DeepEval metrics + deterministic checks
  participant JSON as rag_deepeval_results.json
  participant Report as rag_report.py
  participant HTML as HTML visual report
  participant PDF as PDF report

  Bench->>Runner: 30 benchmark cases (catégories équilibrées)
  Runner->>Graph: invoke(question, top_k=10)
  Graph-->>Runner: answer + route + retrieved/relevant chunk IDs
  Runner->>Emb: embed(actual, expected) → answer similarity
  Runner->>Metrics: DeepEval LLM-as-a-judge
  Metrics->>Judge: correctness · faithfulness · contextual precision/recall
  Judge-->>Metrics: scores + reasons
  Runner->>Metrics: hit@k · recall@k · MRR · citation hit · abstention accuracy
  Runner->>JSON: summary + per-case results
  JSON->>Report: generate HTML + PDF
  Report-->>HTML: KPIs, charts, category table, case details
  Report-->>PDF: pages de synthèse, catégories, cas, échecs
```
