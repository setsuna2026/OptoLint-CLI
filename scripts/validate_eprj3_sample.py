#!/usr/bin/env python3
"""离线核验真实.eprj3样本目录(Gemini DEC-OPTO-03硬验收),输出REAL_SAMPLES_MANIFEST.json。

用法: python3 scripts/validate_eprj3_sample.py <样本目录>... [--manifest 路径]
每样本须: 根目录.eprj3为JSON且format=folder; sch/**/*.esch2与pcb/**/*.epcb2各≥1个,
每个≥5KB且inspect-schema records≥30; 全目录components>0、tracks≥3。全过exit0,否则1。
"""
import argparse, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parser.schema_probe import inspect_schema  # noqa: E402

MIN_BYTES, MIN_RECORDS, MIN_TRACKS = 5 * 1024, 30, 3


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _doc_info(root, pattern):
    return [{"path": p.relative_to(root).as_posix(), "bytes": p.stat().st_size,
             "records": inspect_schema(p)["stats"]["records"], "sha256": _sha256(p)}
            for p in sorted(root.glob(pattern)) if p.is_file()]


def validate(root):
    root, reasons = Path(root), []
    if not root.is_dir():
        return {"sample": str(root), "verdict": "FAIL", "reasons": ["样本目录不存在"]}
    shells = sorted(p for p in root.glob("*.eprj3") if p.is_file())
    fmt = None
    if shells:
        try:
            fmt = json.loads(shells[0].read_text(encoding="utf-8-sig")).get("format")
        except (OSError, ValueError, AttributeError):
            fmt = None
    if fmt != "folder":
        reasons.append("根目录.eprj3缺失或format!=folder")
    sch, pcb = _doc_info(root, "sch/**/*.esch2"), _doc_info(root, "pcb/**/*.epcb2")
    for label, docs in (("esch2", sch), ("epcb2", pcb)):
        if not docs:
            reasons.append(f"缺{label}文件")
        for doc in docs:
            if doc["bytes"] < MIN_BYTES:
                reasons.append(f"{doc['path']} <5KB({doc['bytes']}B)")
            if doc["records"] < MIN_RECORDS:
                reasons.append(f"{doc['path']} records<30({doc['records']})")
    types = inspect_schema(root)["record_types"]
    components = types.get("COMPONENT", 0)  # 真走线type=LINE,合成用TRACK,只数epcb2
    tracks = sum(inspect_schema(root / d["path"])["record_types"].get(k, 0) for d in pcb for k in ("LINE", "TRACK"))
    if components <= 0:
        reasons.append("components=0")
    if tracks < MIN_TRACKS:
        reasons.append(f"tracks<3({tracks})")
    return {"sample": str(root), "verdict": "FAIL" if reasons else "PASS", "reasons": reasons,
            "eprj3": [{"path": p.name, "bytes": p.stat().st_size, "sha256": _sha256(p)} for p in shells],
            "format": fmt, "esch2": sch, "epcb2": pcb, "components": components, "tracks": tracks}


def main(argv=None):
    ap = argparse.ArgumentParser(description="核验真实.eprj3样本并写manifest")
    ap.add_argument("samples", nargs="+", help="样本工程目录")
    ap.add_argument("--manifest", default="REAL_SAMPLES_MANIFEST.json", help="manifest输出路径")
    args = ap.parse_args(argv)
    results = [validate(s) for s in args.samples]
    manifest = {"ok": all(r["verdict"] == "PASS" for r in results), "samples": results}
    Path(args.manifest).write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
