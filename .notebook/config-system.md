# Config System
> Carregamento .env sem dependencia externa + settings imutaveis por dominio

Entry: `bbsia/core/config.py`
- `load_env_file()` (L19) — parser .env caseiro, usa `os.environ.setdefault` (env do SO vence o .env). Roda no import (L178).
- Getters tipados com clamp: `get_env_int(min_value, max_value)`, `get_env_bool` (aceita sim/s/on), `get_env_list`, `get_env_str`.
- `load_settings()` → `AppSettings` (frozen dataclass) agrupado por dominio: `ApiAuthUploadSettings`, `OllamaGenerationSettings`, `EmbeddingsSettings`, `RetrievalSettings`, `RerankerSettings`, `IngestionSettings`.

Gotcha de consistencia: nem todos os modulos consomem `settings`. `generator.py` usa `from ...config import settings` (objeto), mas `retriever.py` e `pipeline.py` re-leem via `get_env_*()` direto no nivel do modulo. Mesmas envs, dois caminhos de leitura — mudar default num lugar nao propaga ao outro.

Defaults relevantes: `DEFAULT_MODEL=qwen3.5:7b-instruct`, `EMBEDDING_MODEL=intfloat/multilingual-e5-large` (dim 1024), `HF_LOCAL_FILES_ONLY=true`, `TOP_K=5`, `ENABLE_RERANKER=true`, `RRF_K=60`. Referencia em `.env.example`.

Updated: 2026-06-16
