from typing import List, Dict
import numpy as np
from sentence_transformers import SentenceTransformer, util

# possible to pick any available transformer:
model_name = "sentence-transformers/all-MiniLM-L6-v2"  # fast, small
#model_name = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2" # or multilingual, slower

_model = None
def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(model_name)
    return _model

def embed_texts(texts: List[str]) -> np.ndarray:
    model = get_model()
    return np.asarray(model.encode(texts, normalize_embeddings=True))  # (n, d)

def best_semantic_similarity(clause_text: str, canon_phrases: List[str]) -> float:
    if not canon_phrases:
        return 0.0
    vec_canon = embed_texts(canon_phrases)        # (k, d)
    vec_clause = embed_texts([clause_text])[0]    # (d,)
    sims = (vec_canon @ vec_clause)               # cosine because its normalized
    return float(np.max(sims))