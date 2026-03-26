"""
Nirbhaya Sathi — rag_setup.py
Builds a ChromaDB vector store from legal_chunks.json.
Uses sentence-transformers (free, local, no API needed).

Run ONCE to build the DB:
    python rag_setup.py

Then query it anytime with:
    results = search_legal_rag("someone pushed me on the train")
"""

import json
import os
import chromadb
from chromadb.utils import embedding_functions

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
CHUNKS_FILE = os.path.join(BASE_DIR, "legal_chunks.json")
CHROMA_DIR  = os.path.join(BASE_DIR, "legal_rag_db")

# Free local embeddings — no API key needed
# Uses all-MiniLM-L6-v2 (22MB, fast, good quality)
EMBED_FN = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)


def build_rag():
    """Load legal_chunks.json → embed → store in ChromaDB."""
    print("Loading legal chunks...")
    with open(CHUNKS_FILE) as f:
        chunks = json.load(f)
    print(f"  Loaded {len(chunks)} legal sections")

    print("Initialising ChromaDB...")
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    # Delete existing collection if rebuilding
    try:
        client.delete_collection("legal_sections")
        print("  Deleted existing collection")
    except Exception:
        pass

    collection = client.create_collection(
        name="legal_sections",
        embedding_function=EMBED_FN,
        metadata={"hnsw:space": "cosine"}
    )

    # Prepare documents — combine title + text + keywords for richer embeddings
    ids       = []
    documents = []
    metadatas = []

    for chunk in chunks:
        doc_text = (
            f"{chunk['section']}: {chunk['title']}. "
            f"{chunk['text']} "
            f"Keywords: {', '.join(chunk['keywords'])}"
        )
        ids.append(chunk["id"])
        documents.append(doc_text)
        metadatas.append({
            "section":     chunk["section"],
            "title":       chunk["title"],
            "crime_types": ",".join(chunk["crime_types"]),
            "severity":    chunk["severity"],
            "keywords":    ",".join(chunk["keywords"]),
        })

    print(f"Embedding {len(documents)} documents (first time ~30s)...")
    collection.add(ids=ids, documents=documents, metadatas=metadatas)
    print(f"  ✅ Stored {collection.count()} documents in ChromaDB")
    print(f"  DB path: {CHROMA_DIR}")
    return collection


def get_collection(auto_build: bool = True):
    """Load existing ChromaDB collection, optionally building it if missing."""
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    try:
        return client.get_collection(
            name="legal_sections",
            embedding_function=EMBED_FN
        )
    except Exception:
        if not auto_build:
            raise
        build_rag()
        return client.get_collection(
            name="legal_sections",
            embedding_function=EMBED_FN
        )


def search_legal_rag(query: str, crime_type: str = None, n_results: int = 3) -> list:
    """
    Search the legal RAG for relevant IPC sections.

    Args:
        query:      complaint text in English
        crime_type: optional filter e.g. "physical_assault"
        n_results:  how many sections to return

    Returns:
        list of dicts with section, title, text, severity
    """
    collection = get_collection(auto_build=True)

    # Ask for extra candidates so in-Python filtering still returns enough results.
    candidate_count = max(n_results * 3, n_results)
    results = collection.query(
        query_texts=[query],
        n_results=candidate_count,
        include=["documents", "metadatas", "distances"]
    )

    output = []
    normalized_crime = (crime_type or "").strip().lower()

    for i in range(len(results["ids"][0])):
        distance = results["distances"][0][i]
        similarity = round(max(0.0, min(1.0, (1 - distance))) * 100, 1)

        # Only include results above similarity threshold
        if similarity < 30:
            continue

        meta = results["metadatas"][0][i]
        if normalized_crime:
            crime_types = [c.strip().lower() for c in str(meta.get("crime_types", "")).split(",") if c.strip()]
            if normalized_crime not in crime_types:
                continue

        output.append({
            "section":    meta["section"],
            "title":      meta["title"],
            "severity":   meta["severity"],
            "similarity": similarity,
            "keywords":   meta["keywords"].split(","),
        })

        if len(output) >= n_results:
            break

    return output


if __name__ == "__main__":
    # Build the RAG database
    build_rag()

    # Test queries
    print("\n" + "="*55)
    print("TEST QUERIES")
    print("="*55)

    test_cases = [
        ("someone pushed me on the train",          None),
        ("man touched me inappropriately in coach", None),
        ("my phone was stolen at platform",         None),
        ("chain snatching near station",            None),
        ("eve teasing whistling at woman",          None),
        ("threatened me with knife",                None),
    ]

    for query, crime_type in test_cases:
        print(f"\nQuery: '{query}'")
        results = search_legal_rag(query, crime_type)
        for r in results:
            print(f"  → {r['section']} ({r['similarity']}% match) — {r['severity']}")
            print(f"     {r['title']}")