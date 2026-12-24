"""Find possible writes to by-value planning parameters, without compiling C++."""
import argparse
import json
from pathlib import Path
import re
import sys


# Keep positions stable so the report points at the original source lines.
IGNORED = re.compile(r"""//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", re.S)
ENTRY = re.compile(
    r"\b__global__\s+(?:__\w+__\s+)*void\s+(\w+)\s*\(([^(){}]*)\)\s*\{"
)
MEMBER = r"(?:\s*\.\s*\w+|\s*\[[^\[\];{}]*\])"
ASSIGN = r"(?:=(?!=)|(?:<<|>>|[+\-*/%&|^])=|\+\+|--)"


def body_end(source, begin):
    depth = 1
    for token in re.finditer(r"[{}]", source[begin:]):
        depth += 1 if token[0] == "{" else -1
        if depth == 0:
            return begin + token.start()
    raise ValueError("unclosed kernel body")


def audit(source, type_name="Plan"):
    """Report direct writes in simple global entries. No alias analysis."""
    if not re.fullmatch(r"[A-Za-z_]\w*", type_name):
        raise ValueError("use the unqualified type name")
    clean = IGNORED.sub(lambda m: " " * len(m[0]), source)
    param = re.compile(
        rf"\s*(?:const\s+)?(?:\w+::)*{re.escape(type_name)}\s+(?:const\s+)?(\w+)\s*"
    )
    entries, findings = [], []
    for entry in ENTRY.finditer(clean):
        names = [m[1] for arg in entry[2].split(",") if (m := param.fullmatch(arg))]
        entries.append({"name": entry[1], "parameters": names})
        if not names:
            continue
        body = clean[entry.end():body_end(clean, entry.end())]
        for name in names:
            target = rf"\b{re.escape(name)}\b{MEMBER}*"
            writes = rf"{target}\s*{ASSIGN}|(?:\+\+|--)\s*{target}"
            for match in re.finditer(writes, body):
                if body[:match.start()].rstrip().endswith((".", "->", "::")):
                    continue
                line = source.count("\n", 0, entry.end() + match.start()) + 1
                findings.append({"entry": entry[1], "parameter": name, "line": line})
    if not any(row["parameters"] for row in entries):
        raise ValueError("no supported global entry with a matching by-value parameter")
    return {"entries": entries, "findings": findings, "scope": "direct writes only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--type", default="Plan", help="unqualified by-value type name")
    args = parser.parse_args()
    try:
        result = audit(args.source.read_text(encoding="utf-8"), args.type)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(bool(result["findings"]))


if __name__ == "__main__":
    sys.exit(main())
