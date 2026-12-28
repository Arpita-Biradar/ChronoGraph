# Repository Q&A

Load a cached graph and reuse the engine for repeated questions about that graph.

```python
import json
from pathlib import Path
from app.qa import RepoQAEngine

graph = json.loads(Path("cached_repos/click.json").read_text(encoding="utf-8"))
engine = RepoQAEngine()
result = engine.answer("How are command arguments handled?", graph)
```

Run from `backend/`. Set `OPENAI_API_KEY` in the environment or `backend/.env` to enable model answers. Without a key or on API failure, answers use local structural summaries. Retrieved code is sent to OpenAI when model answers are enabled.

The retriever uses FAISS and the locally cached `sentence-transformers/all-MiniLM-L6-v2` model when available. It first checks `backend/.venv/models/all-MiniLM-L6-v2`, then the standard Hugging Face cache. To download the model to the standard cache once with network access, run:

```shell
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

The retriever only loads local model files and falls back to built-in TF-IDF if dependencies or weights are unavailable. Create a new graph dictionary when updating graph data, or call `build_index(graph)` explicitly after in-place changes. `retrieve_baseline` returns similarity matches after indexing. `retrieve_graphrag` returns nodes plus lists of entry and expanded file IDs.
