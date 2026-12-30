"""net_geom 网络几何提取测试（合成样本，非真实工程）。"""
import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parser"))
from net_geom import extract_net_geometry  # noqa: E402
SAMPLE = ROOT / "samples" / "synth_tia"

def test_synth_pin_nets_and_traces():
    r = extract_net_geometry(SAMPLE)
    assert r["assumptions"]["unit_scale_mm"] == 0.0254  # PCB mil 假设
    assert len(r["pin_nets"]) == 5
    tia_in = {(p["refdes"], p["pin"]) for p in r["nets"]["TIA_IN"]["pins"]}
    assert tia_in == {("D1", "1"), ("U1", "2"), ("R1", "1")}
    tia_out = {(p["refdes"], p["pin"]) for p in r["nets"]["TIA_OUT"]["pins"]}
    assert tia_out == {("U1", "6"), ("R1", "2")}
    # TIA_IN: 200mil + 120mil; TIA_OUT: sqrt(100^2+120^2) mil
    assert math.isclose(r["nets"]["TIA_IN"]["trace_length_mm"], 320 * 0.0254)
    assert math.isclose(r["nets"]["TIA_OUT"]["trace_length_mm"],
                        math.hypot(100, 120) * 0.0254)
    assert len(r["nets"]["TIA_IN"]["segments"]) == 2
    assert r["stats"] == {"files": 1, "records": 21, "bad_lines": 1, "bad_part_id": 0,
                          "dropped_pad_net": 0, "skipped_records": {"DOCHEAD": 1, "COMPONENT": 3, "ATTR": 6}}

def test_synth_spacing_and_copper_placeholder():
    r = extract_net_geometry(SAMPLE)
    assert len(r["component_spacing"]) == 3  # U1/D1/R1 两两组合
    by_pair = {frozenset((s["a"], s["b"])): s["distance_mm"]
               for s in r["component_spacing"]}
    assert math.isclose(by_pair[frozenset(("U1", "D1"))], 200 * 0.0254)
    assert math.isclose(by_pair[frozenset(("U1", "R1"))],
                        math.hypot(100, 120) * 0.0254)
    assert r["component_spacing"][0]["distance_mm"] == min(by_pair.values())
    (copper,) = r["copper_regions"]
    assert copper["net"] == "GND" and copper["placeholder"] is True
    assert math.isclose(copper["area_mm2"], 400 * 400 * 0.0254 ** 2)

def test_aliases_scale_override_and_degenerate_poly(tmp_path):
    page = tmp_path / "pcb" / "b.epcb2"
    page.parent.mkdir(parents=True)
    page.write_text(
        '{"type":"COMPONENT","ticket":1,"id":"00000000000000a1"}'
        '||{"partId":"X.1","x":0,"y":0}|\n'
        '{"type":"ATTR","ticket":2,"id":"00000000000000a2"}'
        '||{"parentId":"00000000000000a1","key":"Designator","value":"U1"}|\n'
        '{"type":"PAD_NET","ticket":3,"id":"00000000000000a3"}'
        '||{"parentId":"00000000000000a1","pin":"3","net":"SIG"}|\n'
        '{"type":"LINE","ticket":4,"id":"00000000000000a4"}'
        '||{"name":"SIG","points":[[0,0],[3,4]]}|\n'
        '{"type":"POLY","ticket":5,"id":"00000000000000a5"}'
        '||{"name":"SIG","points":[[0,0],[1,1]]}|\n',
        encoding="utf-8")
    r = extract_net_geometry(tmp_path, unit_scale_mm=0.254)  # 原理图 10mil
    assert r["pin_nets"][0]["refdes"] == "U1"
    assert math.isclose(r["nets"]["SIG"]["trace_length_mm"], 5 * 0.254)
    assert r["copper_regions"][0]["area_mm2"] is None  # 点数不足不编面积
    empty = extract_net_geometry(tmp_path / "nope")
    assert empty["nets"] == {} and empty["component_spacing"] == []
def test_package_import_from_repo_root():  # parser.net_geom 包导入不裸依赖
    sys.path.insert(0, str(ROOT)); from parser.net_geom import extract_net_geometry as pkg_extract
    assert "TIA_IN" in pkg_extract(SAMPLE)["nets"]
