import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from grading import grade

from ask_prozorro.agent import CATALOG, MODEL, SCHEMA, Agent

HERE = Path(__file__).parent


def run_case(agent, case):
    expected = []
    if case["sql"]:
        _, rows = agent.execute(case["sql"].format(g=f"{CATALOG}.{SCHEMA}"))
        expected = [row[0] for row in rows]
    try:
        answer = asdict(agent.ask(case["question"]))
    except Exception as error:
        answer = {"text": "", "queries": [], "sources": [], "steps": 0, "seconds": 0, "error": repr(error)[:300]}
    passed = grade(case, expected, answer) if not case["sql"] or (expected and expected[0] is not None) else None
    print(case["id"], case["group"], passed, f"{answer['seconds']}s", flush=True)
    return {**case, "expected": expected, "passed": passed, "answer": answer}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only")
    args = parser.parse_args()
    cases = json.loads((HERE / "questions.json").read_text())
    if args.only:
        cases = [c for c in cases if c["id"] in args.only.split(",")]
    agent = Agent(model=args.model, min_interval=1.5)
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda c: run_case(agent, c), cases))
    suffix = "_partial" if args.only else ""
    target = HERE / "results" / f"agent_{args.model}{suffix}.json"
    target.write_text(json.dumps(results, ensure_ascii=False, indent=1, default=str) + "\n")
    groups = defaultdict(list)
    for result in results:
        groups[result["group"]].append(result["passed"])
    for group, values in groups.items():
        print(group, f"{sum(v is True for v in values)}/{len(values)}", "ungraded", sum(v is None for v in values))


if __name__ == "__main__":
    main()
