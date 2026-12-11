# Week 2 Challenge: Single-Agent Research Synthesis
**Tech4Good GenAI Division**

---

## 1. Challenge Overview
Welcome to the Week 2 Challenge! In this assignment, you will apply the single-agent design patterns you studied in **Prelab 2** to solve a complex research synthesis task.

### The Problem
You are given a **research query** and a **dossier of 10 research document snippets**:
- **2 Gold Documents** contain the true facts needed to answer the question through multi-hop reasoning.
- **8 Distractor Documents** contain related keywords, shared authors, or look-alike findings designed to confuse language models.

### Your Goal
Build an autonomous **single-agent pipeline** in `agent.py` that processes each research query and outputs a strictly formatted JSON object:

```json
{
  "final_answer": "Exact concise answer string",
  "supporting_evidence": [
    ["Document Title A", 1],
    ["Document Title B", 0]
  ],
  "reasoning_chain": "Step-by-step reasoning explaining how the evidence supports the answer.",
  "confidence": 0.95
}
```

---

## 2. Constraints: The Single-Agent Rule
- **Single Context Window Only:** All LLM reasoning must occur within a single agent context. You **may not** spawn external subagents, multi-persona debate chats, or separate orchestrator-worker sub-calls (save that for Week 3!).
- **Allowed Patterns (from Prelab 2):**
  1. **Prompt Engineering & Structured Outputs (Page 1.2 & Page 3.1):** Clear system instructions, Pydantic contracts, and JSON schema outputs.
  2. **In-Agent Verification Loop (Page 1.3 & Page 2.2):** An execution loop where the host Python script catches invalid drafts and prompts for revision (up to `max_retries = 2`), keeping in mind confirmation bias limits.
  3. **Deterministic Python Guardrails (Page 3.2):** Pure Python functions to validate JSON structure, check quote existence, and confirm citations are verbatim.
  4. **Rate-Limit Pacing (Page 3.3):** handled by `agent_workflows/utils/gemini_client.py` (about 13 seconds between calls, with retries and backoff).
- **Model & Rate Limits:** The provided `agent_workflows/utils/gemini_client.py` uses `gemini-3.5-flash-lite` by default and falls back to `gemini-3.8-flash` if Google is overloaded. It spaces calls about 13 seconds apart (free keys allow roughly 5 requests per minute) and retries rate-limit and "high demand" errors for you. Change the model with `export GEMINI_MODEL=...` if needed.

---

## 3. Milestones to Work Through

### Milestone 1: The Direct Monolithic Prompt (Prelab 2 Page 1.1–1.3)
Write a single prompt in `agent.py` that presents all 10 documents and the question, instructing the model to return the JSON answer and citations.
- *Benchmark on Practice Batch:* Expect a score around **~30–35 / 100**. Notice how attention dilution (Page 2.1) causes the model to grab decoy sentences from distractor documents.

### Milestone 2: Adding a Self-Check Verification Loop (Prelab 2 Page 2.2)
Implement a loop in your Python runtime:
1. Agent generates a candidate answer and citations.
2. Agent runs a self-critique pass: *"Did I answer the specific question? Are both citations from documents that directly prove the answer? Does either citation come from a distractor?"*
3. If criteria fail, revise and retry (up to 2 retries).
- *Benchmark:* Expect a score increase to **~42–48 / 100**. Notice that the agent still often defends its own mistakes due to confirmation bias (Page 2.2).

### Milestone 3: Deterministic Quote Verification (Prelab 2 Page 3.2 & 3.3)
Implement `verify_citations_exist(citations, documents)` in pure Python. If the model hallucinates a sentence index or quotes a non-existent line, force a format re-try.
- *Benchmark:* This should max out your Contract Integrity score (15/15), bringing your total score to **~50–55 / 100**.

> [!IMPORTANT]
> **The ~50% Ceiling:** In Week 2, reaching **48–55 / 100** is considered full credit for the Week 2 Challenge! You will notice that no matter how much you optimize your single-agent prompt or self-check loop, attention distraction across 10 documents and self-critique bias create a hard ceiling. In Week 3, you will use a multi-agent architecture on this exact same task to break through to **90–100 / 100**!

---

## 4. How to Run & Benchmark Your Code

### 1. Set your Gemini API key (or test with mock mode):
```bash
export GEMINI_API_KEY="your-api-key-here"
```
*(If you do not have an API key set, the runner will run in mock mode for testing).*

### 2. Run your agent on the practice batch (this also scores it):
```bash
python3 agent_workflows/run.py teams/challenge_w2/<your-team>
```

### 3. Re-score saved predictions without calling the model:
```bash
python3 agent_workflows/benchmark.py --data agent_workflows/data/practice_batch.json --submission predictions_w2.json
```

---

## 5. Reflection Question (Required for Submission)
In your submission PR or markdown response, answer:
> *Look at your error cases in `predictions_w2.json`. Why did your in-agent self-verification loop fail to catch when a distractor document tricked the model? How does a single context window contribute to this failure?*

---

## Testing without burning your free quota

Free Gemini keys have per-minute **and** per-day limits, and each question can take several model calls. While you develop:

1. **Test one question at a time.** `--limit 1` runs a single question and grades just that one:
   ```bash
   python3 agent_workflows/run.py teams/challenge_w2/<your-team> --limit 1
   ```
   Only the questions you ran are graded, so it is not your full score.
2. **Reruns are free when nothing changed.** `agent_workflows/utils/gemini_client.py` saves every answer in `agent_workflows/.gemini_cache/`. Running the same prompt again reuses the saved answer instead of calling the API, and the run ends with a line like `cache: 4 reused, 1 new API call(s)`. Edit a prompt and only the calls whose text changed go to the API.
3. **Run the full practice set once, as a final check**, with the same command minus `--limit 1`.

To get fresh answers (for example, to see how much your score varies run to run), use `export GEMINI_CACHE=0` or delete the `agent_workflows/.gemini_cache` folder. If you see a 429 that mentions a daily limit, your key is done for the day; continue tomorrow.
