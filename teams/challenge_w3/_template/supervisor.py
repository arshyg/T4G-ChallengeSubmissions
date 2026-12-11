"""
Tech4Good GenAI Division — Challenge 3 Supervisor Orchestrator
Week 3: Multi-Agent Supervisor / Orchestrator Implementation

STUDENT INSTRUCTIONS:
Implement the Supervisor / Orchestrator pipeline that coordinates the subagents:
  1. Decomposes the complex question into atomic sub-queries.
  2. Dispatches ReaderSubagents with isolated document slices.
  3. Synthesizes intermediate evidence into a final answer.
  4. Calls the AdversarialCriticSubagent to filter distractors.
  5. Enforces deterministic citation verification before returning.
"""

import json
import re
from typing import Dict, List, Any
from utils.gemini_client import call_gemini, DEFAULT_MODEL
from workers import ReaderSubagent, AdversarialCriticSubagent
from utils.retrieval import rank_documents


class SupervisorOrchestrator:
    """
    Week 3 Central Coordinator for Multi-Agent Research Synthesis.
    """
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model_name = model_name
        self.reader = ReaderSubagent(model_name=model_name)
        self.critic = AdversarialCriticSubagent(model_name=model_name)

    def decompose_query(self, question: str) -> Dict[str, str]:
        """
        Subagent 1: Decomposes a 2-hop question into two distinct single-hop sub-queries.
        """
        # ==============================================================================
        # TODO: WRITE DECOMPOSER PROMPT
        # ==============================================================================
        prompt = f"""
You are a research question decomposer. Split this 2-hop research question into two simpler sub-questions:
Question: {question}

Return strictly JSON:
{{
  "subquery_1": "First step / entity search query",
  "subquery_2": "Second step / comparison or property query",
  "reasoning_plan": "Brief decomposition explanation"
}}
"""
        raw = call_gemini(prompt, response_json=True, model=self.model_name)
        try:
            clean = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
            return json.loads(clean)
        except Exception:
            return {"subquery_1": question, "subquery_2": question, "reasoning_plan": ""}

    def synthesize_answer(
        self,
        question: str,
        evidence_a: Dict[str, Any],
        evidence_b: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Subagent 3: Combines verified sub-answers into the final cohesive answer.
        """
        # ==============================================================================
        # TODO: WRITE SYNTHESIS PROMPT
        # ==============================================================================
        prompt = f"""
You are a research synthesis agent. Combine the two extracted evidence points to answer the original question.

Original Question: {question}
Evidence 1: {json.dumps(evidence_a)}
Evidence 2: {json.dumps(evidence_b)}

Return strictly JSON:
{{
  "final_answer": "Concise direct answer to the question",
  "reasoning_chain": "How evidence 1 and 2 combine to prove the answer",
  "confidence": 0.95
}}
"""
        raw = call_gemini(prompt, response_json=True, model=self.model_name)
        try:
            clean = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
            return json.loads(clean)
        except Exception:
            return {
                "final_answer": evidence_a.get("answer_snippet", ""),
                "reasoning_chain": "Synthesized from worker outputs",
                "confidence": 0.8
            }

    def solve_research_query(
        self,
        question: str,
        documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Coordinates the multi-agent workflow for a single query.
        """
        # 1. Decompose Query
        plan = self.decompose_query(question)
        subq1 = plan.get("subquery_1", question)
        subq2 = plan.get("subquery_2", question)

        # 2. Context Isolation: give each reader only the few documents relevant to ITS sub-query.
        # rank_documents is a simple keyword baseline. Splitting by position instead (first half /
        # second half) can hand a reader nothing but distractors.
        # TODO (optional): improve routing, e.g. let the model pick documents, and measure the change.
        docs_a = rank_documents(subq1, documents, k=3)
        worker_res_a = self.reader.extract_evidence(subq1, docs_a)

        # 3. Hop 2 depends on hop 1's answer (e.g. the dataset's name), so pass it along.
        hop1 = worker_res_a.get("answer_snippet", "")
        subq2_informed = f"{subq2} (Known from step 1: {hop1})" if hop1 else subq2
        docs_b = rank_documents(subq2_informed, documents, k=3)
        worker_res_b = self.reader.extract_evidence(subq2_informed, docs_b)

        # 4. Synthesize Intermediate Evidence
        synth_res = self.synthesize_answer(question, worker_res_a, worker_res_b)

        # Compile candidate citations
        candidate_citations = []
        if worker_res_a.get("cited_doc"):
            candidate_citations.append([worker_res_a["cited_doc"], worker_res_a.get("sentence_index", 0)])
        if worker_res_b.get("cited_doc"):
            candidate_citations.append([worker_res_b["cited_doc"], worker_res_b.get("sentence_index", 0)])

        # 5. Adversarial Critic Pass (Evaluator-Optimizer)
        critic_res = self.critic.verify_candidate_synthesis(
            original_question=question,
            candidate_answer=synth_res.get("final_answer", ""),
            supporting_evidence=candidate_citations,
            all_documents=documents
        )

        final_citations = critic_res.get("confirmed_evidence", candidate_citations)

        return {
            "final_answer": synth_res.get("final_answer", ""),
            "supporting_evidence": final_citations,
            "reasoning_chain": synth_res.get("reasoning_chain", plan.get("reasoning_plan", "")),
            "confidence": float(synth_res.get("confidence", 0.95))
        }
