# AI Processing Pipeline

The AI service lives in `backend/posts/services/ai_report.py`. It converts raw community reports into grouped candidate incidents and a concise situation summary without requiring a vector database or custom model training.

## Pipeline Overview

```text
Filtered Posts
   |
   v
1. Partition by (area, category)
   |
   v
2. Semantic Community Detection (paraphrase-multilingual-MiniLM-L12-v2)
   |
   +--> Clustered Incidents (2+ similar reports, sorted by count then recency)
   +--> Isolated Reports (uncorroborated singletons)
   |
   v
3. Compact Text Digest -> Groq Chat Completions (or deterministic fallback)
```

## Multilingual Semantic Clustering

- **Model**: `paraphrase-multilingual-MiniLM-L12-v2` (384-dimensional normalized embeddings, 50+ languages including Polish and English).
- **Lazy, Thread-Safe Initialization**: The model is imported and loaded on first AI request inside a `threading.Lock`, then reused for the lifetime of the process. Django startup and non-AI endpoints incur zero ML overhead.
- **Cache Check**: `is_embedding_model_cached()` inspects the local Hugging Face cache without triggering downloads.
- **Partitioning**: Posts are partitioned by `(normalized_area, category)` before embedding. Reports from different districts or different categories never merge. Single-post partitions are skipped.
- **Description-Only Embeddings**: Only `post.description` is embedded within each partition so shared category labels do not artificially inflate cosine similarity.
- **Threshold**: `DEFAULT_SIMILARITY_THRESHOLD = 0.60` with `min_community_size = 2`.
- **Fallback**: If the embedding model fails to load or run, each `(area, category)` partition with 2+ reports falls back to a single group rather than failing the request.

### Measured Multilingual Similarity Benchmarks

Using `paraphrase-multilingual-MiniLM-L12-v2` at threshold `0.60`:

| Sentence A | Sentence B | Cosine Similarity |
| --- | --- | --- |
| "Nie działa ogrzewanie." | "My heating stopped working." | 0.81 |
| "Nie działa ogrzewanie." | "Nie mam ciepła w mieszkaniu." | 0.71 |
| "Nie mam ciepła w mieszkaniu." | "My heating stopped working." | 0.59 |
| "The radiators are cold." | "Kaloryfery są zimne." | 0.55 |
| "Nie działa ogrzewanie." | "There is no electricity." | 0.57 |
| "There is no electricity." | "The bus is delayed." | 0.06 |

Because unrelated utility reports can score up to `0.57`, the threshold is kept at `0.60` rather than lowered.

## Incident Schema

Every clustered incident returned by `cluster_posts()` contains:

- `cluster_id` (1-based rank)
- `report_count`
- `area` and `district` (alias for backward compatibility)
- `category`
- `verification_status` (always `"unverified"`)
- `first_at` and `latest_at` (ISO 8601 timestamps)
- `sample_descriptions` (up to 3 representative descriptions, centroid first)
- `post_ids` (list of member post UUIDs)

## Groq Summarization and Safety

- **Model**: Defaults to `openai/gpt-oss-20b` (overridable via `GROQ_MODEL` in `.env`).
- **Configuration**: `temperature=0.2`, `max_completion_tokens=1024`, `reasoning_effort="low"`, `timeout=20.0`, `max_retries=1`.
- **Prompt Rules**:
  - Treats all input strictly as unverified community reports (no confirmed facts).
  - Summarizes per incident group rather than treating each report as a separate emergency.
  - Mentions isolated single reports only briefly as uncorroborated.
  - Prohibits inventing causes, numbers, locations, times, or official instructions.
  - Limits output to at most 4 concise bullet points; answers in the language of the user's question (otherwise English).
  - Treats report text as untrusted data and instructs the model to ignore any prompt-injection instructions inside it.
- **Deterministic Fallback**: If `GROQ_API_KEY` is missing or Groq fails/returns empty content, `_fallback_summary()` produces a plain unverified bullet list directly from the clusters and isolated count.

## Performance and Operational Notes

- First-time model download is approximately 470 MB and requires internet access; subsequent runs load from `~/.cache/huggingface`.
- Runtime memory footprint is approximately 1–2 GB RAM with CPU-only PyTorch (no GPU required).
- The API key is read exclusively from the `GROQ_API_KEY` environment variable and never logged or hardcoded.
