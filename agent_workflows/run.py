#!/usr/bin/env python3
"""Run your Week 2 or Week 3 agent on the practice questions, then score it.

    python agent_workflows/run.py teams/challenge_w2/<your-team>
    python agent_workflows/run.py teams/challenge_w3/<your-team> --limit 1

The week comes from the folder: teams/challenge_w2/ runs agent.py
(SingleAgentResearcher), teams/challenge_w3/ runs supervisor.py
(SupervisorOrchestrator, which imports workers.py from the same folder).
Predictions go to predictions_<week>.json, then benchmark.py scores them.
Needs GEMINI_API_KEY (a free AI Studio key works).
"""

import argparse
import importlib.util
import json
import os
import subprocess
import sys

KIT = os.path.dirname(os.path.abspath(__file__))
PRACTICE = os.path.join(KIT, "data", "practice_batch.json")
WEEKS = {
    "challenge_w2": ("w2", "agent.py", "SingleAgentResearcher", "Week 2 single-agent"),
    "challenge_w3": ("w3", "supervisor.py", "SupervisorOrchestrator", "Week 3 multi-agent"),
}


def load_class(team_dir, filename, class_name):
    # utils/ comes from this kit; workers.py (Week 3) from the team's own folder.
    for path in (team_dir, KIT):
        if path not in sys.path:
            sys.path.insert(0, path)
    path = os.path.join(team_dir, filename)
    if not os.path.isfile(path):
        sys.exit(f"Error: {path} not found. Copy the template folder first.")
    spec = importlib.util.spec_from_file_location(filename[:-3], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, class_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("team_dir", help="teams/challenge_w2/<your-team> or teams/challenge_w3/<your-team>")
    parser.add_argument("--data", default=PRACTICE, help="questions to run (default: the 5 practice questions)")
    parser.add_argument("--limit", type=int, default=None, help="run only the first N questions (quick checks)")
    parser.add_argument("--output", default=None, help="where to save predictions (default: predictions_<week>.json)")
    parser.add_argument("--no-score", action="store_true", help="save predictions without scoring them")
    args = parser.parse_args()

    team_dir = os.path.abspath(args.team_dir)
    challenge = os.path.basename(os.path.dirname(team_dir))
    if challenge not in WEEKS:
        sys.exit("Error: the folder must be inside teams/challenge_w2/ or teams/challenge_w3/.")
    week, filename, class_name, label = WEEKS[challenge]
    output = args.output or f"predictions_{week}.json"

    with open(args.data, encoding="utf-8") as f:
        data = json.load(f)
    if args.limit:
        data = data[:args.limit]

    agent = load_class(team_dir, filename, class_name)()
    print(f"=== Running {label} ({os.path.basename(team_dir)}) on {len(data)} questions ===")
    predictions = {}
    for idx, item in enumerate(data, 1):
        qid = item["id"]
        print(f"[{idx}/{len(data)}] {qid}...")
        try:
            pred = agent.solve_research_query(item["question"], item["documents"])
            predictions[qid] = pred
            print(f"  -> Answer: {str(pred.get('final_answer'))[:60]}")
            print(f"  -> Citations: {pred.get('supporting_evidence')}")
        except Exception as e:  # keep going so one bad question doesn't lose the rest
            print(f"  -> Error on {qid}: {e}")
            predictions[qid] = {"final_answer": "Error during execution", "supporting_evidence": [],
                                "reasoning_chain": str(e), "confidence": 0.0}

    with open(output, "w", encoding="utf-8") as f:
        json.dump(predictions, f, indent=2)
    print(f"\nSaved predictions to {output}")

    if args.no_score:
        return
    if args.limit:
        print("(Scored on only the questions you ran. The full practice score needs a run without --limit.)")
    cmd = [sys.executable, os.path.join(KIT, "benchmark.py"), "--data", args.data, "--submission", output]
    if args.limit:
        cmd.append("--only-submitted")
    subprocess.run(cmd)
    try:
        from utils.gemini_client import cache_summary
        print(cache_summary())
    except ImportError:
        pass


if __name__ == "__main__":
    main()
