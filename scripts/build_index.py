"""CLI: build / refresh the vector index over ALL knowledge sources (Layer A regs + Layer B KB).

Usage:
  python scripts/build_index.py            # incremental: skip unchanged docs (embedding-rot handling)
  python scripts/build_index.py --rebuild  # re-embed everything
"""
import sys, json, time, hashlib, argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.ingest import discover_files, parse_document, chunk_text, source_label
from src.regtest_rag.indexing import Embedder, VectorStore


def file_hash(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true", help="re-embed every document")
    args = ap.parse_args()

    cfg = load_settings()
    chroma_dir = cfg["paths"]["chroma_dir"]
    Path(chroma_dir).mkdir(parents=True, exist_ok=True)
    hash_path = Path(chroma_dir) / "_doc_hashes.json"
    hashes = {} if args.rebuild or not hash_path.exists() else json.loads(hash_path.read_text())

    t0 = time.time()
    embedder = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(chroma_dir, embedder)

    total_new = 0
    per_source = {}
    for src in cfg["knowledge"]["sources"]:
        name, root, track = src["name"], src["path"], src["track"]
        files = discover_files(Path(root))
        new_chunks = 0
        for path in files:
            h, key = file_hash(path), str(path)
            if not args.rebuild and hashes.get(key) == h:
                continue                                       # unchanged -> skip re-embedding
            store.delete_doc(str(path))                        # drop any stale chunks for this doc
            raw = parse_document(path)
            chunks = chunk_text(raw, source_label(path, name), track, path,
                                cfg["chunking"]["max_chars"], cfg["chunking"]["overlap_chars"])
            new_chunks += store.upsert(chunks, show=False)
            hashes[key] = h
        per_source[name] = (len(files), new_chunks)
        total_new += new_chunks

    hash_path.write_text(json.dumps(hashes, indent=2))
    dt = time.time() - t0
    print(f"Index built in {dt:.1f}s | collection size: {store.count()} chunks | new/changed: {total_new}")
    for name, (nf, nc) in per_source.items():
        print(f"  {name:12} files={nf:3}  new/changed chunks={nc}")


if __name__ == "__main__":
    main()
