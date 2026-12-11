# Week 3 Challenge: Multi-Agent Research Synthesis
**Tech4Good GenAI Division**

---

## 1. Challenge Overview
Welcome to the Week 3 Challenge! In Week 2, your single agent plateaued around **~50 / 100 points** because of context overload, distractor confusion, and confirmation bias during self-critique.

In this challenge, you will **work on the exact same dataset and problem**, but you will refactor your pipeline into a **modular, multi-agent architecture** using the principles from **Prelab 3**:
- **Supervisor Fan-Out/In (Page 1.1 & 1.2):** Central coordinator decomposes multi-hop questions into atomic single-hop sub-queries (`sub_queries: list[str]`).
- **Context Isolation (Page 1.3 & 2.1):** Specialized Reader subagents only see relevant slices of candidate documents. The 8 distractor documents never enter their context window!
- **Escape Hatches & Typed Contracts (Page 3.1 & 3.2):** Using explicit Pydantic schemas (with `evidence_found: bool` escape hatches) to prevent forced hallucinations.
- **Evaluator-Optimizer / Adversarial Critique (Page 1.2 & 2.1):** An independent Verifier subagent explicitly reviews candidate answers against distractor documents to detect false premises or contradictions (Du et al., 2023).
- **Mitigating Error Propagation & Context Fragmentation (Page 2.2 & 2.3):** Passing the original user question to the Critic to audit end-to-end alignment and prevent decomposition drift.

---

## 2. Target Multi-Agent Architecture

```mermaid
flowchart TD
    Q["Research Query + 10 Documents"] --> Sup["1. Supervisor / Decomposer\n(Decomposes query into Hop 1 & Hop 2)"]
    
    subgraph Context_Isolation ["2. Context Isolation (Specialized Readers)"]
        Sup -->|Sub-query 1 + Candidate Docs A| R1["Reader Subagent A\n(Isolated Context: Docs 1-5)"]
        Sup -->|Sub-query 2 + Candidate Docs B| R2["Reader Subagent B\n(Isolated Context: Docs 6-10)"]
    end
    
    R1 -->|Typed Evidence Handoff A| Syn["3. Synthesis & Bridge Agent\n(Combines intermediate facts)"]
    R2 -->|Typed Evidence Handoff B| Syn
    
    Syn --> Critic["4. Adversarial Critic / Verifier\n(Tests draft against Distractor Pool)"]
    Critic -->|Pass / Fail feedback| Syn
    
    Critic --> Guard["5. Deterministic Guardrail\n(Python quote verification)"]
    Guard --> Out["Final Prediction\nScore: 90 - 100 / 100"]
```

---

## 3. The 4 Subagents You Will Build

### 1. Supervisor / Decomposer (`supervisor.py`)
- **Job:** Analyzes the complex multi-hop question and splits it into two distinct single-hop sub-queries.
- *Input:* `question: str`
- *Output:* `{"subquery_1": str, "subquery_2": str, "reasoning_plan": str}`

### 2. Reader Subagent (`workers.py`)
- **Job:** Searches and extracts exact sentence-level evidence for a single sub-query from a small, isolated subset of candidate documents.
- *Input:* `subquery: str, candidate_documents: List[Dict]`
- *Output:* `{"answer_snippet": str, "cited_sentence": [str, int]}`
- *Crucial Rule:* Reader Subagents **must not** receive the entire 10-document dossier. Context isolation is what prevents attention dilution and distractor confusion!

### 3. Synthesis & Bridge Agent (`supervisor.py` or `workers.py`)
- **Job:** Receives the typed evidence handoffs from Reader A and Reader B and combines them to formulate the final answer.
- *Input:* Sub-answers and evidence pairs from Readers A and B.
- *Output:* Synthesized candidate answer and consolidated citations.

### 4. Adversarial Critic / Verifier Subagent (`workers.py`)
- **Job:** Tests whether the candidate answer or citations were tricked by distractor documents.
- *System Prompt:* Acts as an adversarial peer reviewer looking for contradictions, hallucinated author linkages, or irrelevant citations.
- *Output:* `{"verdict": "ACCEPT" | "REVISE", "critique": str}`

---

## 4. API Budget & Rate-Limit Management
- On the Gemini Free Tier (15 RPM), you have a budget of **3 to 4 API calls per question**:
  1. Supervisor (1 call)
  2. Reader Subagents (1 or 2 calls)
  3. Synthesizer + Critic (1 or 2 calls)
- Total runtime for the 5-question practice batch: **~75–90 seconds**.
- Always use `call_gemini` from `utils.gemini_client` to ensure automatic 4s pacing and retry backoff.

---

## 5. How to Run & Benchmark

### 1. Run your multi-agent system on the practice batch (this also scores it):
```bash
python3 agent_workflows/run.py teams/challenge_w3/<your-team>
```

### 2. Re-score saved predictions without calling the model:
```bash
python3 agent_workflows/benchmark.py --data agent_workflows/data/practice_batch.json --submission predictions_w3.json
```

### 3. Compare with the Week 2 Challenge:
Watch your score jump from **~50/100 to 90–100/100**!

---

## 6. Final Reflection (Required for Lab Completion)
1. *Compare your `predictions_w2.json` and `predictions_w3.json` side-by-side on question `t4g_001` or `t4g_003`. Which distractor fooled your single agent, and how did context isolation prevent your multi-agent system from making that mistake?*
2. *Cognition's "Don't Build Multi-Agents" blog warns about context fragmentation during handoffs. Did you experience any loss of information between the Decomposer and Reader agents? How did you design your handoff contract to prevent it?*

---

## Testing without burning your free quota

Free Gemini keys have per-minute **and** per-day limits, and each question can take several model calls. While you develop:

1. **Test one question at a time.** `--limit 1` runs a single question and grades just that one:
   ```bash
   python3 agent_workflows/run.py teams/challenge_w3/<your-team> --limit 1
   ```
   Only the questions you ran are graded, so it is not your full score.
2. **Reruns are free when nothing changed.** `agent_workflows/utils/gemini_client.py` saves every answer in `agent_workflows/.gemini_cache/`. Running the same prompt again reuses the saved answer instead of calling the API, and the run ends with a line like `cache: 4 reused, 1 new API call(s)`. Edit a prompt and only the calls whose text changed go to the API.
3. **Run the full practice set once, as a final check**, with the same command minus `--limit 1`.

To get fresh answers (for example, to see how much your score varies run to run), use `export GEMINI_CACHE=0` or delete the `agent_workflows/.gemini_cache` folder. If you see a 429 that mentions a daily limit, your key is done for the day; continue tomorrow.
