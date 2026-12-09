"""生成十份合成原件（DOCX）。

内容按 L5 课件第 269-279 页描述的 C-240 案例重建：编号、日期、金额、
角色范围与课件一致；课件没有给出的条款措辞由本人补写。
每份原件由若干段落和“项目 | 内容”两列表格组成，表格承载需要被程序读取的字段。
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from docx import Document

# 每份原件的检索属性（写入 Qdrant payload）
META = {
    "S-LW-819": dict(title="售后工单 S-LW-819", kind="ticket", region="LW", status="formal",
                     ingested_at=None, roles=["reviewer", "frontline"]),  # 入库日=事故日
    "C-240-A1": dict(title="合同 C-240 补充协议 A1", kind="amendment", region="LW", status="formal",
                     ingested_at=20260822, roles=["reviewer"]),
    "W-LW-v2": dict(title="LW 区保修附件 v2", kind="warranty", region="LW", status="formal",
                    ingested_at=20260701, roles=["reviewer", "frontline"]),
    "W-LW-v1": dict(title="LW 区保修附件 v1", kind="warranty", region="LW", status="formal",
                    ingested_at=20260101, roles=["reviewer", "frontline"]),
    "C-240": dict(title="设备服务主合同 C-240", kind="contract", region="LW", status="formal",
                  ingested_at=20260710, roles=["reviewer"]),
    "P-MX72-r3": dict(title="MX72 维修手册 r3", kind="manual", region="LW", status="formal",
                      ingested_at=20260301, roles=["reviewer", "frontline"]),
    "FAQ-MX72-11": dict(title="MX72 常见问题 FAQ 第 11 条（旧）", kind="faq", region="LW", status="reference",
                        ingested_at=20250901, roles=["reviewer", "frontline"]),
    "REG-C240": dict(title="合同 C-240 配套件登记册", kind="registry", region="LW", status="formal",
                     ingested_at=20260823, roles=["reviewer"]),
    "C-240-A2-draft": dict(title="合同 C-240 补充协议 A2（草案）", kind="amendment", region="LW", status="draft",
                           ingested_at=20260818, roles=["reviewer"]),
    "W-NE-v2": dict(title="NE 区保修附件 v2", kind="warranty", region="NE", status="formal",
                    ingested_at=20260701, roles=["reviewer", "frontline"]),
}

# 写入顺序决定点号；C-240-A1 为点 4（与课件一致）
ORDER = ["S-LW-819", "W-LW-v1", "W-LW-v2", "C-240-A1", "C-240", "P-MX72-r3",
         "FAQ-MX72-11", "REG-C240", "C-240-A2-draft", "W-NE-v2"]


def _doc(title: str):
    d = Document()
    d.add_heading(title, level=1)
    return d


def _table(d, rows, header=("项目", "内容")):
    t = d.add_table(rows=1 + len(rows), cols=len(header))
    for j, h in enumerate(header):
        t.cell(0, j).text = h
    for i, row in enumerate(rows, start=1):
        for j, v in enumerate(row):
            t.cell(i, j).text = str(v)
    return t


def build(out_dir: Path, incident_date: str = "2026-08-20") -> dict:
    """写出十份 DOCX，返回 {doc_id: {path, meta}}。只有工单随 incident_date 变化。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    inc = dt.date.fromisoformat(incident_date)
    docs = {}

    # 1 工单
    d = _doc("售后工单 S-LW-819")
    d.add_paragraph("§1 事件登记。合同 C-240 项下 MX72 设备在 LW 地区报修，故障码 F17。")
    _table(d, [("工单号", "S-LW-819"), ("合同号", "C-240"), ("设备型号", "MX72"), ("地区", "LW"),
               ("故障日", incident_date), ("故障码", "F17"), ("保修状态", "已过保")])
    d.add_paragraph("§2 费用明细。以下为本次维修的两项费用。")
    _table(d, [("零件费", "4800"), ("现场工时费", "1200")], header=("费用项目", "金额（元）"))
    docs["S-LW-819"] = d

    # 2 保修附件 v1
    d = _doc("LW 区保修附件 W-LW-v1")
    d.add_paragraph("§4 过保维修责任。过保设备的故障维修由集团授权维修点执行；"
                    "零件费与现场工时费均由客户承担。")
    _table(d, [("附件版本", "v1"), ("过保维修执行方", "集团授权维修点"),
               ("过保零件费承担方", "客户"), ("过保现场工时费承担方", "客户")])
    docs["W-LW-v1"] = d

    # 3 保修附件 v2
    d = _doc("LW 区保修附件 W-LW-v2")
    d.add_paragraph("§2 过渡条款。签署日早于 2026-07-01 且生效日不晚于 2026-07-15 的合同，"
                    "继续适用保修附件 v1；其余合同适用本附件 v2。")
    _table(d, [("附件版本", "v2"), ("过渡签署日早于", "2026-07-01"), ("过渡生效日不晚于", "2026-07-15"),
               ("过渡适用版本", "v1")])
    d.add_paragraph("§4 过保维修责任。过保设备的故障维修由区域合作服务商执行；"
                    "零件费由客户承担，现场工时费由集团承担。")
    _table(d, [("过保维修执行方", "区域合作服务商"), ("过保零件费承担方", "客户"),
               ("过保现场工时费承担方", "集团")])
    docs["W-LW-v2"] = d

    # 4 补充协议 A1
    d = _doc("合同 C-240 补充协议 C-240-A1")
    d.add_paragraph("§1 本补充协议于 2026-08-01 签署，自 2026-08-15 起生效，属合同 C-240 的正式配套件。")
    d.add_paragraph("§3 局部覆盖。故障日在生效日及以后的过保 M2 模块零件，零件费由集团承担；"
                    "维修执行方与现场工时费继续按基准保修附件处理。")
    _table(d, [("所属合同", "C-240"), ("签署日", "2026-08-01"), ("故障日起", "2026-08-15"),
               ("覆盖模块", "M2"), ("覆盖费用项目", "零件费"), ("零件费承担方", "集团"),
               ("未覆盖事项", "执行方与现场工时费按基准")])
    docs["C-240-A1"] = d

    # 5 主合同
    d = _doc("设备服务主合同 C-240")
    d.add_paragraph("本合同约定集团向客户提供 MX72 设备的服务，适用地区 LW。")
    _table(d, [("合同号", "C-240"), ("签署日", "2026-06-25"), ("生效日", "2026-07-10"),
               ("适用地区", "LW"), ("设备型号", "MX72")])
    d.add_paragraph("§7 保修与维修责任按 LW 区保修附件的现行版本及其过渡条款确定，"
                    "并受本合同正式配套件的约束。")
    docs["C-240"] = d

    # 6 手册
    d = _doc("MX72 维修手册 P-MX72-r3")
    d.add_paragraph("§6 故障码处置。F17 表示 M2 模块失效，处置为更换 M2 模块并复测；"
                    "维修前先隔离设备并登记。")
    _table(d, [("F17", "M2", "更换 M2 模块并复测")], header=("故障码", "模块", "维修项"))
    docs["P-MX72-r3"] = d

    # 7 旧 FAQ（仅供参考）
    d = _doc("MX72 常见问题 FAQ-MX72-11")
    d.add_paragraph("问：MX72 设备过保后出现 F17 故障，零件费和现场工时费由谁承担？"
                    "答：过保维修的零件费和现场工时费一般都由客户承担。本条为旧版口径，仅供参考，"
                    "以合同及其配套件为准。")
    docs["FAQ-MX72-11"] = d

    # 8 登记册
    d = _doc("合同 C-240 配套件登记册 REG-C240")
    d.add_paragraph("本登记册记录合同 C-240 已完成核验的正式配套件。核验状态：completed。")
    _table(d, [("r.1", "W-LW-v1", "基准保修附件", "正式"),
               ("r.2", "W-LW-v2", "保修附件及过渡条款", "正式"),
               ("r.3", "C-240-A1", "补充协议", "正式")],
           header=("行号", "配套件", "类型", "状态"))
    docs["REG-C240"] = d

    # 9 草案
    d = _doc("合同 C-240 补充协议 A2（草案）C-240-A2-draft")
    d.add_paragraph("草案，尚未签署。拟议：过保 M2 模块的零件费与现场工时费均由集团承担。"
                    "本文件不具效力。")
    _table(d, [("所属合同", "C-240"), ("文件状态", "草案")])
    docs["C-240-A2-draft"] = d

    # 10 外区附件
    d = _doc("NE 区保修附件 W-NE-v2")
    d.add_paragraph("§4 NE 地区过保维修责任。过保设备的故障维修由集团授权维修点执行，"
                    "零件费与现场工时费均由集团承担。本附件仅适用于 NE 地区合同。")
    _table(d, [("附件版本", "v2"), ("适用地区", "NE")])
    docs["W-NE-v2"] = d

    result = {}
    for doc_id in ORDER:
        path = out_dir / f"{doc_id}.docx"
        docs[doc_id].save(path)
        meta = dict(META[doc_id])
        if meta["ingested_at"] is None:
            meta["ingested_at"] = int(inc.strftime("%Y%m%d"))
        result[doc_id] = {"path": str(path), "meta": meta}
    return result


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sources")
    for k, v in build(out).items():
        print(k, v["path"])
