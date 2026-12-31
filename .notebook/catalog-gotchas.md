# Catalog Gotchas
> O catalogo de solucoes (coracao do modo diagnostico) nao esta presente nem versionado

Contexto: `bbsia/domain/catalogo/service.py` espera o catalogo curado em
`bbsia/domain/catalogo/data/solucoes_piloto.json` (`CATALOGO_FILE`, L18) e materializa chunks
em `data/solucoes_piloto_chunks.json` via `materialize_solution_chunks()`.

Gotcha 1 — RESOLVIDO (2026-06-16):
- Antes: faltava `bbsia/domain/catalogo/data/solucoes_piloto.json`; `load_catalog()` levantava FileNotFoundError.
- Agora: criado com 3 solucoes validas contra o schema (rag-jurisprudencia-tribunal, classificador-documentos-protocolo, dimensionamento-gpu-inferencia). Validado por checador stdlib (jsonschema nao instalado no python global).
- Para popular a colecao de solucoes: `make solucoes-embedding` (CLI `gerar_embeddings_solucoes`).

Gotcha 2 — RESOLVIDO (2026-06-16):
- Antes: `.gitignore` tinha `data/` (sem barra) → casava QUALQUER `data/`, inclusive `bbsia/domain/catalogo/data/`.
- Agora: trocado para `/data/` (so a raiz). Catalogo curado e versionavel; artefatos gerados na raiz seguem ignorados. Confirmado via `git check-ignore`.
- Nota lateral: o mesmo arquivo ainda ignora `RPI/`, `docs/`, `.claude/` (intencional).

Gotcha 3 — relatorio de diagnostico desatualizado:
- `RPI/diagnostico_rag_chatbot_semantico.md` (data 2026-04-30) descreve o estado ANTES da integracao do catalogo (diz que pipeline so faz "perguntar aos documentos").
- O codigo atual (commits a5b077a, 2b1d944) JA tem roteamento diagnostico, `search_domain`, `COLLECTION_SOLUTIONS`. Ler o relatorio como estado atual induz a erro — confiar no codigo.

Updated: 2026-06-16
