"""Inspect a local project snapshot. This tool does not start or approve work."""
import argparse
import json
import sys
from graphlib import TopologicalSorter, CycleError
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def strings(values, field, required=False):
    require(isinstance(values, list) and all(nonempty(item) for item in values),
            f"{field} must contain nonempty strings")
    require(not required or values, f"missing {field}")
    require(len(set(values)) == len(values), f"duplicate item in {field}")
    return set(values)


def index_tasks(board):
    require(isinstance(board, dict) and nonempty(board.get("goal")), "missing goal")
    slots = board.get("free_slots")
    require(type(slots) is int and slots >= 0, "free_slots must be a nonnegative integer")
    require(isinstance(board.get("tasks"), list) and board["tasks"], "missing tasks")
    tasks = {}
    for t in board["tasks"]:
        require(isinstance(t, dict), "expected task object")
        for key in ("id", "owner", "contract_revision", "phase", "next"):
            require(nonempty(t.get(key)), f"missing task {key}")
        tid = t["id"]
        require(tid not in tasks, f"duplicate task {tid}")
        require(t["phase"] in {"queued","running","submitted","stopped","blocked"},
                f"{tid}: unknown phase")
        require(type(t.get("independent", False)) is bool, f"{tid}: independent must be boolean")
        require(nonempty(t.get("verifier")), f"{tid}: missing designated verifier")
        if t["phase"] in {"running","submitted"}:
            require(nonempty(t.get("run_id")), f"{tid}: missing run_id")
        if t["phase"] == "submitted":
            require(nonempty(t.get("artifact")), f"{tid}: missing artifact")
        if t["phase"] in {"blocked","stopped"}:
            require(nonempty(t.get("reason")), f"{tid}: missing reason")
        checks = strings(t.get("checks"), tid + ".checks", True)
        require(strings(t.get("gates", []), tid + ".gates") <= checks, f"{tid}: unknown gate")
        strings(t.get("writes"), tid + ".writes")
        require(isinstance(t.get("deps"), list), f"{tid}: missing deps")
        for edge in t["deps"]:
            require(isinstance(edge, dict) and nonempty(edge.get("task"))
                    and nonempty(edge.get("artifact")), f"{tid}: invalid dependency")
            keys = {"task", "artifact", "checks", "contract_revision", "run_id"}
            require(set(edge) <= keys, f"{tid}: unsupported dependency field")
            for key in ("contract_revision", "run_id"):
                if key in edge:
                    require(nonempty(edge[key]), f"{tid}: invalid dependency {key}")
            strings(edge.get("checks"), tid + ".dependency checks", True)
        tasks[tid] = t
    graph = {}
    for tid, task in tasks.items():
        graph[tid] = []
        for edge in task["deps"]:
            parent = edge["task"]
            require(parent in tasks, f"{tid}: unknown dependency {parent}")
            require(set(edge["checks"]) <= set(tasks[parent]["checks"]),
                    f"{tid}: unknown checks for {parent}")
            graph[tid].append(parent)
    return tasks, list(TopologicalSorter(graph).static_order())


def review(task, hold):
    record = task.get("review")
    if record is None:
        return "unverified", set()
    require(isinstance(record, dict), f"{task['id']}: invalid review")
    if task["phase"] != "submitted" or any(
        record.get(k) != task[k] for k in ("run_id", "contract_revision", "artifact")
    ):
        hold.append("review does not match current submission")
        return "unverified", set()
    if record.get("by") != task["verifier"]:
        hold.append("review by unexpected verifier")
        return "unverified", set()
    if task.get("independent") and record["by"] == task["owner"]:
        hold.append("independent verifier missing")
        return "unverified", set()
    items = record.get("items")
    require(isinstance(items, dict) and set(items) <= set(task["checks"]),
            f"{task['id']}: invalid review items")
    outcomes = {}
    for name, item in items.items():
        require(isinstance(item, dict) and item.get("verdict") in
                {"verified", "failed", "blocked", "unverified"}, f"{task['id']}: invalid verdict")
        require(nonempty(item.get("evidence")), f"{task['id']}/{name}: missing evidence reference")
        outcomes[name] = item["verdict"]
    passed = {key for key, value in outcomes.items() if value == "verified"}
    if len(passed) == len(task["checks"]):
        return "verified", passed
    if "failed" in outcomes.values():
        return "failed", passed
    if passed:
        return "partial", passed
    if "blocked" in outcomes.values():
        return "blocked", passed
    return "unverified", passed


def inspect(board):
    tasks, order = index_tasks(board)
    busy = strings(board.get("reserved_writes", []), "reserved_writes")
    conflicts = set()
    for t in tasks.values():
        if t["phase"] == "running":
            conflicts.update(busy.intersection(t["writes"]))
            busy.update(t["writes"])
    released = {}
    states = {}
    for tid in order:
        task = tasks[tid]
        hold = []
        for edge in task["deps"]:
            parent = edge["task"]
            for key in ("artifact", "contract_revision", "run_id"):
                if key in edge and tasks[parent].get(key) != edge[key]:
                    hold.append(f"{parent}: missing or mismatched {key}")
            missing = set(edge["checks"]) - released[parent]
            if missing:
                hold.append(parent + ": pending " + ", ".join(sorted(missing)))
        verdict, passed = review(task, hold)
        if conflicts.intersection(task["writes"]):
            hold.append("write conflict")
        if task["phase"] in {"stopped", "blocked"}:
            hold.append(task["reason"])
        if not set(task.get("gates", [])) <= passed and task["phase"] == "submitted":
            hold.append("global gate pending")
        released[tid] = set() if hold else passed
        states[tid] = {"phase": task["phase"], "recorded_review": verdict,
                       "usable_checks": sorted(released[tid]), "hold": hold, "next": task["next"]}
    suggestions = []
    for tid, task in tasks.items():
        state = states[tid]
        if task["phase"] != "queued" or state["hold"]:
            continue
        if busy.intersection(task["writes"]):
            state["hold"].append("writer busy or reserved")
        elif len(suggestions) >= board["free_slots"]:
            state["hold"].append("no free slot in this batch")
        else:
            suggestions.append(tid)
            busy.update(task["writes"])
    return {"goal":board["goal"], "candidate_batch":suggestions,
            "write_conflicts":sorted(conflicts), "tasks":states}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        result = inspect(json.loads(args.snapshot.read_text(encoding="utf-8")))
    except (ValueError, OSError, CycleError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["write_conflicts"] else 0


if __name__ == "__main__":
    sys.exit(main())
