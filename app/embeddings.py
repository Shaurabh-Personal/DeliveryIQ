"""Optional meaning-based embeddings for the experimental hybrid retrieval profile.

The app does not need this file's dependency. Keyword retrieval is the default and uses
the Python standard library only (see project-management/decisions/ADR-001-python-first.md).

To try hybrid retrieval, install one optional package on your own computer:

    pip install sentence-transformers

The first use downloads a small open model (about 90 MB) and then runs offline. Nothing
is sent to an AI provider. Then:

    python app/retrieval_experiment.py

Without the package, the experiment reports the hybrid profile as "not evaluated".
"""
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def load(model=MODEL):
    """Return (embedder, description), or (None, reason) when the optional package is missing."""
    try:
        from sentence_transformers import SentenceTransformer     # optional dependency
    except Exception as e:                                        # not installed, or its own imports failed
        return None, f"optional package sentence-transformers is not available ({type(e).__name__})"
    try:
        st = SentenceTransformer(model)
    except Exception as e:                                        # no network on first use, or no disk space
        return None, f"the embedding model could not be loaded ({type(e).__name__}: {str(e)[:120]})"

    def embed(texts):
        return [list(map(float, v)) for v in st.encode(list(texts), normalize_embeddings=True)]
    return embed, model
