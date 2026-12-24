"""Compare named numeric outputs in two local NumPy .npz files. Reference first."""
import argparse
import json
import math
from pathlib import Path
import sys
from zipfile import BadZipFile

try:
    import numpy as np
except ImportError:
    np = None


def float_matches(ref, got, atol, rtol, equal_nan, equal_inf):
    # Compare only finite components. An overflowing subtraction must not
    # silently satisfy inf <= inf when checking very large values.
    finite = np.isfinite(ref) & np.isfinite(got)
    expected = ref[finite].astype(np.float64)
    actual = got[finite].astype(np.float64)
    result = np.zeros(ref.shape, dtype=bool)
    with np.errstate(over="raise", invalid="raise"):
        result[finite] = np.abs(actual - expected) <= atol + rtol * np.abs(expected)
    if equal_nan:
        result |= np.isnan(ref) & np.isnan(got)
    if equal_inf:
        result |= np.isinf(ref) & (ref == got)
    return result


def compare_array(ref, got, *, atol=0.0, rtol=0.0, equal_nan=False, equal_inf=False):
    if not all(math.isfinite(t) and t >= 0 for t in (atol, rtol)):
        raise ValueError("atol and rtol must be finite and nonnegative")
    if ref.shape != got.shape or ref.dtype != got.dtype:
        return dict(match=False, reason="shape_or_dtype",
                    reference=[ref.shape, str(ref.dtype)], actual=[got.shape, str(got.dtype)])
    kind = ref.dtype.kind
    if kind in "biu":
        matches = np.equal(ref, got)
    elif kind in "fc" and ref.real.dtype.itemsize <= 8:
        policy = (atol, rtol, equal_nan, equal_inf)
        matches = float_matches(ref.real, got.real, *policy)
        if kind == "c":
            matches &= float_matches(ref.imag, got.imag, *policy)
    else:
        raise ValueError(f"unsupported dtype {ref.dtype}")
    failures = ref.size - int(np.count_nonzero(matches))
    first = None
    if failures:
        first = [int(i) for i in np.unravel_index(np.argmin(matches), ref.shape)]
    return dict(match=not failures, elements=ref.size, mismatches=failures, first_index=first)


def compare_files(reference, actual, **policy):
    if np is None:
        raise ValueError("NumPy is required for this optional checker")
    for path in (reference, actual):
        if Path(path).suffix.lower() != ".npz":
            raise ValueError("expected a named .npz archive")
    with np.load(reference, allow_pickle=False) as ref, np.load(actual, allow_pickle=False) as got:
        for data in (ref, got):
            if not data.files or len(set(data.files)) != len(data.files):
                raise ValueError("empty archive or duplicate output name")
        missing = sorted(set(ref.files) - set(got.files))
        extra = sorted(set(got.files) - set(ref.files))
        outputs = {name: compare_array(ref[name], got[name], **policy)
                   for name in ref.files if name not in missing}
    match = not (missing or extra) and all(row["match"] for row in outputs.values())
    return dict(match=match, missing=missing, extra=extra, outputs=outputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("actual", type=Path)
    parser.add_argument("--atol", type=float, default=0.0)
    parser.add_argument("--rtol", type=float, default=0.0)
    parser.add_argument("--equal-nan", action="store_true", help="allow NaNs at matching positions")
    parser.add_argument("--equal-inf", action="store_true", help="allow matching signed infinities")
    args = parser.parse_args()
    try:
        result = compare_files(**vars(args))
    except (OSError, ValueError, EOFError, TypeError, AttributeError, BadZipFile,
            FloatingPointError, KeyError) as exc:
        print(f"comparison unavailable: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(not result["match"])


if __name__ == "__main__":
    sys.exit(main())
