"""Offline accounting of synthetic synchronized memory sample cohorts."""
import argparse
import json
import sys


def fields(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError("unexpected or missing fields")


def ident(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected nonempty process identifier")
    return value


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected nonnegative integer")
    return value


def analyze(data):
    fields(data, ("budget_kib", "snapshots"))
    budget = integer(data["budget_kib"])
    snapshots = data["snapshots"]
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("expected nonempty snapshots list")
    seen_ticks = set()
    rows = []
    process_maxima = {}
    for snapshot in snapshots:
        fields(snapshot, ("tick", "expected_processes", "samples"))
        now = integer(snapshot["tick"])
        if now in seen_ticks:
            raise ValueError("duplicate snapshot tick")
        seen_ticks.add(now)
        expected = snapshot["expected_processes"]
        if not isinstance(expected, list):
            raise ValueError("expected_processes must be list")
        expected = [ident(item) for item in expected]
        if len(expected) != len(set(expected)):
            raise ValueError("duplicate expected process")
        expected = set(expected)
        samples = snapshot["samples"]
        if not isinstance(samples, list):
            raise ValueError("samples must be list")
        values = {}
        duplicate = 0
        for sample in samples:
            fields(sample, ("process_id", "pss_kib"))
            pid = ident(sample["process_id"])
            pss = integer(sample["pss_kib"])
            if pid in values:
                if values[pid] != pss:
                    raise ValueError("conflicting samples for same process and tick")
                duplicate += 1
                continue
            values[pid] = pss
        missing = sorted(expected - values.keys())
        unexpected = sorted(values.keys() - expected)
        complete = not (missing or unexpected)
        total = sum(values.values()) if complete else None
        if complete:
            for pid, pss in values.items():
                process_maxima[pid] = max(pss, process_maxima.get(pid, 0))
        rows.append({"tick": now, "status": "COMPLETE" if complete else "INCOMPLETE",
                     "missing": missing, "unexpected": unexpected,
                     "duplicate_observations": duplicate,
                     "total_pss_kib": total,
                     "over_budget": None if total is None else total > budget})
    rows.sort(key=lambda row: row["tick"])
    complete_rows = [row for row in rows if row["status"] == "COMPLETE"]
    peak = max((row["total_pss_kib"] for row in complete_rows), default=None)
    independent_max = sum(process_maxima.values()) if complete_rows else None
    if len(complete_rows) != len(rows):
        status = "HOLD"
    elif peak > budget:
        status = "OVER_BUDGET"
    else:
        status = "SAMPLED_WITHIN_BUDGET"
    return {
        "status": status, "budget_kib": budget,
        "complete_snapshots": len(complete_rows), "total_snapshots": len(rows),
        "sampled_peak_pss_kib": peak,
        "sum_independent_process_maxima_kib": independent_max,
        "sampled_budget_exceeded": None if peak is None else peak > budget,
        "snapshots": rows,
    }


def reject_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    args = parser.parse_args()
    try:
        with open(args.input, encoding="utf-8") as f:
            result = analyze(json.load(f, object_pairs_hook=reject_duplicates))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["status"] == "SAMPLED_WITHIN_BUDGET" else 1


if __name__ == "__main__":
    sys.exit(main())
