"""不经过 Qdrant，直接用词项计数重算查询与各原件的点积，并与 04_retrieval.json 的分数核对。"""
import json, sys
from collections import Counter
from pathlib import Path
from docling.document_converter import DocumentConverter
from run_lab import terms

run = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/replay/normal")
req = json.loads((run / "03_request.json").read_text(encoding="utf-8"))
got = {c["doc_id"]: c["score"] for c in json.loads((run / "04_retrieval.json").read_text(encoding="utf-8"))["candidates"]}
q = Counter(terms(req["question"]))
conv = DocumentConverter()
ok = True
for doc_id, score in got.items():
    d = Counter(terms(conv.convert(run / "sources" / f"{doc_id}.docx").document.export_to_markdown()))
    shared = {t: (q[t], d[t]) for t in q if t in d}
    manual = sum(a * b for a, b in shared.values())
    ok &= manual == score
    print(f"{doc_id:12s} Qdrant={score:5.1f} 手算={manual:3d}  共享词项={shared}")
print("全部一致" if ok else "存在不一致")
