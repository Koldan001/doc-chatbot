import hashlib
import json
import re
from pathlib import Path

import numpy as np
from google.genai import types
from rank_bm25 import BM25Okapi

from app.ingest import chunk_document
from app.llm import client

#Constants for embedding and search with batch limits.
EMBED_MODEL = "gemini-embedding-001"
DATA = Path(__file__).parent.parent / "data"
RRF_K = 60
BATCH = 50
EMBED_RETRY = types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=8, initial_delay=10, max_delay=60))

#Loads existing chunks and vectors if they exist
chunks = json.loads((DATA / "chunks.json").read_text("utf-8")) if (DATA / "chunks.json").exists() else []
vectors = np.load(DATA / "vectors.npy") if chunks else np.zeros((0, 3072))

#Takes list of texts sends them in batchs of 50 and return one vector per text.
def embed(texts, task):
    values = []
    for start in range(0, len(texts), BATCH):
        response = client.models.embed_content(
            model=EMBED_MODEL,
            contents=texts[start:start + BATCH],
            config=types.EmbedContentConfig(task_type=task, http_options=EMBED_RETRY),
        )
        values += [embedding.values for embedding in response.embeddings]
    matrix = np.array(values)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)

#Splits text into lowercase words for BM25, keeps numbers also (CV-200) example.
def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

#Hashes document, if its already saved it gets skipped. Otherwise cuts into chunks, embdes them, indexes and saves them.
def add_document(name, data):
    global vectors
    digest = hashlib.sha256(data).hexdigest()
    if any(chunk["hash"] == digest for chunk in chunks):
        return False
    new = [{**chunk, "hash": digest} for chunk in chunk_document(name, data)]
    if not new:
        raise ValueError(f"No text found in {name}")
    vectors = np.vstack([vectors, embed([f"{chunk['doc']}\n{chunk['text']}" for chunk in new], "RETRIEVAL_DOCUMENT")])
    chunks.extend(new)
    DATA.mkdir(exist_ok=True)
    (DATA / "chunks.json").write_text(json.dumps(chunks), "utf-8")
    np.save(DATA / "vectors.npy", vectors)
    return True

#Ranks chunks by meaning and keyword(BM25) and merges both rankings with RRF and return top 8 with their id
def search(question, k=8):
    if not chunks:
        return []
    dense = np.argsort(-(vectors @ embed([question], "RETRIEVAL_QUERY")[0]))
    bm25 = BM25Okapi([tokens(f"{chunk['doc']} {chunk['text']}") for chunk in chunks])
    sparse = np.argsort(-bm25.get_scores(tokens(question)))
    scores = {}
    for ranking in (dense, sparse):
        for rank, index in enumerate(ranking):
            scores[index] = scores.get(index, 0) + 1 / (RRF_K + rank + 1)# adds +60 position so that first place isnt dominating => 1/ (60 + position)
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [{**chunks[index], "id": int(index)} for index in best]
