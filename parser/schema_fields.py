"""探针对照词表：仅描述仓库已有解析器/合成输入，不是完整或真实样本验证过的格式规范。

未知字段按键出现次数统计（含嵌套键），数组路径用 [] 合并；未知类型的载荷键也算未知。
属性键来自 attrs 对象或 ATTR.key，未知属性另计，不混入载荷字段差异。
"""
from parser.eprj3_loader import MODEL_KEYS, REFDES_KEYS

HEADER_FIELDS = {"type", "id", "ticket"}
NET_NAMES = {"netName", "net", "padNet"}
NET_RECORD_TYPES = {"NET", "PAD_NET", "LINE", "WIRE", "POLY", "FILL", "POUR", "POURED"}
NET_FIELDS = NET_NAMES | {"componentId", "parentId", "component_id", "pinNumber", "pin", "pinName",
                          "padNumber", "pad", "padNum", "padLen", "propagationDelay", "length_mm"}
POINT_FIELDS = {"points", "polygon", "vertices", "path"}
COORD_FIELDS = {"x", "y", "x_mm", "y_mm", "x1", "y1", "x2", "y2", "startX", "startY", "endX", "endY"}
GEOMETRY_FIELDS = NET_NAMES | POINT_FIELDS | COORD_FIELDS | {"layerId", "name"}
PAYLOAD_FIELDS = {
    "DOCHEAD": {"docType", "name"},
    "COMPONENT": {"partId", "x", "y", "rotation", "layerId", "attrs"},
    "ATTR": {"parentId", "key", "value"},
    "PAD_NET": NET_FIELDS | {"name"},
    "NET": NET_NAMES | {"name", "length_mm"},
    **{kind: GEOMETRY_FIELDS for kind in ("LINE", "WIRE", "POLY", "FILL", "POUR", "POURED")},
}
ATTRIBUTE_KEYS = set(REFDES_KEYS + MODEL_KEYS) | {
    "DeviceName", "Devices", "SymbolName", "Symbols", "FootprintName", "Footprints",
    "Vf", "If_max", "Power", "Package", "Side", "NET",
}


def bump(counts, key):
    counts[key] = counts.get(key, 0) + 1


def fields(value):
    """迭代所有对象键，避免未知嵌套结构造成递归崩溃。"""
    pending = [("", value)]
    while pending:
        prefix, node = pending.pop()
        if isinstance(node, dict):
            for key, child in node.items():
                path = f"{prefix}.{key}" if prefix else key
                yield path, key, child
                pending.append((path, child))
        elif isinstance(node, list):
            pending.extend((prefix + "[]", child) for child in node)
