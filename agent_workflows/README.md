# Weeks 2 & 3 starter kit: agent workflows

| Path | What it is |
|---|---|
| `week2/README.md`, `week2/GUIDE.md` | Week 2: single-agent pipeline (milestones, then the full walkthrough) |
| `week3/README.md`, `week3/GUIDE.md` | Week 3: supervisor plus subagents on the same task |
| `run.py` | runs your team folder on the practice questions and scores it |
| `benchmark.py` | the scorer (the same one used for grading) |
| `utils/gemini_client.py` | Gemini calls with retries, pacing and a response cache |
| `utils/retrieval.py` | `rank_documents()` keyword ranking for routing documents |
| `data/practice_batch.json` | 5 practice questions with labels |

Your code lives in `teams/challenge_w2/<your-team>/` and `teams/challenge_w3/<your-team>/`,
copied from each `_template/`. Don't edit the files in this folder; graders use their own copy.

```
GEMINI_API_KEY=... python3 agent_workflows/run.py teams/challenge_w2/<your-team>
```
