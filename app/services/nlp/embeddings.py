from typing import Protocol, Sequence

import numpy as np


class TextEncoder(Protocol):
    def encode(
        self,
        sentences: Sequence[str],
        batch_size: int = 32,
        show_progress_bar: bool = False,
        convert_to_numpy: bool = True,
        normalize_embeddings: bool = True,
    ) -> np.ndarray:
        ...


def load_embedding_model(model_name: str) -> TextEncoder:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def encode_texts(model: TextEncoder, texts: Sequence[str]) -> np.ndarray:
    if not texts:
        return np.empty((0, 0), dtype=float)
    return np.asarray(
        model.encode(
            list(texts),
            batch_size=min(32, len(texts)),
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
    )
