# RAG Pipeline
> Roteamento por intencao: modo documental vs modo diagnostico

Entry: `bbsia/rag/orchestration/pipeline.py:answer_question()` e `answer_question_stream()`
Chamado via facade `rag/public_api/engine.py`, exposto em `app/routers/rag.py:chat()` (NDJSON streaming).

Roteamento de intencao: `pipeline.py:_is_diagnostic_query()` — normaliza (sem acento, lower) e casa contra `DIAGNOSTIC_INTENT_TERMS` (problema, sintoma, falha, erro, solucao, risco...).
- NAO diagnostico → busca so em documentos (`RETRIEVAL_DOMAIN_DOCUMENTS`).
- Diagnostico → busca em solucoes (`RETRIEVAL_DOMAIN_SOLUTIONS`) + documentos; contexto separado em "SOLUCOES CANDIDATAS" / "EVIDENCIAS DOCUMENTAIS" (`_build_diagnostic_context`).

Recuperacao: `rag/retrieval/retriever.py:search_domain()` — dense (Qdrant) + sparse (BM25 local) → RRF (`RRF_K=60`) → reranker cross-encoder opcional (`ENABLE_RERANKER` default true, `RERANKER_TOP_N=3`). Colecao escolhida por `_COLLECTION_BY_RETRIEVAL_DOMAIN`.

Geracao: `rag/generation/generator.py:query_ollama()` / `query_ollama_stream()` (POST /api/generate, temp 0.3). Prompt em `build_prompt()`: `SYSTEM_PROMPT` sempre; `DIAGNOSTIC_PROMPT` anexado quando diagnostico (exige secoes Diagnostico/Solucao/Passos/Riscos, so itens do catalogo).

Guardas / fallbacks (todos em pipeline.py):
- Diagnostico sem solucao do catalogo → `NO_SOLUTION_RESPONSE` (nao recomenda passos).
- Sem resultados ou sinal fraco (`_retrieval_has_answer_signal`, limiar `MIN_DENSE_SCORE_FOR_ANSWER`) → `NO_EVIDENCE_RESPONSE`.
- LLM "declina" tendo contexto → `_extractive_grounded_answer()` (resumo extrativo).
- LLM lanca excecao → `_extractive_fallback_answer()`.
- Faithfulness NLI: sincrona (`ENABLE_SYNC_FAITHFULNESS`) e streaming (`ENABLE_STREAM_FAITHFULNESS`) — ambas OFF por default.

Seguranca Ollama (`generator.py`): `validate_ollama_endpoint()` exige loopback salvo `ALLOW_REMOTE_OLLAMA`; `validate_ollama_model()` exige modelo em `ALLOWED_LLM_MODELS`.

Updated: 2026-06-16
