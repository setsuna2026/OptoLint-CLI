"""只读遍历工程记录；保留内嵌文档上下文，未知记录由调用者计数。"""
import json
from pathlib import Path

SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}


def parse_record_line(line):
    line = line.strip().lstrip("\ufeff")
    if not line.endswith("|") or "||" not in line: return None
    parts = line[:-1].split("||")
    try: head = json.loads(parts[0])
    except (ValueError, RecursionError): return None
    if not isinstance(head, dict) or not isinstance(head.get("type"), str): return None
    if not head["type"]: return None
    if "id" not in head and head["type"] != "DOCHEAD": return None
    if "id" in head and type(head["id"]) not in (str, int): return None
    for i in range(1, len(parts)):
        try: payload = json.loads("||".join(parts[i:]))
        except (ValueError, RecursionError): continue
        if isinstance(payload, dict): return head, payload
    return None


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
                record = parse_record_line(line)
                if record is None: stats["bad_lines"] += 1; continue
                stats["records"] += 1
                head, payload = record
                if head["type"] == "DOCHEAD": document = payload
                yield head, payload, path.relative_to(root).as_posix(), document
