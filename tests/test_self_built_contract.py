"""WO-B42 自建双板契约增补（B40 选项 B）：samples/real_eprj3 双板 [REAL_ENGINE_SELF_BUILT]
独立金标真跑，不替换 test_acceptance_contract 三真板 skip，不算第三方盲测（HG1 不关）。
金标来源：ops/ev/WO-B40.json 实测值，本单实跑复核一致后冻结；样本在仓内，缺失即 FAIL 不 skip。
opto 空 net 针脚 U1 pin1/8/5：显式白名单精确相等，NC 嫌疑【缺口】待 Codex 查（B40 选项 C），
不得静默放宽——新增空 net 或白名单针脚被修好都会使本测试 FAIL，须显式改白名单并留据。"""
from pathlib import Path
import pytest
from parser.eprj3_loader import load_components
from parser.net_geom import extract_net_geometry

ROOT = Path(__file__).resolve().parents[1]
GEO = ("LINE", "WIRE", "POLY", "FILL", "POUR", "POURED")
# 空 net 针脚白名单（精确集合）：仅 opto U1(OPA380AIDR) pin1/8/5，NC 嫌疑【缺口】待 Codex 查
EMPTY_NET_WHITELIST = {"opto_tia_demo": {("U1", "1"), ("U1", "8"), ("U1", "5")},
                       "normal_ldo_demo": set()}
GOLDEN = {
    "opto_tia_demo": {"components": 11, "pin_nets": 32, "copper_regions": 1,
                      "bom": [("C1", "GRM1885C1H100JA01D"), ("C2", "GRM188F51E104ZA01D"),
                              ("D1", "BPW34"), ("D2", "贴片LED_C9900008255"),
                              ("J1", "DS1023-1*4S21"), ("R1", "0603WAF1003T5E"),
                              ("R2", "CH0603-330RJFW"), ("R3", "0603WAF1001T5E"),
                              ("R4", "CRCW060310K0FKTA"), ("U1", "OPA380AIDR"),
                              ("U2", "PC817C")],
                      "nets": ["?", "GND", "GND_ISO", "ISO_OUT", "LED_A", "OPTO_ANODE",
                               "PD_IN_N", "TIA_OUT", "VCC_3V3", "VCC_ISO"],
                      "skip_geometry": {"POLY": 208, "FILL": 96, "WIRE": 21}},
    "normal_ldo_demo": {"components": 6, "pin_nets": 15, "copper_regions": 1,
                        "bom": [("C1", "AM05BS106K100NT"), ("C2", "AM05BS106K100NT"),
                                ("C3", "GRM188F51E104ZA01D"), ("J1", "DS1021-1*3SF11-B"),
                                ("R1", "CRCW060310K0FKTA"), ("U1", "AMS1117-3.3")],
                        "nets": ["?", "GND", "VIN_5V", "VOUT_3V3"],
                        "skip_geometry": {"POLY": 102, "FILL": 52, "WIRE": 3}},
}


@pytest.mark.parametrize("name", sorted(GOLDEN))
def test_self_built_board_contract(name):
    root = ROOT / "samples/real_eprj3" / name
    assert root.is_dir(), f"自建样本缺失（仓内样本不得 skip）: {root}"
    g = GOLDEN[name]
    loaded, geom = load_components(root), extract_net_geometry(root)
    bom = [(c["refdes"], c["model"]) for c in loaded["components"]]
    assert bom == g["bom"] and len(bom) == g["components"]
    assert len({r for r, _ in bom}) == len(bom) and all(r and m for r, m in bom)
    refs = {r for r, _ in bom}
    assert len(geom["pin_nets"]) == g["pin_nets"]
    empty = {(p["refdes"], str(p["pin"])) for p in geom["pin_nets"] if not p.get("net")}
    assert empty == EMPTY_NET_WHITELIST[name], f"空 net 针脚={sorted(empty)}≠白名单"
    assert all(p["refdes"] in refs for p in geom["pin_nets"])
    assert all(p.get("net") for p in geom["pin_nets"]
               if (p["refdes"], str(p["pin"])) not in EMPTY_NET_WHITELIST[name])
    assert len(geom["copper_regions"]) == g["copper_regions"]
    assert all(c["points"] for c in geom["copper_regions"])
    assert sorted(geom["nets"]) == g["nets"]
    skip = {k: v for k, v in geom["stats"]["skipped_records"].items() if k in GEO and v}
    assert skip == g["skip_geometry"]
