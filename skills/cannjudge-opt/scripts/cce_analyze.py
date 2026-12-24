"""Compare recognized patterns in .cce text, not dynamic instruction counts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re


CATEGORIES = [
    ("pipe_barrier", "barrier"),
    ("copy_gm_to_ubuf", "dma_read"),
    ("copy_ubuf_to_gm", "dma_write"),
    ("vgather", "vec_gather"),
    ("vconv", "vec_conv"),
    ("vadd", "vec_add"), ("vsub", "vec_add"), ("vmul", "vec_mul"), ("vmuls", "vec_mul"),
    ("vmax", "vec_minmax"), ("vmin", "vec_minmax"),
    ("vrelu", "vec_other"), ("vabs", "vec_other"), ("vsqrt", "vec_other"),
    ("vcmp", "vec_cmp"), ("vsel", "vec_sel"), ("vnot", "vec_other"), ("vand", "vec_other"),
    ("vdup", "vec_other"), ("vmov", "vec_other"),
    ("wait_flag", "event"),
    ("set_flag", "event"),
    ("set_", "config"),          # set_ffts_base_addr / set_atomic_none / set_vector_mask ...
]

DMARE = re.compile(
    r"copy_(gm_to_ubuf|ubuf_to_gm)_align_b32\([^,]+,[^,]+,\s*\(uint8_t\)\d+,\s*"
    r"\(uint16_t\)(\d+),\s*\(uint32_t\)(\d+)")


def classify(name: str) -> str:
    for prefix, cat in CATEGORIES:
        if name.startswith(prefix):
            return cat
    return "other"


def barrier_kind(line: str) -> str:
    if "PIPE_ALL" in line:
        return "PIPE_ALL"
    if re.search(r"\bPIPE_V\b", line):
        return "PIPE_V"
    return "?"



def analyze(path):
    paths = sorted(path.glob("*.cce")) if path.is_dir() else [path]
    if not paths:
        raise ValueError("目录中没有 .cce 文件")
    result = {}
    for item in paths:
        counts = Counter()
        descriptors = []
        for raw in item.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            m = re.match(r"([a-z_][a-z0-9_]*)\s*(?:\(|PIPE_)", line)
            if not m:
                continue
            group = classify(m[1])
            counts[group] += 1
            if group == "barrier":
                counts[barrier_kind(line)] += 1
            if group in ("dma_read", "dma_write"):
                dma = DMARE.search(line)
                descriptors.append([group, int(dma[2]), int(dma[3])] if dma else [group, None, None])
        result[item.name if path.is_dir() else "file"] = {
            "patterns": dict(counts), "dma_kind_count_len": descriptors}
    if not any(s["patterns"] for s in result.values()):
        raise ValueError("未识别到可分析的文本模式")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        a = analyze(args.a)
        b = analyze(args.b) if args.b else None
    except (OSError, ValueError) as e:
        parser.error(str(e))
    print(json.dumps({"a": a, "b": b}, indent=2, sort_keys=True))
    return int(b is not None and a != b)


if __name__ == "__main__":
    raise SystemExit(main())
