# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

BBSIA RAG é um backend **local** de RAG semântico (FastAPI + Qdrant local + SentenceTransformers + Ollama) para o Banco Brasileiro de Soluções de IA. O código e as respostas são em português; mantenha essa convenção.

## Comandos

O `Makefile` assume um virtualenv em `.venv/` com binários no padrão Windows (`.venv/Scripts/`).

```powershell
# Setup
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pip.exe install ruff mypy   # ou: pip install -e ".[dev]"
Copy-Item .env.example .env

# Rodar a API (porta 8000)
make run            # uvicorn bbsia.app.bootstrap.main:app --host 0.0.0.0 --port 8000

# Testes (PYTHONPATH=. é obrigatório — o pacote é importado como bbsia.*)
make test                                            # toda a suíte
PYTHONPATH=. .\.venv\Scripts\python.exe -m pytest tests/test_retriever.py            # um arquivo
PYTHONPATH=. .\.venv\Scripts\python.exe -m pytest tests/test_pipeline_integration.py::nome_do_teste   # um teste

# Qualidade
make lint        # ruff check .   (regras E,F,I,W,UP,B; E501 ignorado; line-length 120)
make format      # ruff format .
make typecheck   # mypy bbsia

# Pipelines de dados
make reprocess           # POST /reprocessar — REINDEXA documentos; exige a API rodando
make solucoes-embedding  # python -m bbsia.cli.gerar_embeddings_solucoes — indexa o catálogo de soluções
```

## Arquitetura (o que não é óbvio lendo um arquivo só)

**Fachada única do motor RAG.** Tudo que consome o RAG — routers em `bbsia/app/routers/` e CLIs em `bbsia/cli/` — importa **somente** de `bbsia/rag/public_api/engine.py`, nunca dos módulos internos (`retrieval/`, `generation/`, `orchestration/`). Preserve essa fronteira ao adicionar funcionalidade: exponha pela fachada.

**Entrada da API.** `bbsia/app/bootstrap/main.py` apenas monta o `app` (criado em `app/runtime/app.py`, com CORS e instrumentação Prometheus) e registra os routers (rag, admin, system, biblioteca).

**Dois domínios de recuperação, duas coleções Qdrant.** `infrastructure/vector_store.py` define `COLLECTION_NAME` (documentos) e `COLLECTION_SOLUTIONS` (soluções piloto). `retriever.search_domain(retrieval_domain=...)` escolhe a coleção. As duas indexações são **independentes** — reprocessar documentos não toca o índice de soluções e vice-versa.

**Roteamento por intenção no pipeline** (`rag/orchestration/pipeline.py`, via `answer_question` / `answer_question_stream`):
- `_is_diagnostic_query()` normaliza a pergunta e casa contra `DIAGNOSTIC_INTENT_TERMS` (problema, sintoma, falha, erro, solução, risco…).
- Modo **documental** → busca só em documentos.
- Modo **diagnóstico** → busca em soluções (fonte principal) + documentos (apoio); o contexto é dividido em `--- SOLUCOES CANDIDATAS ---` / `--- EVIDENCIAS DOCUMENTAIS ---`. Se for diagnóstico e **não** houver solução do catálogo, responde `NO_SOLUTION_RESPONSE` (não inventa passos).

**Recuperação híbrida** (`rag/retrieval/retriever.py`): dense (Qdrant + embeddings E5) + sparse (BM25 local) → fusão **RRF** (`RRF_K`) → reranker cross-encoder opcional (`ENABLE_RERANKER`, default true; `RERANKER_TOP_N`). Dedupe por `parent_id`.

**Geração** (`rag/generation/generator.py`): Ollama `/api/generate` em streaming. `SYSTEM_PROMPT` sempre; `DIAGNOSTIC_PROMPT` é anexado no modo diagnóstico (exige as seções Diagnóstico/Solução/Passos/Riscos e proíbe itens fora do catálogo). Guardas de segurança: `validate_ollama_endpoint()` (exige loopback salvo `ALLOW_REMOTE_OLLAMA`) e `validate_ollama_model()` (allowlist `ALLOWED_LLM_MODELS`).

**Cadeia de fallback (anti-alucinação)** — toda em `pipeline.py`: sem evidência/sinal fraco → `NO_EVIDENCE_RESPONSE`; LLM "declina" tendo contexto → `_extractive_grounded_answer()`; exceção do LLM → `_extractive_fallback_answer()`. As checagens de *faithfulness* (`ENABLE_SYNC_FAITHFULNESS`, `ENABLE_STREAM_FAITHFULNESS`) ficam **OFF por padrão**.

**Catálogo de soluções** (`bbsia/domain/catalogo/`): a fonte da verdade é `data/solucoes_piloto.json`, validada contra `schemas/solucao_piloto.schema.json` (JSON Schema Draft 2020-12). `service.py:materialize_solution_chunks()` gera `data/solucoes_piloto_chunks.json`, que o CLI `gerar_embeddings_solucoes` vetoriza na coleção de soluções. Ao editar o catálogo, **valide contra o schema** (campos obrigatórios incluem `sintomas`, `causa_raiz`, `pre_condicoes`, `passos_implantacao`, `riscos`, `conformidade`).

**Ingestão de documentos** (disparada por `POST /reprocessar`): `extrator` (Docling, com fallback PyMuPDF/OCR) → `chunking` (parent-child) → `embedding` (E5, recria o Qdrant local e escreve `data/qdrant_index_metadata/metadata.json`) → `reload_resources`. Lê PDFs da raiz, de `docs/` e de `uploads/approved`.

**Configuração** (`bbsia/core/config.py`): loader `.env` caseiro (variáveis do SO vencem o `.env`, via `setdefault`), getters tipados com clamp (`get_env_int(min,max)`), `settings` como dataclasses `frozen` por domínio. **Gotcha:** `generator.py` consome o objeto `settings`, mas `retriever.py` e `pipeline.py` re-leem as mesmas variáveis via `get_env_*()` no carregamento do módulo — há dois caminhos de leitura; mudar um default num lugar não propaga ao outro. Referência completa de variáveis em `.env.example`.

**Segurança/middleware** (`app/security/auth.py` + `app/runtime/state.py`): `X-API-Key` com papéis read/admin (`hmac.compare_digest`), rate limit por IP. Rotas públicas: `/`, `/status`, `/docs`, `/redoc`, `/openapi.json` e prefixo `/web`. Auth só é exigida quando as chaves estão configuradas no `.env`.

## Restrições do projeto (de RPI/SPEC.md)

- Não quebrar os contratos dos endpoints `/chat` e `/search`.
- Inferência permanece **local via Ollama** — não migrar para nuvem.
- O LLM não deve inventar passos de solução fora do catálogo de soluções piloto ou dos documentos.

## Dados e versionamento

`data/` (raiz) é **gerado e ignorado pelo git** (índice Qdrant, metadados, chunks). O `.gitignore` usa `/data/` (só a raiz) justamente para que o **catálogo curado** em `bbsia/domain/catalogo/data/` seja versionado. `docs/`, `RPI/` e `.claude/` também são ignorados — o relatório em `RPI/diagnostico_rag_chatbot_semantico.md` está desatualizado (descreve o estado anterior à integração do catálogo); confie no código.
