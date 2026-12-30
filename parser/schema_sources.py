"""只读遍历探针输入：工程目录、文本记录文件或 ZIP 容器（不解压到磁盘）。"""
from io import TextIOWrapper
from json import JSONDecodeError, JSONDecoder
from pathlib import Path
from zipfile import BadZipFile, ZipFile, is_zipfile
from parser.eprj3_loader import SOURCE_SUFFIXES

SUFFIXES = SOURCE_SUFFIXES | {".eprj3"}


def parse_probe_line(line):
    """逐个JSON解帧，保留三段帧的中间对象和字符串内的 ||；未知类型允许无id。"""
    rest, frames = line.strip(), []
    if not rest.endswith("|"): return None
    rest = rest[:-1].strip()
    try:
        while rest:
            value, end = JSONDecoder().raw_decode(rest)
            if not isinstance(value, dict): return None
            frames.append(value)
            rest = rest[end:].strip()
            if rest and not rest.startswith("||"): return None
            if rest:
                rest = rest[2:].lstrip()
                if not rest: return None
    except JSONDecodeError: return None
    if len(frames) < 2 or not isinstance(frames[0].get("type"), str) or not frames[0]["type"]: return None
    return frames[0], {**{f"frame_{i}": frame for i, frame in enumerate(frames[1:-1], 1)}, "payload": frames[-1]}


def _file_sources(path, name):
    if is_zipfile(path):
        try:
            with ZipFile(path) as archive:
                members = sorted((m for m in archive.infolist() if not m.is_dir()
                                  and Path(m.filename).suffix.lower() in SUFFIXES), key=lambda m: m.filename)
                if not members:
                    raise ValueError("ZIP工程中未找到.eprj3/.esch2/.epcb2/.epan2记录文件")
                for member in members:
                    with archive.open(member) as raw, TextIOWrapper(raw, encoding="utf-8-sig", errors="replace") as lines:
                        yield f"{name}!{member.filename}", lines
        except (BadZipFile, RuntimeError, NotImplementedError) as exc:
            raise ValueError(f"无法读取ZIP工程: {exc}") from exc
    else:
        with path.open(encoding="utf-8-sig", errors="replace") as lines:
            yield name, lines


def source_lines(path):
    root = Path(path)
    if root.is_dir():
        for item in sorted(root.rglob("*")):
            if item.is_file() and item.suffix.lower() in SUFFIXES:
                yield from _file_sources(item, item.relative_to(root).as_posix())
    else:
        yield from _file_sources(root, root.name)
