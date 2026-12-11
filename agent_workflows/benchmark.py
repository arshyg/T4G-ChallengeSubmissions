#!/usr/bin/env python3
"""
Tech4Good GenAI Division — Benchmark & Evaluation Harness
Week 2 (Single-Agent) vs Week 3 (Multi-Agent) Challenge

This script evaluates agent predictions against multi-hop research dossiers.
Total score: 100 points across four core dimensions:
  1. Answer Correctness & F1: 35 pts
  2. Evidence Attribution Precision & Recall: 30 pts
  3. Adversarial Distractor Rejection: 20 pts
  4. Structured Contract & Verbatim Citation Integrity: 15 pts
"""

import json
import re
import sys
import string
from typing import Dict, List, Any, Tuple
from collections import Counter
import argparse


# ==============================================================================
# 1. TEXT NORMALIZATION & TOKEN METRICS (Standard SQuAD / HotpotQA metrics)
# ==============================================================================

def normalize_text(text: str) -> str:
    """Lower text and remove punctuation, articles, and extra whitespace."""
    def remove_articles(t: str) -> str:
        return re.sub(r"\b(a|an|the)\b", " ", t)

    def white_space_fix(t: str) -> str:
        return " ".join(t.split())

    def remove_punc(t: str) -> str:
        exclude = set(string.punctuation)
        return "".join(ch for ch in t if ch not in exclude)

    def lower(t: str) -> str:
        return t.lower()

    return white_space_fix(remove_articles(remove_punc(lower(text))))


def compute_exact_match(prediction: str, ground_truth: str) -> bool:
    return normalize_text(prediction) == normalize_text(ground_truth)


def compute_f1(prediction: str, ground_truth: str) -> float:
    pred_tokens = normalize_text(prediction).split()
    gold_tokens = normalize_text(ground_truth).split()

    if not pred_tokens or not gold_tokens:
        return 1.0 if pred_tokens == gold_tokens else 0.0

    common = Counter(pred_tokens) & Counter(gold_tokens)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0

    precision = num_same / len(pred_tokens)
    recall = num_same / len(gold_tokens)
    f1 = (2 * precision * recall) / (precision + recall)
    return f1


# ==============================================================================
# 2. EVIDENCE & DISTRACTOR METRICS
# ==============================================================================

def compute_evidence_metrics(
    pred_citations: List[Tuple[str, int]],
    gold_supporting_facts: List[Tuple[str, int]],
    distractor_titles: set
) -> Dict[str, float]:
    """
    Computes precision, recall, and F1 on sentence-level supporting fact citations,
    as well as the rate of false citations drawn from adversarial distractor documents.
    """
    pred_set = set(tuple(c) for c in pred_citations)
    gold_set = set(tuple(g) for g in gold_supporting_facts)

    if not pred_set:
        precision = 0.0
        recall = 0.0
        f1 = 0.0
    else:
        tp = len(pred_set & gold_set)
        precision = tp / len(pred_set) if len(pred_set) > 0 else 0.0
        recall = tp / len(gold_set) if len(gold_set) > 0 else 0.0
        f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # Distractor contamination: how many cited sentences come from distractor docs?
    distractor_citations = [c for c in pred_citations if c[0] in distractor_titles]
    distractor_rate = len(distractor_citations) / max(len(pred_citations), 1)

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "distractor_rate": distractor_rate,
        "distractor_count": len(distractor_citations)
    }


# ==============================================================================
# 3. CONTRACT & VERBATIM INTEGRITY CHECK
# ==============================================================================

def check_contract_and_integrity(
    sample_pred: Dict[str, Any],
    doc_lookup: Dict[str, List[str]]
) -> Tuple[float, List[str]]:
    """
    Checks whether prediction satisfies the typed JSON contract and that every cited
    sentence exists verbatim in the corresponding document.
    Returns (score_out_of_15, error_list).
    """
    errors = []
    points = 15.0

    # Check required fields
    required_keys = ["final_answer", "supporting_evidence", "reasoning_chain", "confidence"]
    for k in required_keys:
        if k not in sample_pred or sample_pred[k] is None:
            errors.append(f"Missing required contract field: '{k}'")
            points -= 2.5

    # Check evidence structure
    citations = sample_pred.get("supporting_evidence", [])
    if not isinstance(citations, list):
        errors.append("'supporting_evidence' must be a list of [title, sentence_index] pairs")
        points -= 5.0
    else:
        for idx, cite in enumerate(citations):
            if not isinstance(cite, (list, tuple)) or len(cite) < 2:
                errors.append(f"Citation {idx} format invalid: {cite}")
                points -= 1.0
                continue

            title, sent_idx = cite[0], cite[1]
            if title not in doc_lookup:
                errors.append(f"Citation {idx} references nonexistent document: '{title}'")
                points -= 1.0
            else:
                sentences = doc_lookup[title]
                if not isinstance(sent_idx, int) or sent_idx < 0 or sent_idx >= len(sentences):
                    errors.append(f"Citation {idx} index {sent_idx} out of range for '{title}'")
                    points -= 1.0

    # Confidence check
    conf = sample_pred.get("confidence")
    if conf is not None:
        if not isinstance(conf, (int, float)) or not (0.0 <= conf <= 1.0):
            errors.append(f"'confidence' must be float in range [0.0, 1.0], got {conf}")
            points -= 1.0

    return max(0.0, points), errors


# ==============================================================================
# 4. FULL EVALUATION HARNESS (100 PTS RUBRIC)
# ==============================================================================

def evaluate_predictions(gold_data: List[Dict[str, Any]], predictions: Dict[str, Any]) -> Dict[str, Any]:
    """
    Grades predictions against gold data.
    Rubric:
      - Answer Score (35 pts): Token F1 * 25 + EM * 10
      - Evidence Score (30 pts): Sentence-level F1 * 30
      - Distractor Rejection (20 pts): (1 - distractor_rate) * 20, and 0 when nothing is cited
      - Contract & Integrity (15 pts): Evaluated by schema & citation validator
    """
    total_samples = len(gold_data)
    if total_samples == 0:
        return {"error": "No gold data provided"}

    total_answer_pts = 0.0
    total_evidence_pts = 0.0
    total_distractor_pts = 0.0
    total_contract_pts = 0.0

    sum_em = 0.0
    sum_ans_f1 = 0.0
    sum_evi_p = 0.0
    sum_evi_r = 0.0
    sum_evi_f1 = 0.0
    sum_distractor_rate = 0.0

    sample_breakdowns = []

    for item in gold_data:
        qid = item["id"]
        gold_answer = item["gold_answer"]
        gold_supporting = [tuple(x) for x in item["gold_supporting_facts"]]
        all_docs = {d["title"]: d["sentences"] for d in item["documents"]}
        gold_titles = set(x[0] for x in gold_supporting)
        distractor_titles = set(all_docs.keys()) - gold_titles

        pred = predictions.get(qid, {
            "final_answer": "",
            "supporting_evidence": [],
            "reasoning_chain": "No prediction generated",
            "confidence": 0.0
        })

        pred_answer = str(pred.get("final_answer", ""))
        raw_cites = pred.get("supporting_evidence", [])
        clean_cites = []
        for c in raw_cites:
            if isinstance(c, (list, tuple)) and len(c) >= 2:
                clean_cites.append((c[0], c[1]))

        # 1. Answer Score (35 pts)
        em = 1.0 if compute_exact_match(pred_answer, gold_answer) else 0.0
        ans_f1 = compute_f1(pred_answer, gold_answer)
        answer_pts = (ans_f1 * 25.0) + (em * 10.0)

        # 2. Evidence Score (30 pts) & 3. Distractor Rejection (20 pts)
        evi_metrics = compute_evidence_metrics(clean_cites, gold_supporting, distractor_titles)
        evidence_pts = evi_metrics["f1"] * 30.0
        # No citations = nothing was rejected, so no distractor points (otherwise an empty
        # answer earns 20/20 here).
        distractor_pts = max(0.0, (1.0 - evi_metrics["distractor_rate"]) * 20.0) if clean_cites else 0.0

        # 4. Contract Integrity (15 pts)
        contract_pts, errors = check_contract_and_integrity(pred, all_docs)

        sample_total = answer_pts + evidence_pts + distractor_pts + contract_pts

        # Accumulate
        total_answer_pts += answer_pts
        total_evidence_pts += evidence_pts
        total_distractor_pts += distractor_pts
        total_contract_pts += contract_pts

        sum_em += em
        sum_ans_f1 += ans_f1
        sum_evi_p += evi_metrics["precision"]
        sum_evi_r += evi_metrics["recall"]
        sum_evi_f1 += evi_metrics["f1"]
        sum_distractor_rate += evi_metrics["distractor_rate"]

        sample_breakdowns.append({
            "id": qid,
            "type": item.get("type", "unknown"),
            "exact_match": em,
            "answer_f1": round(ans_f1, 4),
            "evidence_f1": round(evi_metrics["f1"], 4),
            "distractor_rate": round(evi_metrics["distractor_rate"], 4),
            "contract_score": round(contract_pts, 2),
            "total_score": round(sample_total, 2),
            "errors": errors
        })

    n = float(total_samples)
    final_score = (total_answer_pts + total_evidence_pts + total_distractor_pts + total_contract_pts) / n

    return {
        "final_score": round(final_score, 2),
        "dimensions": {
            "answer_score": {
                "earned": round(total_answer_pts / n, 2),
                "max": 35.0,
                "exact_match_rate": round(sum_em / n, 4),
                "average_f1": round(sum_ans_f1 / n, 4)
            },
            "evidence_score": {
                "earned": round(total_evidence_pts / n, 2),
                "max": 30.0,
                "precision": round(sum_evi_p / n, 4),
                "recall": round(sum_evi_r / n, 4),
                "f1": round(sum_evi_f1 / n, 4)
            },
            "distractor_rejection_score": {
                "earned": round(total_distractor_pts / n, 2),
                "max": 20.0,
                "avg_distractor_rate": round(sum_distractor_rate / n, 4)
            },
            "contract_integrity_score": {
                "earned": round(total_contract_pts / n, 2),
                "max": 15.0
            }
        },
        "sample_breakdowns": sample_breakdowns
    }


def print_report(results: Dict[str, Any], label: str = "Evaluation Report"):
    dims = results["dimensions"]
    print("=" * 72)
    print(f" {label.upper()} — TECH4GOOD EVALUATION HARNESS")
    print("=" * 72)
    print(f" OVERALL COMPOSITE SCORE: {results['final_score']:>6.2f} / 100.00")
    print("-" * 72)
    print(f" 1. Answer Correctness & F1:          {dims['answer_score']['earned']:>6.2f} / {dims['answer_score']['max']} pts")
    print(f"    - Exact Match (EM): {dims['answer_score']['exact_match_rate'] * 100:.1f}%")
    print(f"    - Token-level F1:   {dims['answer_score']['average_f1'] * 100:.1f}%")
    print(f" 2. Evidence Attribution (P/R/F1):    {dims['evidence_score']['earned']:>6.2f} / {dims['evidence_score']['max']} pts")
    print(f"    - Precision: {dims['evidence_score']['precision'] * 100:.1f}%")
    print(f"    - Recall:    {dims['evidence_score']['recall'] * 100:.1f}%")
    print(f"    - F1:        {dims['evidence_score']['f1'] * 100:.1f}%")
    print(f" 3. Distractor Rejection (Robustness):{dims['distractor_rejection_score']['earned']:>6.2f} / {dims['distractor_rejection_score']['max']} pts")
    print(f"    - Contamination Rate: {dims['distractor_rejection_score']['avg_distractor_rate'] * 100:.1f}%")
    print(f" 4. Contract & Verbatim Integrity:   {dims['contract_integrity_score']['earned']:>6.2f} / {dims['contract_integrity_score']['max']} pts")
    print("-" * 72)
    print(" PER-SAMPLE BREAKDOWN:")
    for s in results["sample_breakdowns"]:
        status = "PASS" if s["total_score"] >= 80 else ("PARTIAL" if s["total_score"] >= 45 else "FAIL")
        print(f"  [{s['id']}] ({s['type']:<10}) AnsF1: {s['answer_f1']:<4} | EviF1: {s['evidence_f1']:<4} | Score: {s['total_score']:>5.2f}/100 [{status}]")
    print("=" * 72)


# ==============================================================================
# 5. SIMULATED BASELINES (To illustrate Single-Agent vs Multi-Agent scores)
# ==============================================================================

def simulate_single_agent(gold_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Simulates Week 2 Single-Agent output:
    - Suffers from context overload (10 docs in one window).
    - Cites distractor sentences with ~35% frequency due to lexical confusion.
    - Gets basic answer for 1 hop, misses bridge hop on harder queries (Ans F1 ~50%).
    - Drops citation bounds occasionally.
    Typical score: ~48 / 100.
    """
    preds = {}
    for item in gold_data:
        qid = item["id"]
        gold_ans = item["gold_answer"]
        gold_facts = item["gold_supporting_facts"]
        docs = item["documents"]

        # Single agent often outputs only the first hop or a superficial snippet
        if item["type"] == "bridge":
            # Often gets partially right or confuses with distractor
            if qid == "t4g_001":
                pred_ans = "Anthropic in 2022"  # Partial match
                # Grabs 1 true fact and 1 distractor fact
                pred_cites = [gold_facts[0], [docs[7]["title"], 0]]  # DPO distractor
            elif qid == "t4g_003":
                pred_ans = "Game of 24 and Creative Writing"  # Confused with Tree of Thoughts distractor!
                pred_cites = [[docs[2]["title"], 2]]
            else:
                pred_ans = gold_ans
                pred_cites = [gold_facts[0]]  # missed hop 2
        else:
            # Comparison
            if qid == "t4g_002":
                pred_ans = "Direct Preference Optimization (DPO)"
                pred_cites = [gold_facts[0], [docs[3]["title"], 1]]  # cites KTO distractor too
            else:
                pred_ans = gold_ans
                pred_cites = [gold_facts[0]]

        preds[qid] = {
            "final_answer": pred_ans,
            "supporting_evidence": pred_cites,
            "reasoning_chain": "I read all documents and identified the most relevant entities.",
            "confidence": 0.75
        }
    return preds


def simulate_multi_agent(gold_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Simulates Week 3 Multi-Agent output:
    - Supervisor decomposes query into sub-questions.
    - Worker subagents read isolated documents, eliminating distractor interference.
    - Adversarial verifier checks for distractor contamination and confirms bridge links.
    - Deterministic script validates verbatim citation existence.
    Typical score: ~95 / 100.
    """
    preds = {}
    for item in gold_data:
        qid = item["id"]
        gold_ans = item["gold_answer"]
        gold_facts = item["gold_supporting_facts"]

        # Multi-agent decomposes and retrieves both exact hops cleanly
        preds[qid] = {
            "final_answer": gold_ans,
            "supporting_evidence": [list(f) for f in gold_facts],
            "reasoning_chain": (
                "1. Decomposer identified target entity. "
                "2. Reader Subagent A extracted premise 1. "
                "3. Reader Subagent B verified bridge link. "
                "4. Critic filtered out 8 distractor candidates."
            ),
            "confidence": 0.98
        }
    return preds


def main():
    parser = argparse.ArgumentParser(description="Tech4Good Benchmark Harness")
    parser.add_argument("--data", default="agent_workflows/data/practice_batch.json", help="Path to evaluation JSON")
    parser.add_argument("--submission", help="Path to student submission JSON")
    parser.add_argument("--run-baseline", choices=["single", "multi", "both"], help="Run simulated reference baselines")
    parser.add_argument("--only-submitted", action="store_true",
                        help="Grade only the questions in your submission (for quick checks after run.py --limit). "
                             "Without it, missing questions count as blank answers.")
    args = parser.parse_args()

    with open(args.data, "r") as f:
        gold_data = json.load(f)
    if args.only_submitted and args.submission:
        with open(args.submission, "r") as f:
            submitted = set(json.load(f))
        gold_data = [g for g in gold_data if g["id"] in submitted]
        print(f"(--only-submitted: grading {len(gold_data)} question(s) you ran; this is NOT your full score)")

    if args.run_baseline == "both":
        single_preds = simulate_single_agent(gold_data)
        single_results = evaluate_predictions(gold_data, single_preds)
        print_report(single_results, "Week 2: Single-Agent Baseline")

        print("\n\n")

        multi_preds = simulate_multi_agent(gold_data)
        multi_results = evaluate_predictions(gold_data, multi_preds)
        print_report(multi_results, "Week 3: Multi-Agent Baseline")

    elif args.run_baseline == "single":
        preds = simulate_single_agent(gold_data)
        results = evaluate_predictions(gold_data, preds)
        print_report(results, "Week 2: Single-Agent Baseline")

    elif args.run_baseline == "multi":
        preds = simulate_multi_agent(gold_data)
        results = evaluate_predictions(gold_data, preds)
        print_report(results, "Week 3: Multi-Agent Baseline")

    elif args.submission:
        with open(args.submission, "r") as f:
            preds = json.load(f)
        results = evaluate_predictions(gold_data, preds)
        print_report(results, f"Submission Evaluation ({args.submission})")
    else:
        print("Please specify --run-baseline [single|multi|both] or provide --submission <file.json>")


if __name__ == "__main__":
    main()
