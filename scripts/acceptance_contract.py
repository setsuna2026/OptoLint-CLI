#!/usr/bin/env python3
"""三公开真板验收契约(WO-A2/G04 P0):禁只看EXIT,逐项断言金标与非空对照。
用法: python3 scripts/acceptance_contract.py [样本根,默认/tmp/wo-c03];样本只解析不运行其代码。
任一项不符打印FAIL哪项并exit1,全过exit0。skip_geometry=geom skipped_records几何类计数,
须为0或与白名单逐类精确相等。白名单:POLY/FILL=库/拼板图元docType门控跳过,WIRE=原理图线无坐标点。"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parser.eprj3_loader import load_components  # noqa: E402
from parser.net_geom import extract_net_geometry  # noqa: E402

GEO = ("LINE", "WIRE", "POLY", "FILL", "POUR", "POURED")
BOARDS = [  # (板名, 相对路径, components金标, skip_geometry白名单精确计数)
    ("official", "official/example/eprj3-example", 12, {"POLY": 138, "FILL": 44, "WIRE": 23}),
    ("agentflow", "agentflow/examples/case1-555-typec-breath-led/board_eprj3", 10,
     {"POLY": 71, "FILL": 16, "WIRE": 26}),
    ("audit", "audit/examples/case1_esp32_usbc_4layer", 16, {"WIRE": 13}),
]


def check(base, name, rel, golden, allow):
    root, fails = base / rel, []
    if not root.is_dir():
        return {"board": name, "root": str(root)}, [f"{name}: 样本缺失 {root}"]
    loaded, geom = load_components(root), extract_net_geometry(root)
    comps, bom = loaded["components"], [(c["refdes"], c["model"]) for c in loaded["components"]]
    refs = {r for r, _ in bom}
    skip = {k: v for k, v in geom["stats"]["skipped_records"].items() if k in GEO and v}
    row = {"board": name, "root": str(root), "components": len(comps), "golden": golden,
           "bom": [list(x) for x in bom], "pin_nets": len(geom["pin_nets"]),
           "nets": sorted(geom["nets"]), "copper_regions": len(geom["copper_regions"]),
           "skip_geometry": skip, "skip_geometry_sum": sum(skip.values()), "whitelist": allow,
           "load_skipped_records": loaded["stats"]["skipped_records"],
           "geom_skipped_records": geom["stats"]["skipped_records"]}

    def need(cond, item):
        if not cond:
            fails.append(f"{name}: {item}")
    need(len(comps) == golden, f"components={len(comps)}≠金标{golden}")
    need(skip == allow, f"skip_geometry={skip}≠白名单{allow}")
    need(bool(geom["pin_nets"]), "pin_nets为空")
    need(all(p["refdes"] in refs and p.get("net") for p in geom["pin_nets"]),
         "pin_nets有位号不在物料表或无网络")
    need(bool(geom["copper_regions"]) and all(c["points"] for c in geom["copper_regions"]),
         "copper_regions为空或有区域无轮廓点")
    need(bool(geom["nets"]), "nets为空")
    need(bool(bom) and all(r and m for r, m in bom) and len(refs) == len(bom),
         "物料对照为空/缺model/位号重复")
    return row, fails


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    base = Path(argv[0]) if argv else Path("/tmp/wo-c03")
    rows, fails = [], []
    for spec in BOARDS:
        row, bad = check(base, *spec)
        rows, fails = rows + [row], fails + bad
    print(json.dumps({"ok": not fails, "boards": rows, "fails": fails},
                     ensure_ascii=False, indent=1))
    for fail in fails:
        print("FAIL", fail)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
