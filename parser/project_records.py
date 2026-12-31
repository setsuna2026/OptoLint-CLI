"""只读遍历工程记录；保留内嵌文档上下文，未知记录由调用者计数。
空载荷 ``head|||`` 为已删除图元墓碑(WO-B100真板实测),计tombstone_records不计坏行。"""
import json
from pathlib import Path

SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}


def _valid_head(head):
    if not isinstance(head, dict) or not isinstance(head.get("type"), str): return False
    if not head["type"]: return False
    if "id" not in head and head["type"] != "DOCHEAD": return False
    if "id" in head and type(head["id"]) not in (str, int): return False
    return True


def parse_tombstone_line(line):
    """``{"type":..,"ticket":..,"id":..}|||`` 空载荷墓碑返回 head，否则 None。"""
    line = line.strip().lstrip("\ufeff")
    if not line.endswith("|||"): return None
    try: head = json.loads(line[:-3])
    except json.JSONDecodeError: return None
    if not _valid_head(head) or "id" not in head: return None
    if "ticket" in head and type(head["ticket"]) is not int: return None
    return head


def parse_record_line(line):
    """逐帧raw_decode(与inspect同口径):帧须dict且||分隔,三段帧取末帧;
    旧回退末段会误收无分隔拼接JSON并丢真载荷(WO-B100 Q3实测1行)。"""
    line = line.strip().lstrip("\ufeff")
    if not line.endswith("|"): return None
    rest, frames = line[:-1].strip(), []
    try:
        while rest:
            value, end = json.JSONDecoder().raw_decode(rest)
            if not isinstance(value, dict): return None
            frames.append(value)
            rest = rest[end:].strip()
            if rest and not rest.startswith("||"): return None
            if rest:
                rest = rest[2:].lstrip()
                if not rest: return None
    except json.JSONDecodeError: return None
    if len(frames) < 2 or not _valid_head(frames[0]): return None
    return frames[0], frames[-1]


def skip_record(stats, kind):
    counts = stats.setdefault("skipped_records", {})
    counts[kind] = counts.get(kind, 0) + 1


def iter_records(root, stats):
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in SOURCE_SUFFIXES or not path.is_file(): continue
        stats["files"] += 1
        document = {}
        with path.open(encoding="utf-8-sig", errors="replace") as lines:
            for line in lines:
                if not line.strip(): continue
                if parse_tombstone_line(line) is not None:
                    stats["tombstone_records"] = stats.get("tombstone_records", 0) + 1
                    continue
                record = parse_record_line(line)
                if record is None: stats["bad_lines"] += 1; continue
                stats["records"] += 1
                head, payload = record
                if head["type"] == "DOCHEAD": document = payload
                yield head, payload, path.relative_to(root).as_posix(), document
