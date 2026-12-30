"""加载目录或 JSON，外部参数先校验，再由统一适配器整理工程。"""
import json
from pathlib import Path
from lint.normalize import normalize_project, unit_scale_mm
from lint.params_guard import load_params
from parser.eprj3_loader import SOURCE_SUFFIXES, load_components, parse_record_line
from parser.net_geom import extract_net_geometry


def _dir_project(p, params):
    project = load_components(p)
    # 解析器用原始点计算毫米长度，坐标本身留给适配器转换。
    if "coord_unit" in params:
        geom = extract_net_geometry(p, unit_scale_mm(params))
    else:
        geom = extract_net_geometry(p)
        project["assumptions"] = geom["assumptions"]
    nets = geom["nets"]
    # WO-B60:铺铜回填同名网 pour 标志,guard 铺铜子检经 eprj3 路径可达;
    # 只标已存在的网(不造 POUR1 类新网),POLY 板框不算铺铜。异名网(如 GND)
    # 铺铜压在高阻节点下方的几何重叠未判,挖空靠 params pour_keepout_nets 签核。
    for region in geom["copper_regions"]:
        if region.get("kind") in ("POUR", "POURED", "FILL") and region.get("net") in nets:
            nets[region["net"]]["pour"] = True
    for f in sorted(p.rglob("*")):  # NET 记录声明的 length_mm 覆盖几何估算
        if f.suffix not in SOURCE_SUFFIXES or not f.is_file():
            continue
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            rec = parse_record_line(line)
            if rec and rec[0]["type"] == "NET" and isinstance(rec[1].get("length_mm"), (int, float)):
                name = rec[1].get("netName") or rec[1].get("name")
                nets.setdefault(name, {})["length_mm"] = rec[1]["length_mm"]
    project.setdefault("stats", {})["dropped_pad_net"] = geom["stats"].get("dropped_pad_net", 0)
    project["nets"] = nets
    return project


def load_project(path, params=None):
    p, src = Path(path), params
    if not src and p.is_dir() and (p / "params.json").is_file():
        src = p / "params.json"
    cleaned = {}
    if src:
        checked = load_params(src)
        if not checked["ok"]:
            raise ValueError("params校验失败: " + "; ".join(e["message"] for e in checked["errors"]))
        cleaned = checked["params"]
    if p.is_dir():
        project = _dir_project(p, cleaned)
    else:
        project = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(project, list):
            project = {"components": project}
        if not isinstance(project, dict):
            raise ValueError("project.json须为JSON对象或元件数组")
    if src:
        project["params"] = cleaned
    return normalize_project(project)
