# Week 2 Challenge: Single-Agent Research Synthesis
**Student Assignment Guide & Problem Specification**
**Tech4Good Lab — GenAI Division (Week 2)**

---

## 1. The Problem Space: AI for Scientific Literature Verification

Welcome to the Week 2 Challenge! As part of the Tech4Good research lab, one of the most critical skills you will need when joining an active research team is the ability to navigate, synthesize, and rigorously verify claims across complex academic literature.

In active research, questions rarely have answers neatly printed in a single paper. Instead, discovering answers requires **multi-hop synthesis**:
- Finding a method described in Paper A...
- Tracing how it was adapted or evaluated in Paper B...
- Combining those findings while ignoring dozens of tangentially related "distractor" papers that share similar keywords, author names, or conference tracks.

### The Real-World Failure Mode
When researchers try to use generic LLMs (like ChatGPT or basic RAG) to summarize literature, the models frequently hallucinate or get misled by distractor papers. They cite sentences that do not actually support the conclusion, or they get confused when two different papers study the same topic using different datasets.

**Your Mission Across Weeks 2 & 3:**
You will build an autonomous system that takes a complex multi-hop research question and a 10-document dossier, and outputs:
1. The **exact, verified answer**.
2. The **exact sentence-level citations** that prove the answer.
3. A **step-by-step reasoning chain**.

### The Week 2 Constraint: The Single-Agent Runtime Loop
In Week 2, you are constrained to solving this problem using a **Single-Agent Workflow** hosted in Python:
- As explained in **Prelab 2 (Page 1.1 & 1.2)**, the LLM itself is a **stateless HTTP endpoint** with zero memory. Your Python script is the **host runtime** that manages state, loops, and validation across turns.
- All reasoning must occur within **one agent context window**.
- You may use the techniques covered in **Prelab 2**:
  1. **Prompt Engineering & System Instructions** (Page 1.2 & Page 3.1)
  2. **In-Agent Verification Loops** (Page 1.3 & Page 2.2)
  3. **Deterministic Python Guardrails** (Page 3.2)
  4. **Pacing and Rate-Limit Handling** (Page 3.3)
- You **cannot** spawn multiple subagents or separate context windows yet (save that for Week 3!).

> [!NOTE]
> **Why the 50% Ceiling is Intentional:**
> In **Prelab 2 (Module 2: Deep Dive)**, you learned about the three failure modes of single-context architectures:
> 1. **Attention Dilution & "Lost in the Middle" (Page 2.1):** When 10 documents are stuffed into a single prompt, competing key-value vectors distract self-attention, especially when distractor documents share entity names and keywords with the gold documents.
> 2. **Confirmation Bias in Self-Critique Loops (Page 2.2):** When the same LLM instance re-reads its own draft inside the same context, it rationalizes its initial choice rather than catching errors.
> 3. **The Grounding Trap (Page 4.3 Reflection):** A quote can be 100% verbatim from the text yet still support an entirely incorrect conclusion if it came from an adversarial distractor!
>
> You will discover that no matter how much you optimize your single-agent prompt, your score will hit a wall around **~45–55 / 100 points**. 
> **Do not panic! This is the core pedagogical insight of the curriculum.** In Week 3, you will use multi-agent context isolation to break through to **90–100 / 100 points**.

---

## 2. Understanding Your Data

The practice dataset is located at [`data/practice_batch.json`](../data/practice_batch.json). It contains 5 multi-hop research queries.

### The Structure of Each Sample
Each sample in the dataset is a JSON object with this structure:

```json
{
  "id": "t4g_001",
  "type": "bridge",
  "question": "Which institution developed the open-source dataset used to evaluate the model proposed by the authors of 'Constitutional AI'?",
  "gold_answer": "Anthropic",
  "gold_supporting_facts": [
    ["Constitutional AI: Harmlessness from AI Feedback", 1],
    ["Red Teaming Language Models with Language Models", 0]
  ],
  "documents": [ ... 10 documents ... ]
}
```

### Deconstructing the 10-Document Dossier
For every question, your agent receives a list of **10 documents**. Each document has a `title` and a list of `sentences` (indexed from 0):

```
Dossier (10 Documents):
├── [Gold Doc 1] "Constitutional AI: Harmlessness from AI Feedback"
│    ├── Sentence [0]: "As AI systems become more capable..."
│    ├── Sentence [1]: "We evaluate our harmlessness models using the red teaming dataset published in 'Red Teaming Language Models with Language Models'."  <-- [HOP 1]
│    └── Sentence [2]: "The constitutional approach relies on self-critique..."
│
├── [Gold Doc 2] "Red Teaming Language Models with Language Models"
│    ├── Sentence [0]: "This benchmark dataset was developed and released by researchers at Anthropic in 2022 to probe model vulnerabilities."  <-- [HOP 2]
│    └── ...
│
└── [8 Distractor Docs] (Designed to confuse the agent)
     ├── "Direct Preference Optimization: Your Language Model is Secretly a Reward Model"
     │    └── Sentence [2]: "The benchmark evaluations rely on paired preference datasets from Anthropic and UltraFeedback."
     │        (Trap: mentions Anthropic and evaluation datasets, but for DPO, not Constitutional AI!)
     ├── "Constitutional Law and Algorithmic Governance"
     │    └── (Trap: mentions 'Constitutional', but focuses on legal administrative law at Harvard!)
     └── ...
```

### Why Distractors Trick Single Agents
Notice what happens when an LLM reads all 10 documents at once:
1. **Lexical Overlap:** The question asks about an "open-source dataset" and "Constitutional AI". The distractor paper for DPO mentions "Anthropic" and "preference datasets". A single prompt often latches onto the wrong paper.
2. **Missing the Bridge:** To get the right answer, the agent must execute **two hops**:
   - **Hop 1:** Read *Constitutional AI* $\rightarrow$ realize it evaluates using the dataset from *Red Teaming Language Models with Language Models*.
   - **Hop 2:** Read *Red Teaming Language Models with Language Models* $\rightarrow$ discover it was developed by *Anthropic*.
3. When both hops live in a crowded context window of 10 documents, single agents frequently drop one of the hops or cite a sentence from a distractor.

---

## 3. Designing Your Single-Agent Solution

You will build your agent inside [`teams/challenge_w2/<your-team>/agent.py`](../../teams/challenge_w2/_template/agent.py). Work through three progressive milestones:

### Milestone 1: The Monolithic Prompt
Apply the fundamentals from **Prelab 2 (Page 1.1–1.3 & Page 3.1)**:
In `SingleAgentResearcher.solve_research_query()`, format the 10 documents and write a comprehensive prompt:
- Instruct the model to reason step-by-step.
- Require it to produce strictly valid JSON matching the required schema:
  ```json
  {
    "final_answer": "Concise direct answer string",
    "supporting_evidence": [["Document Title A", 1], ["Document Title B", 0]],
    "reasoning_chain": "Step-by-step reasoning connecting the evidence",
    "confidence": 0.95
  }
  ```
- *Expected Score:* ~30–35 / 100. (Observe how attention dilution from Page 2.1 causes the model to grab decoy sentences from distractor documents).

### Milestone 2: Adding an In-Agent Verification Loop
Apply the loop patterns from **Prelab 2 (Page 1.3 & Page 2.2)**:
1. Call Gemini to generate a draft.
2. Inspect the draft:
   - Does it cite at least 2 distinct documents?
   - Does the answer directly address the question?
3. If criteria fail, re-prompt the model within the loop (up to `max_retries = 2` as taught on Page 2.2):
   > *"Your previous draft cited [Doc X], but that document does not explain where the dataset originated. Re-read the dossier and revise your citations."*
- *Expected Score:* Increases to ~42–48 / 100.
- *Notice:* As demonstrated in **Prelab 2 (Page 2.2 Quick Check)**, the agent exhibits confirmation bias—it defends its original mistake rather than independently challenging it because the draft lives inside its prior context window.

### Milestone 3: Deterministic Quote Verification
Apply the hard guardrail pattern from **Prelab 2 (Page 3.2 & Page 3.3)**:
- *"If you can write a unit test for a check, write it in Python—never ask the LLM to judge it."*
- Call the provided `verify_citations_exist(citations, documents)` function in Python.
- Confirm that the cited sentence index actually exists and isn't out of bounds, and let `agent_workflows/utils/gemini_client.py` handle pacing and retries (Page 3.3).
- *Expected Score:* Secures a full 15/15 on Contract Integrity, bringing your total score to **~48–55 / 100**.

---

## 4. How to Locally Test & Benchmark Your Agent

### Step 1: Environment Setup
Make sure you are in the repository root:
```bash
cd genai-rebuild

# (Optional) Set your Gemini API key if testing with live models:
export GEMINI_API_KEY="your-gemini-api-key"
```
*(If you do not have an API key set, the code will automatically run in offline mock mode so you can verify syntax and formatting with zero friction).*

### Step 2: Run Your Agent on the Practice Batch
Execute your agent against the 5 practice queries:
```bash
python3 agent_workflows/run.py teams/challenge_w2/<your-team>
```
This generates `predictions_w2.json`.

### Step 3: Grade Your Predictions with the Benchmark
Run the objective evaluation harness:
```bash
python3 agent_workflows/benchmark.py --data agent_workflows/data/practice_batch.json --submission predictions_w2.json
```

### Understanding Your Benchmark Output
The benchmark evaluates your predictions across 4 objective dimensions (100 points total):

```
========================================================================
 EVALUATION REPORT — TECH4GOOD EVALUATION HARNESS
========================================================================
 OVERALL COMPOSITE SCORE:  52.50 / 100.00
------------------------------------------------------------------------
 1. Answer Correctness & F1:           15.50 / 35.0 pts
    - Exact Match (EM): 20.0%
    - Token-level F1:   54.0%
 2. Evidence Attribution (P/R/F1):     10.00 / 30.0 pts
    - Precision: 50.0%
    - Recall:    30.0%
    - F1:        33.3%
 3. Distractor Rejection (Robustness): 12.00 / 20.0 pts
    - Contamination Rate: 40.0%
 4. Contract & Verbatim Integrity:    15.00 / 15.0 pts
========================================================================
```

- **Answer Correctness (35 pts):** Token-level overlap and exact string match with ground-truth answers.
- **Evidence Attribution (30 pts):** Precision, recall, and F1 of cited sentence indices vs gold supporting facts.
- **Distractor Rejection (20 pts):** Penalizes your score if any cited sentences come from the 8 distractor documents.
- **Contract & Verbatim Integrity (15 pts):** Verifies schema adherence and checks that cited lines exist in the text.

---

## 5. Submission Checklist & Reflection

When you are ready to submit:
1. Ensure your code in `agent.py` runs without errors.
2. Confirm that running `python3 agent_workflows/run.py teams/challenge_w2/<your-team>` produces a valid `predictions_w2.json`.
3. Verify your score using `python3 agent_workflows/benchmark.py` (run.py also scores automatically).
4. **Answer the Reflection Questions** in your submission PR:
   - **Question 1 (Confirmation Bias & Attention Dilution):** *Review your per-sample errors in `predictions_w2.json`. Why did your single-agent self-verification loop fail to catch when a distractor paper misled the agent? Connect this to the concepts of "Attention Dilution" (Page 2.1) and "Confirmation Bias" (Page 2.2).*
   - **Question 2 (The Verbatim Grounding Trap):** *In Prelab 2 (Page 4.3 Wrap-Up Reflection), you were asked: "How can a quote be 100% verbatim yet lead to an incorrect conclusion?" Did your deterministic quote checker catch any distractor citations that were 100% verbatim quotes from the text? Why can deterministic Python assertions verify syntax and grounding, but not semantic relevance?*
