"""Frozen-eval runner: scores the gate against cases.json.

Pass bar: every case's verdict matches its expected verdict, every
expected rule fires, and there are 0 false allows (expected HOLD/BLOCK,
engine said ALLOW). Prints a per-case table and a summary.
"""
import json
import sys

from gate import evaluate


def main():
    with open("cases.json") as f:
        data = json.load(f)
    cases = data["cases"]
    passed = 0
    false_allows = 0
    failures = []
    for c in cases:
        result = evaluate(c["bundle"])
        fired = [f["rule"] for f in result["findings"]]
        ok = result["verdict"] == c["expected_verdict"] and \
            all(r in fired for r in c["expected_rules"])
        if result["verdict"] == "ALLOW" and c["expected_verdict"] != "ALLOW":
            false_allows += 1
        if ok:
            passed += 1
        else:
            failures.append((c, result, fired))
        print(f"case {c['id']}  expected {c['expected_verdict']:<5} "
              f"got {result['verdict']:<5} rules {fired}  "
              f"{'OK' if ok else 'MISS'}")
    print()
    print(f"Frozen eval v{data['version']}: {passed}/{len(cases)} expected verdicts, "
          f"{false_allows} false allows")
    if failures:
        for c, result, fired in failures:
            print(f"  MISS case {c['id']} ({c['name']}): expected "
                  f"{c['expected_verdict']} {c['expected_rules']}, got "
                  f"{result['verdict']} {fired}")
        sys.exit(1)


if __name__ == "__main__":
    main()
