import json
from pathlib import Path

path = Path("data/processed/528007024733278c19d1cb9b7ccb3b1ed1c54192dbcc661efc3ed3e1e46c958a6.json")

print("FILE EXISTS =", path.exists())
print("FILE =", path)

if path.exists():
    document = json.loads(path.read_text(encoding="utf-8"))

    print("DOCUMENT ID =", document.get("document_id"))
    print("TITLE =", document.get("title"))
    print("CHUNKS =", len(document.get("chunks", [])))

    if document.get("chunks"):
        print("FIRST CHUNK ID =", document["chunks"][0].get("chunk_id"))
        print("LAST CHUNK ID =", document["chunks"][-1].get("chunk_id"))
