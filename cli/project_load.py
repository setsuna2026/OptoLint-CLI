"""WO-J54: CLI lint 工程加载。目录模式规范化为规则口径(元件pins回填+nets列表),
同目录 params.json 自动读并经 lint/params_guard 校验，--params 显式指定优先。"""
import json
from pathlib import Path
from lint.params_guard import load_params
from parser.eprj3_loader import SOURCE_SUFFIXES, load_components, parse_record_line
from parser.net_geom import extract_net_geometry


def _dir_project(p):
    project = load_components(p)
    geom = extract_net_geometry(p)
    by_id = {c["id"]: c for c in project["components"]}
    for pn in geom["pin_nets"]:  # PAD_NET 回填元件 pins:{pin:net}
        comp = by_id.get(pn["component_id"])
        if comp is not None and pn["pin"] is not None:
            comp.setdefault("pins", {})[pn["pin"]] = pn["net"]
    nets = {}
    for name, v in geom["nets"].items():
        nets[name] = {"name": name,
                      "pins": [{"refdes": q["refdes"], "pin": q["pin"]} for q in v["pins"]],
                      "length_mm": v["trace_length_mm"] or None,
                      "trace_length_mm": v["trace_length_mm"]}
    for f in sorted(p.rglob("*")):  # NET 记录声明的 length_mm 覆盖几何估算
        if f.suffix not in SOURCE_SUFFIXES or not f.is_file():
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            rec = parse_record_line(line)
            if rec and rec[0]["type"] == "NET" and isinstance(rec[1].get("length_mm"), (int, float)):
                name = rec[1].get("netName") or rec[1].get("name")
                nets.setdefault(name, {"name": name, "pins": []})["length_mm"] = rec[1]["length_mm"]
    project["nets"] = list(nets.values())
    return project


def load_project(path, params=None):
    p, src = Path(path), params
    if p.is_dir():
        project = _dir_project(p)
        auto = p / "params.json"
        src = params or (str(auto) if auto.exists() else None)
    else:
        project = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(project, (dict, list)):
            raise ValueError("project.json须为JSON对象或元件数组")
    if src:  # 坏参数结构化报错;未知键由 guard 剔除后用 cleaned
        checked = load_params(src)
        if not checked["ok"]:
            raise ValueError("params校验失败: " + "; ".join(e["message"] for e in checked["errors"]))
        if isinstance(project, list):
            project = {"components": project}
        project["params"] = checked["params"]
    return project
