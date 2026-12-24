"""Compare raw files or the .text of two single-image .aicore_binary objects."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile


def extract_text(objcopy, src):
    # Keep both llvm-objcopy's output and the section dump in a private directory.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        current = src.resolve()
        for i, section in enumerate((".aicore_binary", ".text")):
            out = path / f"section{i}"
            cmd = [objcopy, "--dump-section", f"{section}={out}", str(current), str(path / f"copy{i}")]
            r = subprocess.run(cmd, capture_output=True, timeout=60)
            if r.returncode or not out.is_file() or not out.stat().st_size:
                raise ValueError(f"{src.name} 无法提取 {section}，请核对工具、格式和镜像数量")
            current = out
        return current.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--objcopy", help="Path to trusted llvm-objcopy")
    args = parser.parse_args()
    files = [args.a, args.b]
    objects = [p.suffix.lower() == ".o" for p in files]
    if any(objects) != all(objects):
        parser.error("请比较同类型产物")
    try:
        if all(objects):
            objcopy = args.objcopy or shutil.which("llvm-objcopy")
            if not objcopy:
                parser.error("需要指定 --objcopy")
            a, b = [extract_text(objcopy, f) for f in files]
            scope = ".text"
        else:
            a, b = [p.read_bytes() for p in files]
            scope = "raw"
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))
    for tag, data in zip(("A", "B"), (a, b)):
        print(tag, scope, len(data), hashlib.sha256(data).hexdigest())
    print("equal" if a == b else "different")
    return int(a != b)


if __name__ == "__main__":
    raise SystemExit(main())
