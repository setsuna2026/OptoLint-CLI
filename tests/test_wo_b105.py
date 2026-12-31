"""WO-B105:底层件(layerId=2)焊盘镜像约定 R(θ)(lx,-ly)。

实测依据(外部10板,第三方文件不入仓):5板13个底层件45脚中,21个判别脚
(Q4 CN3 pin2 θ=90°、R2 JP1/JP2 20脚 θ=180°)同网走线端点距
R(θ)(lx,-ly)预测≤0.04mil,无镜像公式差42.77-100.04mil。
本文件只用合成坐标锁约定,不含第三方工程数据。
"""
import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from parser.component_fields import merge  # noqa: E402
from parser.net_geom import extract_net_geometry  # noqa: E402
from parser.pad_fields import pin_xy  # noqa: E402

PADS = {"fp": {"1": (-100, 50), "2": (0, 58), "3": (100, 50), "4": (40, 0)}}


def _comp(layer, rotation):
    return {"x": 1000, "y": 2000, "rotation": rotation, "layerId": layer,
            "attrs": {"Footprint": "fp"}}


def test_bottom_mirror_180_and_90():
    # θ=180°:底层 R(180)(-100,-50)=(100,50);顶层 (100,-50)。
    assert pin_xy(PADS, _comp(2, 180), "1") == (1100, 2050)
    assert pin_xy(PADS, _comp(1, 180), "1") == (1100, 1950)
    # θ=90°:底层 R(90)(0,-58)=(58,0);顶层 (-58,0)。
    x, y = pin_xy(PADS, _comp(2, 90), "2")
    assert math.isclose(x, 1058) and math.isclose(y, 2000)
    x, y = pin_xy(PADS, _comp(1, 90), "2")
    assert math.isclose(x, 942) and math.isclose(y, 2000)


def test_bottom_mirror_non_cardinal_locks_convention():
    # θ=30° 区分 R(θ)(lx,-ly) 与 R(-θ)(lx,-ly)/R(-θ)(-lx,ly) 等候选。
    x, y = pin_xy(PADS, _comp(2, 30), "3")
    assert math.isclose(x, 1000 + 100 * math.cos(math.radians(30))
                        + 50 * math.sin(math.radians(30)))
    assert math.isclose(y, 2000 + 100 * math.sin(math.radians(30))
                        - 50 * math.cos(math.radians(30)))


def test_no_mirror_cases():
    # ly=0 时镜像前后同点(Q3/Q5/S1 电池座型);无 layerId/顶层不镜像。
    assert pin_xy(PADS, _comp(2, 180), "4") == pin_xy(PADS, _comp(1, 180), "4")
    comp = _comp(None, 0)
    assert pin_xy(PADS, comp, "1") == (900, 2050)
    del comp["layerId"]
    assert pin_xy(PADS, comp, "1") == (900, 2050)


def test_merge_layer_id_pcb_prefer():
    comps, stats = {}, {"bad_attrs": 0}
    merge(comps, "c1", {"x": 1, "y": 2}, "sch/P1.esch2", stats)
    merge(comps, "c1", {"x": 1000, "y": 2000, "angle": 180, "layerId": 2},
          "pcb/PCB1.epcb2", stats)
    assert comps["c1"]["layerId"] == 2 and comps["c1"]["rotation"] == 180
    # PCB 已定层后,原理图记录不覆盖。
    merge(comps, "c1", {"layerId": 1}, "sch/P1.esch2", stats)
    assert comps["c1"]["layerId"] == 2


def test_net_geom_bottom_pin_end_to_end(tmp_path):
    page = tmp_path / "pcb" / "PCB1.epcb2"
    page.parent.mkdir(parents=True)
    page.write_text(
        '{"type":"DOCHEAD","ticket":1}||{"docType":"FOOTPRINT","uuid":"fp"}|\n'
        '{"type":"PAD","ticket":2,"id":"p1"}||{"num":"1","centerX":-100,"centerY":50}|\n'
        '{"type":"DOCHEAD","ticket":3}||{"docType":"PCB","uuid":"board"}|\n'
        '{"type":"COMPONENT","ticket":4,"id":"c1"}||{"x":1000,"y":2000,'
        '"angle":180,"layerId":2,"attrs":{"Designator":"JP1","Footprint":"fp"}}|\n'
        '{"type":"PAD_NET","ticket":5,"id":"n1"}||{"componentId":"c1","pin":"1","netName":"SIG"}|\n',
        encoding="utf-8")
    (pin,) = extract_net_geometry(tmp_path)["pin_nets"]
    assert (pin["x"], pin["y"]) == (1100, 2050)
