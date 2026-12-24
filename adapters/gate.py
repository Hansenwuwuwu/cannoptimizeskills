"""Optional, read-only preflight for a normalized single-platform journal.

This module does not authenticate, submit, retry, schedule or access the network.
"""
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import sys


def require(cond, text):
    if not cond:
        raise ValueError(text)


def project(env):
    canonical, legacy = env.get("CANNJUDGE_REPO"), env.get("CANJUDGE_REPO")
    values = [v for v in (canonical, legacy) if v is not None]
    require(values and all(v.strip() and Path(v).is_absolute() for v in values),
            "请显式指定项目绝对路径 CANNJUDGE_REPO")
    roots = {Path(v).resolve() for v in values}
    require(len(roots) == 1 and next(iter(roots)).is_dir(), "项目配置冲突或目录不存在")
    return roots.pop()


def child(root, relative):
    """Resolve an existing or future local path. Never use to unpack archives."""
    root = root.resolve()
    path = root
    for part in relative.split("/"):
        require(re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", part)
                and not part.endswith("."), "不合法的项目相对路径")
        require(not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", part.split(".")[0]),
                "保留的设备名")
        path /= part
        require(not path.is_symlink() and path.resolve().is_relative_to(root), "路径越界或包含链接")
    return path.resolve()


def instant(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(t.utcoffset() is not None, "时间必须带 UTC 偏移")
    return t


def validate(row):
    for key in ("project", "problem", "account"):
        require(isinstance(row[key], str) and row[key].strip(), f"缺少 {key}")
    require(re.fullmatch("[0-9a-f]{64}", row["sha256"]), "需要完整 SHA256")


def evaluate(request, events):
    r = request
    validate(r)
    if r["authorized"] is not True:
        return "no_authorization"
    if r["observed_account"] != r["account"]:
        return "wrong_account"
    now, end = instant(r["now"]), instant(r["deadline"])
    day = date.fromisoformat(r["day"])
    zone = end.tzinfo
    if now >= end or now.astimezone(zone).date() != day or end.date() != day:
        return "expired"
    require(type(r["limit"]) is int and r["limit"] >= 0, "额度无效")
    gap = r["cooldown_seconds"]
    require(type(gap) is int and gap >= 0, "冷却时间无效")
    reserved = 0
    cooldown = False
    seen = set()
    require(isinstance(events, list), "需要事件列表")
    for e in events:
        validate(e)
        state = e["state"]
        require(state in ("accepted", "unknown", "rejected"), "未知受理状态")
        ts = instant(e["at"])
        require(ts <= now, "事件时间晚于检查时间")
        if state == "accepted":
            require(isinstance(e["id"], str) and e["id"].strip(), "缺少提交 ID")
            key = (e["account"], e["id"])
            require(key not in seen, "重复回执，请先合并")
            seen.add(key)
        same = all(r[k] == e[k] for k in ("project", "problem", "sha256"))
        if same and state == "accepted":
            return "already_accepted"
        if state == "unknown" and (same or r["account"] == e["account"]):
            return "reconcile"
        if r["account"] != e["account"]:
            continue
        if state == "accepted":
            reserved += int(ts.astimezone(zone).date() == day)
            cooldown |= now < ts + timedelta(seconds=gap)
        if "retry_at" in e:
            cooldown |= now < instant(e["retry_at"])
        elif state == "rejected" and same:
            return "check_rejection"
    if reserved >= r["limit"]:
        return "quota"
    return "cooldown" if cooldown else "eligible_for_review"


def unique(items):
    obj = dict(items)
    require(len(obj) == len(items), "重复 JSON 字段")
    return obj


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python adapters/gate.py normalized-ledger.json")
    try:
        data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        verdict = evaluate(**data)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        sys.exit(f"输入无效 {exc}")
    print(verdict)
    sys.exit(0 if verdict == "eligible_for_review" else 1)
