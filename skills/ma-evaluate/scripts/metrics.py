"""Summarize a frozen batch of unique started tasks at an explicit cutoff."""
from argparse import ArgumentParser
from datetime import datetime
import json
from math import isfinite
from pathlib import Path


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("expected ISO timestamp")
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("timezone required")
    return moment


def ratio(numerator, denominator):
    return {"n": numerator, "d": denominator,
            "ratio": numerator / denominator if denominator else None}


def summarize(data):
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise ValueError("expected an object with tasks")
    cutoff = timestamp(data.get("cutoff"))
    window = timestamp(data.get("window_start"))
    if window >= cutoff:
        raise ValueError("window_start must precede cutoff")
    seen = set()
    due = ontime = accepted = reviewed = first_pass = helped = unknown = 0
    measures = {key: [] for key in ("tokens", "fee", "human_minutes")}
    for task in data["tasks"]:
        if not isinstance(task, dict):
            raise ValueError("expected a task object")
        tid = task.get("id")
        if not isinstance(tid, str) or not tid.strip() or tid in seen:
            raise ValueError("missing or duplicate task identifier")
        seen.add(tid)
        start = timestamp(task.get("started"))
        deadline = timestamp(task.get("due"))
        if start > cutoff or deadline < start:
            raise ValueError(f"{tid}: invalid start or due time")
        decisions = task.get("reviews")
        if not isinstance(decisions, list):
            raise ValueError(f"{tid}: reviews must be a list")
        previous_time = start
        passed = None
        for index, decision in enumerate(decisions):
            if not isinstance(decision, dict):
                raise ValueError(f"{tid}: invalid review")
            moment = timestamp(decision.get("at"))
            result = decision.get("verdict")
            if not previous_time <= moment <= cutoff or result not in (
                "verified", "partial", "failed", "blocked", "unverified"
            ):
                raise ValueError(f"{tid}: invalid review time or verdict")
            if index == 0:
                reviewed += 1
                first_pass += result == "verified"
            if result == "verified":
                if passed is None:
                    passed = moment
            else:
                passed = None
            previous_time = moment
        if window <= deadline <= cutoff:
            due += 1
            ontime += passed is not None and passed <= deadline
        accepted += passed is not None
        intervention = task.get("intervention")
        if intervention is None:
            unknown += 1
        elif type(intervention) is bool:
            helped += intervention
        else:
            raise ValueError(f"{tid}: invalid intervention")
        for key, values in measures.items():
            value = task.get(key)
            if value is None:
                continue
            if type(value) not in (float, int) or not isfinite(value) or value < 0:
                raise ValueError(f"{tid}: invalid {key}")
            values.append(value)
    n = len(seen)
    costs = {}
    for key, values in measures.items():
        total = sum(values)
        costs[key] = {"known_total": total, "known_tasks": len(values), "missing": n-len(values),
                      "per_accepted": total / accepted if accepted and len(values) == n else None}
    return {"started": n, "accepted": accepted, "on_time": ratio(ontime, due),
            "first_pass": ratio(first_pass, reviewed), "awaiting_first_review": n-reviewed,
            "intervention": {"confirmed": helped, "unknown": unknown, "started": n,
                             "ratio": helped/n if n and not unknown else None},
            "costs": costs}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("cohort", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.cohort.read_text(encoding="utf-8"))
        print(json.dumps(summarize(data), indent=2))
    except (ValueError, OSError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
