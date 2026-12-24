"""Offline operator experiment tools. Inputs are normalized, explicit JSON records."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median


def require(cond, message):
    if not cond:
        raise ValueError(message)


def parse(text):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, f"重复字段 {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique)


def number(x, *, allow_zero=False):
    require(type(x) in (int, float) and math.isfinite(x)
            and (x >= 0 if allow_zero else x > 0), f"无效数值 {x!r}")
    return x


def label(s):
    require(isinstance(s, str) and s.strip(), "标识不能为空")
    return s


def digest(s):
    require(re.fullmatch("[0-9a-f]{64}", label(s)), "需要完整小写 SHA256")
    return s


def score(t, best, base):
    """Fixed-reference, capped logarithmic point projection."""
    require(number(base) > 1, "base 必须大于 1")
    if number(t) <= number(best):
        return 100.0
    return 100 / (1 + (math.log(t) - math.log(best)) / math.log(base))


def validate_spec(s):
    label(s["problem"])
    label(s["snapshot"])
    require(s["formula"] == "log_mean", "不支持的公式")
    require(s["failure"] in ("zero_total", "zero_point"), "需明确失败规则")
    require(s["missing_time"] in ("unknown", "zero_point"), "需明确缺失规则")
    best = s["best_us"]
    require(isinstance(best, dict) and type(s["count"]) is int
            and len(best) == s["count"] > 0, "计分点数量不一致")
    require(isinstance(s["target"], list) and len(set(s["target"])) == len(s["target"])
            and set(s["target"]) <= best.keys(), "目标点无效")
    for key, value in best.items():
        label(key)
        score(value, value, s["base"])


def evaluate(s, run):
    digest(run["sha256"])
    label(run["id"])
    require(run["problem"] == s["problem"] and run["points"].keys() == s["best_us"].keys(),
            "必须同题且包含全部计分点")
    passed = True
    scores = {}
    for key, best in s["best_us"].items():
        row = run["points"][key]
        status = row["status"]
        require(status in ("pass", "fail"), f"{key} 状态未知")
        if status == "fail":
            passed = False
            scores[key] = 0.0
        elif row.get("time_us") is None:
            require(s["missing_time"] == "zero_point", f"{key} 无耗时，不能推算完整总分")
            scores[key] = 0.0
        else:
            scores[key] = score(row["time_us"], best, s["base"])
    invalidated = not passed and s["failure"] == "zero_total"
    return scores, passed, invalidated


def compare(s, a, b):
    validate_spec(s)
    x, pa, za = evaluate(s, a)
    y, pb, zb = evaluate(s, b)
    n = s["count"]
    rows = {}
    for key, best in s["best_us"].items():
        ra, rb = a["points"][key], b["points"][key]
        rows[key] = dict(a=x[key], b=y[key], best_us=best, target=key in s["target"],
                         a_time=ra.get("time_us"), b_time=rb.get("time_us"),
                         a_status=ra["status"], b_status=rb["status"],
                         contribution=None if za or zb else (y[key] - x[key]) / n)
    parent = 0 if za else sum(x.values()) / n
    candidate = 0 if zb else sum(y.values()) / n
    target = None if za or zb else sum(rows[k]["contribution"] for k in s["target"])
    delta = candidate - parent
    return dict(problem=s["problem"], snapshot=s["snapshot"], count=n,
                a_id=a["id"], b_id=b["id"], a_sha256=a["sha256"], b_sha256=b["sha256"],
                parent=parent, candidate=candidate, delta=delta, all_pass=pa and pb,
                target_delta=target, control_delta=None if target is None else delta - target,
                points=rows)


def plan(s, parent, ideas):
    """Sensitivity analysis, not a leaderboard or a measurement."""
    validate_spec(s)
    require(ideas["problem"] == s["problem"] and ideas["parent_sha256"] == parent["sha256"],
            "计划与父版不匹配")
    require(evaluate(s, parent)[1] and all(p.get("time_us") is not None
            for p in parent["points"].values()), "请先修复或补全基线")
    result = []
    for idea in ideas["ideas"]:
        changed = idea["time_us"]
        require(changed and changed.keys() <= s["best_us"].keys(), "假设包含未知点或缺少预测")
        candidate = deepcopy(parent)
        for key, t in changed.items():
            candidate["points"][key]["time_us"] = number(t)
        comparison = compare(s, parent, candidate)
        confidence = number(idea["confidence"])
        require(confidence <= 1, "confidence 范围为 (0,1]")
        result.append(dict(name=label(idea["name"]), delta=comparison["delta"],
                           target_delta=comparison["target_delta"],
                           control_delta=comparison["control_delta"],
                           priority=comparison["delta"] * confidence / number(idea["cost"]),
                           assumed_time_us=changed))
    require(result, "缺少候选假设")
    return sorted(result, key=lambda row: row["priority"], reverse=True)


def profile(a, b):
    for key in ("problem", "case", "environment", "unit", "protocol"):
        require(label(a.get(key)) == b.get(key), f"{key} 不一致")
    require(a["unit"] == "us", "先统一为 us")
    for data in (a, b):
        digest(data["sha256"])
        require(isinstance(data["rows"], list) and data["rows"], "缺少样本")
    rows = a["rows"] + b["rows"]
    keyed = any("pair" in row for row in rows)
    if not keyed:
        require(len(a["rows"]) == len(b["rows"]), "无配对键时必须保留所有轮次和空位")

    def index(data):
        pairs = {}
        for i, row in enumerate(data["rows"]):
            key = row.get("pair") if keyed else i
            require(type(key) in (int, str) and str(key).strip() and key not in pairs,
                    "配对键缺失或重复")
            pairs[key] = row
        return pairs

    left, right = index(a), index(b)
    metrics = set().union(*(r.keys() for r in rows)) - {"pair"}
    require("dur" in metrics, "缺少 dur")
    result = {}
    for metric in sorted(metrics):
        def value(row):
            v = row.get(metric)
            return None if v is None else number(v, allow_zero=metric != "dur")
        series_a = {k: value(row) for k, row in left.items()}
        series_b = {k: value(row) for k, row in right.items()}
        ids = [k for k, v in series_a.items() if v is not None and series_b.get(k) is not None]
        diff = [series_b[k] - series_a[k] for k in ids]
        mid = median(diff) if ids else None
        result[metric] = dict(pairing="pair" if keyed else "index", pairs=len(ids),
                              dropped=len(left.keys() | right.keys()) - len(ids),
                              median_delta=mid, faster=sum(d < 0 for d in diff),
                              mad=median(abs(d - mid) for d in diff) if ids else None,
                              delta_by_pair=[(k, d) for k, d in zip(ids, diff)],
                              evidence="descriptive" if len(ids) >= 3 else "insufficient")
    return result


def traffic(logical_bytes, gb_s):
    return number(logical_bytes, allow_zero=True) / (number(gb_s) * 1000)


def workload(data):
    """Average per-request latency with explicit traffic weights."""
    require(data["metric"] == "mean_latency", "这里只能对平均延迟加权")
    for key in ("problem", "environment", "protocol"):
        label(data[key])
    for key in ("parent_sha256", "candidate_sha256"):
        digest(data[key])
    families = data["families"]
    total = number(sum(number(v["weight"], allow_zero=True) for v in families.values()))
    parent = candidate = 0.0
    rows, regressions = {}, []
    for name, row in families.items():
        w = row["weight"] / total
        a, b = number(row["parent_us"]), number(row["candidate_us"])
        parent += w * a
        candidate += w * b
        rows[label(name)] = dict(weight=w, saved_us=w * (a - b), change_pct=100 * (b / a - 1))
        if b > a:
            regressions.append(name)
    return dict(problem=data["problem"], parent_us=parent, candidate_us=candidate,
                saved_us=parent - candidate, rows=rows, regressions=regressions)


def review(data):
    label(data["problem"])
    streak = pending = 0
    for row in data["events"]:
        require(row["kind"] in ("M", "S", "P"), "优化类型应为 M/S/P")
        require(row["outcome"] in ("keep", "reject", "pending", "inconclusive"), "未知结论")
        if row["outcome"] == "pending":
            pending += 1
        elif row["outcome"] == "reject":
            streak += 1
        else:
            streak = 0
    return dict(problem=data["problem"], consecutive_negative=streak, pending=pending)


def fingerprint(root):
    """Hash sorted POSIX relative path, NUL, fixed-size raw file SHA256."""
    require(root.is_dir() and not root.is_symlink(), "需提供独立源码目录")
    h = hashlib.sha256()
    count = 0
    for item in sorted(root.rglob("*"), key=lambda f: f.relative_to(root).as_posix()):
        require(not item.is_symlink() and item.resolve().is_relative_to(root.resolve()),
                "源码目录不得包含链接或越界路径")
        if item.is_dir():
            continue
        require(item.is_file(), "只接受常规文件")
        name = item.relative_to(root).as_posix()
        h.update(name.encode("utf-8") + b"\0" + hashlib.sha256(item.read_bytes()).digest())
        count += 1
    require(count, "源码目录为空")
    return h.hexdigest()


def start(problem, source, out):
    require(re.fullmatch(r"[\w.-]+", problem), "算子名仅限字母、数字、点、横线及下划线")
    require(not out.resolve().is_relative_to(source.resolve()), "实验记录必须放在源码树外")
    sha = fingerprint(source)
    template = Path(__file__).resolve().parents[1] / "references/baseline.md"
    doc = template.read_text(encoding="utf-8").replace("{operator}", problem).replace("{sha256}", sha)
    with out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    return dict(record=str(out), source_sha256=sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    task = actions.add_parser("start", help="Create a baseline record without overwriting")
    task.add_argument("operator")
    task.add_argument("source", type=Path)
    task.add_argument("output", type=Path)
    task = actions.add_parser("traffic", help="Conditional transfer estimate, decimal GB/s")
    task.add_argument("logical_bytes", type=int)
    task.add_argument("gb_s", type=float)
    funcs = {"compare": (compare, ["score", "parent", "candidate"]),
             "plan": (plan, ["score", "parent", "ideas"]),
             "profile": (profile, ["prof_a", "prof_b"]), "review": (review, ["history"]),
             "workload": (workload, ["workload"])}
    for name, (_, keys) in funcs.items():
        task = actions.add_parser(name)
        for key in keys:
            task.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "start":
            result = start(args.operator, args.source, args.output)
        elif args.action == "traffic":
            result = {"conditional_us": traffic(args.logical_bytes, args.gb_s)}
        else:
            func, keys = funcs[args.action]
            data = [parse(getattr(args, k).read_text(encoding="utf-8-sig")) for k in keys]
            result = func(*data)
        print(json.dumps(result, indent=2, allow_nan=False, ensure_ascii=False))
    except (OSError, KeyError, AttributeError, ValueError, TypeError, OverflowError) as e:
        parser.error(f"输入无效或证据不足 {e}")


if __name__ == "__main__":
    main()
