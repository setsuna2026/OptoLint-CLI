"""WO-L13 FP门控:普通板无恒流/LED签核证据不报;DECOUPLE只认IC电源脚+PCB坐标+refdes去重。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_cs_resistor import check as cs_check  # noqa: E402
from rules.r_decouple import check as decouple_check  # noqa: E402
from rules.r_led_current import check as led_check  # noqa: E402


def test_cs_no_evidence_no_alert_but_params_still_alert():
    comps = [{"refdes": "U1", "model": "ESP32"}, {"refdes": "R1", "value_ohm": 10}]
    assert cs_check(comps, {}, {}) == []
    assert cs_check(comps, {}, {"target_current_a": 0.35})[0]["code"] == "CS_RESISTOR_NOT_FOUND"
    driver = [{"refdes": "U1", "model": "LED driver"}]
    assert cs_check(driver, {}, {})[0]["code"] == "CS_RESISTOR_NOT_FOUND"


def test_led_connector_and_no_params_no_alert():
    comps = [{"refdes": "J2", "model": "OLED connector"}, {"refdes": "LED1", "model": "LED-RED"}]
    assert led_check(comps, {"GND": ["J2", "LED1"]}, {}) == []
    alerts = led_check(comps, {}, {"supply_voltage_v": 5.0})
    assert [(a["code"], a["refdes"]) for a in alerts] == [("LED_PARAMS_MISSING", "LED1")]


def test_decouple_ic_only_pcb_only_dedup():
    comps = [{"refdes": "U1", "x": 0, "y": 0, "source_file": "pcb/a.epcb2"},
             {"refdes": "R9", "x": 100, "y": 0, "source_file": "pcb/a.epcb2"},
             {"refdes": "C1", "x": 2, "y": 0, "source_file": "pcb/a.epcb2"},
             {"refdes": "C1", "x": 90, "y": 0, "source_file": "sch/a.esch2"},
             {"refdes": "C2", "x": 90, "y": 0, "source_file": "sch/a.esch2"}]
    nets = {"3V3": [{"refdes": r} for r in ("U1", "R9", "C1", "C2")]}
    assert decouple_check(comps, nets, {}) == []  # C1近U1;C2只有原理图坐标不判;R9不算电源脚
    far = [dict(c, x=30) if c["refdes"] == "C1" and c["source_file"].endswith(".epcb2") else c
           for c in comps]
    alerts = decouple_check(far, nets, {})
    assert [(a["code"], a["refdes"]) for a in alerts] == [("DECOUPLE_FAR", "C1")]
    assert "U1(3V3)" in alerts[0]["message"]
