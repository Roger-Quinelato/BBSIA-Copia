# Project Map
> Backend RAG local do BBSIA — FastAPI + Qdrant local + SentenceTransformers + Ollama

Entry API: `bbsia/app/bootstrap/main.py` → monta `app` e inclui routers (rag, admin, system, biblioteca)
App/middlewares: `bbsia/app/runtime/app.py` (CORS, instrumentator), `bbsia/app/security/auth.py` (X-API-Key + rate limit)

Camadas (pacote `bbsia/`):
- `app/` — FastAPI: `routers/` (rag, admin, system, biblioteca), `contracts/schemas.py` (Pydantic), `runtime/` (state, http, reprocess, audit), `security/auth.py`, `uploads_service/`
- `core/` — `config.py` (settings por env), `observability.py`
- `domain/` — `catalogo/` (solucoes piloto + JSON Schema), `document_library/`, `document_metadata/`
- `rag/` — `ingestion/` (extrator, chunking, classificador, embedding, worker), `retrieval/` (retriever, reranker, query_planning), `generation/` (generator, faithfulness), `orchestration/pipeline.py`, `public_api/engine.py` (facade), `shared/sources.py`
- `infrastructure/vector_store.py` — Qdrant local em `data/qdrant_db`, colecoes `bbsia_chunks` (docs) e solucoes
- `evaluation/benchmarks/` — benchmark RAG e geracao de eval
- `cli/` — chat, perguntar_docs, calibrar_threshold, diagnosticar_qdrant, gerar_embeddings_solucoes

Facade unica para o motor: `bbsia/rag/public_api/engine.py` re-exporta answer_question(_stream), search, preload/reload, list_* e validacoes Ollama. Routers e CLIs importam daqui, nao dos modulos internos.

Tamanho: ~7k linhas Python. Maiores: `rag/ingestion/classificador.py` (989), `rag/retrieval/retriever.py` (877), `rag/ingestion/extrator.py` (489).
Tooling: ruff + mypy (config em `pyproject.toml`), pytest (14 arquivos de teste, ~1655 linhas). `Makefile` com run/test/lint/typecheck/reprocess.

Updated: 2026-06-16
