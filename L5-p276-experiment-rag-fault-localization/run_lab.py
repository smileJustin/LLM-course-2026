"""L5 第 276-281 页 RAG 故障定位实验（按课件描述自行重建的版本）。

数据流：DOCX 原件 --Docling--> 解析网格与字段 --Qdrant Local--> 稀疏向量检索与过滤
        --Haystack Pipeline(retrieve -> assemble -> evaluate)--> 规则核验结果。
每个场景把各站产物写成 01-06 六个 JSON，最后汇总 summary.json。

用法：
    python run_lab.py --out runs/replay                 # 课件的五组
    python run_lab.py --out runs/extra --extras         # 另加本人的补充对照
    python run_lab.py --out runs/one --scenario drop_retrieval
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from typing import Any

from docling.document_converter import DocumentConverter
from haystack import Pipeline, component
from qdrant_client import QdrantClient, models

import make_sources

A1 = "C-240-A1"
COLLECTION = "c240_lab"

# ---------------------------------------------------------------- 场景定义
BASE = dict(role="reviewer", region="LW", cutoff=20260824, incident_date="2026-08-20",
            limit=8, must_not=[], assembly_fault=None, evaluator_fault=None)

CORE = {
    "normal": dict(note="正常请求"),
    "drop_retrieval": dict(must_not=[A1], note="检索故障：查询多了排除 C-240-A1 的 must_not"),
    "drop_assembly": dict(assembly_fault="drop_a1", note="组包故障：assemble 丢弃 C-240-A1"),
    "history_replay": dict(cutoff=20260821, note="历史回放：可知截止日 08-21"),
    "frontline": dict(role="frontline", note="售后一线身份"),
}
EXTRAS = {
    "x_drop_retrieval_limit10": dict(must_not=[A1], limit=10, note="保留排除项，只把 limit 提到 10"),
    "x_limit7": dict(limit=7, note="正常过滤，只把 limit 从 8 改成 7"),
    "x_date_0814": dict(incident_date="2026-08-14", note="事故日与工单同步移到 08-14"),
    "x_date_0815": dict(incident_date="2026-08-15", note="事故日与工单同步移到 08-15"),
    "x_strip_a1_start": dict(assembly_fault="strip_a1_start", note="A1 进入证据包，但组包删掉了“故障日起”字段"),
    "x_readfault_0820": dict(evaluator_fault="ignore_a1_start", note="读取故障：核验器不比较 A1 起始日，事故日 08-20"),
    "x_readfault_0814": dict(evaluator_fault="ignore_a1_start", incident_date="2026-08-14",
                             note="读取故障：核验器不比较 A1 起始日，事故日 08-14"),
}


# ---------------------------------------------------------------- 01 解析
def parse_sources(sources: dict) -> dict:
    """用 Docling 解析每份 DOCX，保留表格网格，并从网格提取字段。"""
    conv = DocumentConverter()
    parsed = {}
    for doc_id, info in sources.items():
        doc = conv.convert(info["path"]).document
        tables = []
        fields: dict[str, Any] = {}
        charges, fault_map, registry = [], [], []
        for t in doc.tables:
            grid = [[c.text.strip() for c in row] for row in t.data.grid]
            tables.append({"ref": t.self_ref, "grid": grid})
            header, rows = grid[0], grid[1:]
            if header == ["项目", "内容"]:
                for k, v in rows:
                    fields[k] = v
            elif header[0] == "费用项目":
                for k, v in rows:
                    charges.append({"item": k, "amount": int(v), "ref": f"{doc_id} {t.self_ref}"})
            elif header == ["故障码", "模块", "维修项"]:
                for code, module, action in rows:
                    fault_map.append({"code": code, "module": module, "action": action})
            elif header[0] == "行号":
                for row_no, part, kind, status in rows:
                    registry.append({"row": row_no, "doc_id": part, "kind": kind, "status": status})
            else:
                raise ValueError(f"{doc_id}: 未识别的表头 {header}")
        parsed[doc_id] = {
            "doc_id": doc_id,
            "markdown": doc.export_to_markdown(),
            "texts": [{"ref": x.self_ref, "text": x.text} for x in doc.texts],
            "tables": tables,
            "fields": fields, "charges": charges, "fault_map": fault_map, "registry": registry,
            "meta": info["meta"],
            "sha256": hashlib.sha256(Path(info["path"]).read_bytes()).hexdigest()[:16],
        }
    return parsed


# ---------------------------------------------------------------- 02 编码与写入
TOKEN_ID = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")
CJK_RUN = re.compile(r"[一-鿿]+")


def terms(text: str) -> list[str]:
    """编号类词项（如 C-240、F17、MX72）加中文双字。"""
    out = TOKEN_ID.findall(text)
    for run in CJK_RUN.findall(text):
        out += [run[i:i + 2] for i in range(len(run) - 1)]
    return out


def encode(text: str, vocab: dict[str, int]) -> models.SparseVector:
    c = Counter(t for t in terms(text) if t in vocab)
    idx = sorted(vocab[t] for t in c)
    inv = {v: k for k, v in vocab.items()}
    return models.SparseVector(indices=idx, values=[float(c[inv[i]]) for i in idx])


def build_index(parsed: dict):
    vocab: dict[str, int] = {}
    for doc_id in make_sources.ORDER:
        for t in terms(parsed[doc_id]["markdown"]):
            vocab.setdefault(t, len(vocab))
    client = QdrantClient(":memory:")
    client.create_collection(COLLECTION, vectors_config={},
                             sparse_vectors_config={"terms": models.SparseVectorParams()})
    points, listing = [], []
    for n, doc_id in enumerate(make_sources.ORDER, start=1):
        p = parsed[doc_id]
        m = p["meta"]
        vec = encode(p["markdown"], vocab)
        payload = {"doc_id": doc_id, "title": m["title"], "kind": m["kind"], "region": m["region"],
                   "status": m["status"], "ingested_at": m["ingested_at"], "roles": m["roles"],
                   "text": p["markdown"], "fields": p["fields"], "charges": p["charges"],
                   "fault_map": p["fault_map"], "registry": p["registry"]}
        points.append(models.PointStruct(id=n, vector={"terms": vec}, payload=payload))
        listing.append({"point": n, "doc_id": doc_id, "region": m["region"], "status": m["status"],
                        "ingested_at": m["ingested_at"], "roles": m["roles"], "nnz": len(vec.indices)})
    res = client.upsert(COLLECTION, points)
    index_log = {"collection": COLLECTION, "upsert_status": str(res.status.value),
                 "points_count": client.count(COLLECTION).count, "vocab_size": len(vocab), "points": listing}
    return client, vocab, index_log


# ---------------------------------------------------------------- Haystack 组件
@component
class Retrieve:
    def __init__(self, client: QdrantClient, vocab: dict[str, int]):
        self.client, self.vocab = client, vocab

    @component.output_types(candidates=list, log=dict)
    def run(self, request: dict):
        must = [
            models.FieldCondition(key="region", match=models.MatchValue(value=request["region"])),
            models.FieldCondition(key="roles", match=models.MatchAny(any=[request["role"]])),
            models.FieldCondition(key="ingested_at", range=models.Range(lte=request["cutoff"])),
            models.FieldCondition(key="status", match=models.MatchAny(any=["formal", "reference"])),
        ]
        must_not = [models.FieldCondition(key="doc_id", match=models.MatchValue(value=x))
                    for x in request["must_not"]]
        flt = models.Filter(must=must, must_not=must_not or None)
        qvec = encode(request["question"], self.vocab)
        hits = self.client.query_points(COLLECTION, query=qvec, using="terms", query_filter=flt,
                                        limit=request["limit"], with_payload=True).points
        cands = [{"rank": i, "point": h.id, "score": h.score, **h.payload} for i, h in enumerate(hits, 1)]
        log = {
            "filter": {"must": {"region": request["region"], "roles_any": [request["role"]],
                                "ingested_at_lte": request["cutoff"], "status_any": ["formal", "reference"]},
                       "must_not": {"doc_id": request["must_not"]}},
            "limit": request["limit"], "query_nnz": len(qvec.indices),
            "candidates": [{"rank": c["rank"], "point": c["point"], "doc_id": c["doc_id"],
                            "score": c["score"], "status": c["status"]} for c in cands],
        }
        return {"candidates": cands, "log": log}


@component
class Assemble:
    @component.output_types(documents=list, log=dict)
    def run(self, candidates: list, request: dict):
        kept, dropped, modified = [], [], []
        for c in candidates:
            if c["status"] != "formal":
                dropped.append({"doc_id": c["doc_id"], "reason": "reference_only"})
                continue
            if request["assembly_fault"] == "drop_a1" and c["doc_id"] == A1:
                dropped.append({"doc_id": c["doc_id"], "reason": "injected_assembly_drop"})
                continue
            if request["assembly_fault"] == "strip_a1_start" and c["doc_id"] == A1:
                c = {**c, "fields": {k: v for k, v in c["fields"].items() if k != "故障日起"}}
                modified.append({"doc_id": A1, "reason": "injected_field_strip", "field": "故障日起"})
            kept.append(c)
        log = {"received": [c["doc_id"] for c in candidates], "kept": [c["doc_id"] for c in kept],
               "dropped": dropped, "modified": modified,
               "a1_fields_delivered": next((c["fields"] for c in kept if c["doc_id"] == A1), None)}
        return {"documents": kept, "log": log}


@component
class Evaluate:
    """确定性规则核验器：只读取证据包里实际交付的字段。"""

    @component.output_types(answer=dict)
    def run(self, documents: list, request: dict):
        pkg = {d["doc_id"]: d for d in documents}
        ans: dict[str, Any] = {"status": None, "executor": None, "items": [], "pending": [],
                               "missing": [], "trace": [], "evidence_ids": sorted(pkg)}

        def done(status):
            ans["status"] = status
            return {"answer": ans}

        ticket = pkg.get("S-LW-819")
        if ticket:
            f = ticket["fields"]
            ans["facts"] = {"合同号": f["合同号"], "故障日": f["故障日"], "故障码": f["故障码"],
                            "保修状态": f["保修状态"], "费用": {c["item"]: c["amount"] for c in ticket["charges"]}}
        # 角色范围：费用责任由合同核验员判断
        if request["role"] != "reviewer":
            ans["pending"] = ["费用责任"]
            ans["trace"].append("角色不是合同核验员，只提供可读事实并转交")
            return done("refer_to_reviewer")
        # 基准附件：主合同日期 + v2 过渡条款
        contract, v2 = pkg.get("C-240"), pkg.get("W-LW-v2")
        baseline = None
        if contract and v2:
            signed, effective = contract["fields"]["签署日"], contract["fields"]["生效日"]
            t = v2["fields"]
            use_v1 = signed < t["过渡签署日早于"] and effective <= t["过渡生效日不晚于"]
            baseline_id = "W-LW-v1" if use_v1 else "W-LW-v2"
            baseline = pkg.get(baseline_id)
            ans["baseline"] = baseline_id
            ans["trace"].append(f"C-240 签署 {signed}、生效 {effective}，按 W-LW-v2 §2 过渡条款选 {baseline_id}")
            if baseline:
                ans["executor"] = {"value": baseline["fields"]["过保维修执行方"],
                                   "basis": ["C-240 §7", "W-LW-v2 §2", f"{baseline_id} §4"]}
        # 登记册：配套件是否齐备
        reg = pkg.get("REG-C240")
        if reg is None:
            ans["pending"] = ["零件费承担方", "现场工时费承担方"]
            ans["trace"].append("证据包中没有登记册，无法确认正式配套件是否齐备")
            return done("registry_unconfirmed")
        required = [r["doc_id"] for r in reg["registry"] if r["status"] == "正式"]
        ans["missing"] = [x for x in required if x not in pkg]
        if ans["missing"] or not (ticket and contract and v2 and baseline and pkg.get("P-MX72-r3")):
            for x in ("S-LW-819", "C-240", "P-MX72-r3"):
                if x not in pkg and x not in ans["missing"]:
                    ans["missing"].append(x)
            ans["pending"] = ["零件费承担方", "现场工时费承担方"]
            ans["trace"].append(f"登记册要求的或必需的材料缺席：{ans['missing']}")
            return done("missing_required_evidence")
        # 事件事实
        f = ticket["fields"]
        module = next((m["module"] for m in pkg["P-MX72-r3"]["fault_map"] if m["code"] == f["故障码"]), None)
        out_of_warranty = f["保修状态"] == "已过保"
        ans["trace"].append(f"工单：故障日 {f['故障日']}、{f['故障码']}、{f['保修状态']}；手册 §6：{f['故障码']} -> {module}")
        # A1 局部覆盖
        a1 = pkg[A1]["fields"]
        if request["evaluator_fault"] == "ignore_a1_start":
            date_ok = True
            ans["trace"].append("【注入的读取故障】未比较 A1 起始日")
        else:
            if "故障日起" not in a1:
                ans["missing"] = [f"{A1} 字段：故障日起"]
                ans["pending"] = ["零件费承担方"]
                ans["trace"].append("A1 已交付，但缺少起始日字段，无法判断是否触发")
                return done("missing_required_field")
            date_ok = f["故障日"] >= a1["故障日起"]
        covered = out_of_warranty and module == a1["覆盖模块"] and date_ok
        ans["trace"].append(f"A1 §3：覆盖模块 {a1['覆盖模块']}，起始 {a1.get('故障日起')}，本次{'触发' if covered else '不触发'}")
        base = baseline["fields"]
        for c in ticket["charges"]:
            if c["item"] == a1["覆盖费用项目"] and covered:
                payer, basis = a1["零件费承担方"], [f"{A1} §3", "S-LW-819 §1", "P-MX72-r3 §6", c["ref"]]
            else:
                key = "过保零件费承担方" if c["item"] == "零件费" else "过保现场工时费承担方"
                payer, basis = base[key], [f"{ans['baseline']} §4", c["ref"]]
            ans["items"].append({"item": c["item"], "payer": payer, "amount": c["amount"], "basis": basis})
        ans["total"] = sum(c["amount"] for c in ticket["charges"])
        return done("answered")


# ---------------------------------------------------------------- 运行一个场景
def dump(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def run_scenario(name: str, cfg: dict, out: Path) -> dict:
    sdir = out / name
    sdir.mkdir(parents=True, exist_ok=True)
    req = {**BASE, **{k: v for k, v in cfg.items() if k != "note"}}
    req["scenario"], req["note"] = name, cfg.get("note", "")
    req["question"] = (f"合同 C-240 项下 MX72 设备 {req['incident_date']} 在 LW 地区发生 F17 故障，已过保。"
                       "维修由谁执行？零件费和现场工时费分别由谁承担？")

    sources = make_sources.build(sdir / "sources", req["incident_date"])
    parsed = parse_sources(sources)
    dump(sdir / "01_parse.json", {k: {x: v[x] for x in ("sha256", "tables", "fields", "charges",
                                                         "fault_map", "registry")} for k, v in parsed.items()})
    client, vocab, index_log = build_index(parsed)
    dump(sdir / "02_index.json", index_log)
    dump(sdir / "03_request.json", req)

    pipe = Pipeline()
    pipe.add_component("retrieve", Retrieve(client, vocab))
    pipe.add_component("assemble", Assemble())
    pipe.add_component("evaluate", Evaluate())
    pipe.connect("retrieve.candidates", "assemble.candidates")
    pipe.connect("assemble.documents", "evaluate.documents")
    res = pipe.run({"retrieve": {"request": req}, "assemble": {"request": req}, "evaluate": {"request": req}},
                   include_outputs_from={"retrieve", "assemble", "evaluate"})
    dump(sdir / "04_retrieval.json", res["retrieve"]["log"])
    dump(sdir / "05_assembly.json", res["assemble"]["log"])
    ans = res["evaluate"]["answer"]
    dump(sdir / "06_answer.json", ans)

    cand_ids = [c["doc_id"] for c in res["retrieve"]["log"]["candidates"]]
    kept = res["assemble"]["log"]["kept"]
    a1_point = next(p["point"] for p in index_log["points"] if p["doc_id"] == A1)
    return {
        "scenario": name, "note": req["note"],
        "index_points": index_log["points_count"], "candidates": len(cand_ids), "evidence": len(kept),
        "a1_point": a1_point, "a1_in_index": True, "a1_in_candidates": A1 in cand_ids, "a1_in_evidence": A1 in kept,
        "a1_rank": cand_ids.index(A1) + 1 if A1 in cand_ids else None,
        "a1_score": next((c["score"] for c in res["retrieve"]["log"]["candidates"] if c["doc_id"] == A1), None),
        "status": ans["status"],
        "executor": (ans["executor"] or {}).get("value"),
        "items": {i["item"]: f"{i['payer']} {i['amount']}" for i in ans["items"]},
        "missing": ans["missing"], "pending": ans["pending"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/replay")
    ap.add_argument("--scenario", action="append", help="只跑指定场景，可重复")
    ap.add_argument("--extras", action="store_true", help="同时运行补充对照")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    table = dict(CORE)
    if args.extras:
        table.update(EXTRAS)
    if args.scenario:
        allsc = {**CORE, **EXTRAS}
        table = {k: allsc[k] for k in args.scenario}
    rows = [run_scenario(k, v, out) for k, v in table.items()]
    summary = {
        "environment": {"python": sys.version.split()[0], "platform": sys.platform,
                        **{p: version(p) for p in ("docling-slim", "qdrant-client", "haystack-ai", "python-docx")}},
        "scenarios": rows,
    }
    dump(out / "summary.json", summary)
    for r in rows:
        print(f"{r['scenario']:26s} {r['index_points']}/{r['candidates']}/{r['evidence']}  "
              f"A1 候选={r['a1_in_candidates']!s:5} 证据包={r['a1_in_evidence']!s:5} "
              f"{r['status']:26s} {r['items']}")


if __name__ == "__main__":
    main()
