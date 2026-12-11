# Week 3 Challenge: Multi-Agent Research Synthesis
**Student Assignment Guide & Problem Specification**
**Tech4Good Lab — GenAI Division (Week 3)**

---

## 1. The Problem Space: Breaking the Single-Agent Ceiling

Welcome to the Week 3 Challenge! In Week 2, you built a single-agent system to tackle multi-hop scientific literature verification. You likely noticed something frustrating:

> *No matter how much you refined your system prompt or added self-check retry loops, your score hit a hard ceiling between **45 and 55 / 100 points**.*

Why did that happen?
1. **Context Overload:** Putting 10 dense documents into one prompt overwhelmed the model's attention. Distractor papers with matching keywords (like "Anthropic" or "datasets") siphoned attention away from the actual bridge papers.
2. **Confirmation Bias:** When you asked the single agent to review its own draft, it rationalized its initial choices instead of catching its mistakes.
3. **No Specialization:** One prompt had to act as a planner, searcher, reader, critic, and formatter simultaneously.

### The Week 3 Mission: The Multi-Agent Breakthrough
In the Week 3 Challenge, **you are working on the exact same task and dataset as Week 2**. 

However, you will now apply the core concepts from **Prelab 3: Multi-Agent Workflows & Orchestration** to decompose the monolithic agent into a **modular, multi-agent architecture**:
- **Supervisor Fan-Out/In Topology (Prelab 3 Page 1.1 & 1.2):** A central coordinator that decomposes multi-hop queries into atomic single-hop sub-queries (`sub_queries: list[str]`) and dispatches work to specialists.
- **Context Isolation via Scoped Payloads (Prelab 3 Page 1.3 & 2.1):** Specialized worker agents that read small, isolated document slices without ever seeing the distractor documents, completely eliminating attention dilution.
- **Evaluator-Optimizer & Adversarial Critique (Prelab 3 Page 1.2 & 2.1):** A separate, dedicated Verifier agent with an independent system prompt designed to actively refute false claims, overcoming author confirmation bias (Du et al., 2023).
- **Escape Hatches & Typed Contracts (Prelab 3 Page 3.1 & 3.2):** Using explicit Pydantic schemas (with `evidence_found: bool` escape hatches) to prevent forced hallucinations and data drift across handoffs.

By implementing this architecture, your score will jump from **~50 / 100 to 90–100 / 100**!

---

## 2. The Multi-Agent Architecture You Will Build

You will build and coordinate **four specialized roles** across `supervisor.py` and `workers.py`:

```mermaid
flowchart TD
    Q["Research Query + 10 Documents"] --> Decomp["1. Supervisor / Decomposer\n(supervisor.py)\nSplits query into Hop 1 & Hop 2"]
    
    subgraph Context_Isolation ["2. Context Isolation (workers.py)"]
        Decomp -->|Sub-query 1 + Docs 1-5| R1["Reader Subagent A\n(Only sees candidate docs 1-5)"]
        Decomp -->|Sub-query 2 + Docs 6-10| R2["Reader Subagent B\n(Only sees candidate docs 6-10)"]
    end
    
    R1 -->|Typed Evidence Handoff A| Syn["3. Synthesis & Bridge Agent\n(supervisor.py)\nCombines intermediate facts"]
    R2 -->|Typed Evidence Handoff B| Syn
    
    Syn --> Critic["4. Adversarial Critic / Verifier\n(workers.py)\nTests candidate against Distractor Pool"]
    Critic -->|Pass / Fail feedback| Syn
    
    Critic --> Guard["5. Deterministic Guardrail\n(Python quote verification)"]
    Guard --> Out["Final Prediction\nTarget Score: 90 - 100 / 100"]
```

---

## 3. Deep Dive into the 4 Subagents

### Role 1: Supervisor / Decomposer (`supervisor.py`)
- **Responsibility:** Multi-hop questions are difficult because they combine multiple questions into one. The Decomposer splits the complex question into two distinct single-hop queries.
- **Example:**
  - *Original Query:* `"Which institution developed the open-source dataset used to evaluate the model proposed by the authors of 'Constitutional AI'?"`
  - *Sub-query 1:* `"What dataset was used to evaluate harmlessness in the Constitutional AI paper?"`
  - *Sub-query 2:* `"Which institution developed the red teaming dataset released in 2022?"`
- **Why this works:** An LLM that struggles with a 2-hop leap can solve each 1-hop question with near 100% accuracy.

### Role 2: Reader Subagent (`workers.py`)
- **Responsibility:** Searches a small, isolated document slice for the specific answer to a single sub-query.
- **The Secret Sauce — Context Isolation (Prelab 3 Page 1.3 & 2.1):**
  - Reader Subagent A receives **only Candidate Docs 1–5**.
  - Reader Subagent B receives **only Candidate Docs 6–10**.
  - **The 8 distractor documents never enter the reader's context window!** Because the distractor text is physically absent, the reader cannot be distracted by look-alike keywords.
- **Crucial Best Practice — Escape Hatches (Prelab 3 Page 3.1):**
  - What if none of the candidate documents in a slice answers the sub-query?
  - As taught on Page 3.1, a rigid schema with a required `quote: str` forces the LLM to hallucinate a quote.
  - Your reader schema should include an explicit escape hatch: `evidence_found: bool` and nullable fields (`Optional[str] = None`) so the agent can report "not found" cleanly without fabricating evidence!
- **Output Contract (Pydantic style, Page 3.2):**
  ```json
  {
    "evidence_found": true,
    "answer_snippet": "Red Teaming Language Models with Language Models",
    "cited_doc": "Constitutional AI: Harmlessness from AI Feedback",
    "sentence_index": 1,
    "confidence": 0.98
  }
  ```

### Role 3: Synthesis & Bridge Agent (`supervisor.py`)
- **Responsibility:** Receives the typed evidence packets from Reader A and Reader B. Bridges the intermediate entity to formulate the final cohesive answer.
- **Context Hygiene (Prelab 3 Page 1.3):** The Synthesizer receives **only the extracted structured facts** from Readers A and B—never the raw noisy documents!
- **Output:** Combines the citations into `[["Constitutional AI...", 1], ["Red Teaming...", 0]]` and synthesizes the final answer `"Anthropic"`.

### Role 4: Adversarial Critic / Verifier (`workers.py`)
- **Responsibility:** In Week 2, your single agent defended its own mistakes because it wrote the answer (confirmation bias). In Week 3, the Critic is a **separate agent** with an independent system prompt (Prelab 3 Page 2.1 & Page 4.2):
  > *"You are an adversarial peer reviewer. Review the candidate answer and citations. Check whether any citation comes from an irrelevant distractor paper or if the reasoning contains a false premise."*
- **Mitigating Upstream Error Propagation (Prelab 3 Page 2.2 & Page 4.2):**
  - If the Supervisor misinterprets the query, downstream workers can faithfully solve the wrong problem.
  - As taught in the Page 4.2 Activity, the Python orchestrator passes **the original user research question**, the candidate draft, and the source documents into the Critic so it can audit end-to-end alignment and catch decomposition drift!
- **Why this works:** As demonstrated by Du et al. (2023) and Prelab 3 (Page 2.1), independent evaluator agents are substantially more objective and effective at catching distractor traps.

---

## 4. Managing Token Multiplication & Latency (The Prelab 3 Page 2.2 Tradeoff)

In **Prelab 3 (Page 2.2: Token Multiplication, Latency & Error Propagation)**, you learned that every agent boundary introduces real engineering costs:
1. **Token Multiplication:** Multiple agent calls re-send prompts and schemas.
2. **Latency Multiplication:** On the Gemini Free Tier (15 RPM), chaining sequential calls adds a 4-second delay per call (e.g. 4 calls × 4s = 16s per item).

To balance accuracy against latency and rate limits, you must design your architecture within a **strict budget of 3 to 4 API calls per question**:
1. Call 1: Supervisor Decomposer (1 call)
2. Call 2: Reader Subagent A (1 call)
3. Call 3: Reader Subagent B (1 call)
4. Call 4: Synthesis + Critic (1 call)

**Runtime Expectation:**
- Running on all 5 practice queries takes **~75–90 seconds total**.
- Always call the model using `call_gemini` from `utils.gemini_client`. It automatically enforces the 4-second baseline delay (from Prelab 2 Page 3.3) and handles retry backoff.

---

## 5. How to Locally Test & Benchmark Your Multi-Agent System

### Step 1: Run Your Multi-Agent System
Execute the multi-agent pipeline on the practice batch:
```bash
python3 agent_workflows/run.py teams/challenge_w3/<your-team>
```
*(If testing without an API key, it will run in offline mock mode so you can verify data plumbing immediately).*

### Step 2: Evaluate with the Benchmark Harness
Run the autograder against your predictions:
```bash
python3 agent_workflows/benchmark.py --data agent_workflows/data/practice_batch.json --submission predictions_w3.json
```

### Step 3: Compare Your Week 2 vs Week 3 Results!
Compare your score reports side-by-side:

| Dimension | Week 2 (Single-Agent) | Week 3 (Multi-Agent Target) | Why It Improved |
| :--- | :---: | :---: | :--- |
| **1. Answer Correctness (35 pts)** | ~15 / 35 | **~33–35 / 35** | Decomposer resolved both hops independently. |
| **2. Evidence Attribution (30 pts)** | ~10 / 30 | **~28–30 / 30** | Context isolation let readers pinpoint exact sentences. |
| **3. Distractor Rejection (20 pts)** | ~12 / 20 | **~19–20 / 20** | Adversarial critic filtered distractor traps. |
| **4. Contract Integrity (15 pts)** | ~15 / 15 | **~15 / 15** | Maintained structured JSON and verbatim quotes. |
| **Total Composite Score** | **~52 / 100** | **95 – 100 / 100** | **+45 to +50 Point Breakthrough!** |

---

## 6. Submission Checklist & Reflection

When you are ready to submit:
1. Ensure `supervisor.py` and `workers.py` run cleanly without errors.
2. Confirm that `python3 agent_workflows/run.py teams/challenge_w3/<your-team>` generates `predictions_w3.json`.
3. Verify your score using `python3 agent_workflows/benchmark.py` (run.py also scores automatically).
4. **Answer the Reflection Questions** in your submission PR:
   - **Question 1 (Context Isolation vs. Confirmation Bias — Prelab 3 Page 2.1 & Page 4.3):** *Pick one question (e.g. `t4g_001` or `t4g_003`) where your Week 2 single agent failed. Explain specifically how context isolation (Page 1.3 & 2.1) prevented the Reader subagent from being fooled by the distractor documents, and how the Adversarial Critic caught any remaining errors.*
   - **Question 2 (The Multi-Agent Tradeoff & Context Fragmentation — Prelab 3 Page 2.2 & 2.3):** *In Prelab 3 (Page 2.3), Cognition's article ("Don't Build Multi-Agents") argues that multi-agent systems suffer from "context fragmentation" (subagents acting on partial context and making conflicting decisions). Did you observe any handoff errors or decomposition drift between your Supervisor and Reader subagents? How did you use typed Pydantic contracts (Page 3.2) and passing the original question to the Critic (Page 2.2 & 4.2) to prevent it?*
   - **Question 3 (Two-Level Evaluation — Prelab 3 Page 3.3):** *As described on Page 3.3, production systems use two-level evaluation: agent-level unit evals and system-level end-to-end evals. While debugging your pipeline, how did you evaluate whether the Supervisor decomposed the query properly before evaluating the end-to-end benchmark score?*
