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

The retriever uses pure-Python TF-IDF and cosine similarity. The API loads demo graphs on demand and retains only the most recently requested Q&A index. Create a new graph dictionary when updating graph data, or call `build_index(graph)` explicitly after in-place changes. `retrieve_baseline` returns similarity matches after indexing. `retrieve_graphrag` returns nodes plus lists of entry and expanded file IDs.
