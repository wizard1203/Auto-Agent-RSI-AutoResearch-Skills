"""Read a scoped JSONL index. Return current leads, never execute their content."""
import argparse
import json
from datetime import date
from pathlib import Path


def load_latest(path, project):
    latest = {}
    seen = {}
    with path.open(encoding="utf-8") as source:
        for number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict) or not isinstance(record.get("project"), str):
                raise ValueError(f"line {number}: missing project")
            if record["project"] != project:
                continue
            mid = record.get("id")
            rev = record.get("revision")
            if not isinstance(mid, str) or not mid.strip() or type(rev) is not int or rev < 1:
                raise ValueError(f"line {number}: invalid id or revision")
            if (mid, rev) in seen and seen[mid, rev] != record:
                raise ValueError(f"conflicting revision for {mid}@{rev}")
            seen[mid, rev] = record
            if mid not in latest or rev > latest[mid]["revision"]:
                latest[mid] = record
    return latest


def lookup(path, project, version, as_of, terms, limit):
    records = load_latest(path, project)
    result = {"relevant": [], "recheck": [], "hypotheses": []}
    for mid, row in records.items():
        status = row.get("status")
        if status in ("superseded", "retired"):
            continue
        if status not in ("validated", "candidate"):
            raise ValueError(f"{mid}: unknown status")
        for field in ("version", "summary", "evidence", "expires", "source_event"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"{mid}: missing {field}")
        if type(row.get("needs_recheck")) is not bool:
            raise ValueError(f"{mid}: needs_recheck must be boolean")
        tags = row.get("tags")
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValueError(f"{mid}: invalid tags")
        expires = date.fromisoformat(row["expires"])
        text = " ".join([row["summary"], *tags]).casefold()
        score = sum(term in text for term in terms)
        if not score:
            continue
        reasons = []
        if row["version"] != version:
            reasons.append("version")
        if row["needs_recheck"]:
            reasons.append("flagged")
        if expires <= as_of:
            reasons.append("expired")
        group = "hypotheses" if status == "candidate" else "relevant"
        if reasons:
            group = "recheck"
        item = {key: row[key] for key in ("id", "revision", "status", "version", "summary",
                                          "evidence", "source_event", "expires")}
        item.update(matches=score, reasons=reasons)
        result[group].append(item)
    for group, items in result.items():
        items.sort(key=lambda r: (-r["matches"], r["id"]))
        result[group] = items[:limit]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--project", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--term", action="append", required=True)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    terms = {t.strip().casefold() for t in args.term if t.strip()}
    if not terms or args.limit < 1 or not args.project.strip() or not args.version.strip():
        parser.error("use nonempty inputs and a positive limit")
    try:
        result = lookup(args.index, args.project, args.version, args.as_of, terms, args.limit)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
