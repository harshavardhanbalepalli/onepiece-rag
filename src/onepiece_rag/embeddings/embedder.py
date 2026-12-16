"""Local embedding model (ADR 005): BAAI/bge-small-en-v1.5 via fastembed (ONNX, no PyTorch).

- 384-dim vectors, max input 512 tokens (~2,000 chars) -> fits our 1,800-char chunks.
- Model files (~130 MB) download once to a local cache, then everything runs offline.
- Passages and queries are embedded DIFFERENTLY: BGE was trained with an instruction
  prefix on queries, so query_embed() adds it for us. Mixing these up silently hurts recall.
"""

from collections.abc import Iterable

from fastembed import TextEmbedding

MODEL_NAME = "BAAI/bge-small-en-v1.5"


class Embedder:
    def __init__(self, model_name: str = MODEL_NAME):
        self.model = TextEmbedding(model_name=model_name)   # loads (and first time downloads) the model

    def embed_passages(self, texts: Iterable[str], batch_size: int = 64) -> list[list[float]]:
        return [v.tolist() for v in self.model.passage_embed(texts, batch_size=batch_size)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.query_embed(text))).tolist()
