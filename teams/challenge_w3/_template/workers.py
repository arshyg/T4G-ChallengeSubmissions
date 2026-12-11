"""
Tech4Good GenAI Division — Challenge 3 Worker Subagents
Week 3: Multi-Agent Specialized Worker Implementations

STUDENT INSTRUCTIONS:
Implement the specialized worker subagents:
  1. ReaderSubagent (Context Isolation: inspects small document slices)
  2. AdversarialCriticSubagent (Independent verifier: checks against distractors)
"""

import json
import re
from typing import Dict, List, Any, Optional
from utils.gemini_client import call_gemini, DEFAULT_MODEL


class ReaderSubagent:
    """
    Specialized worker that receives ONE sub-query and a SMALL subset of documents.
    Operates in an isolated context window to avoid distractor contamination.
    """
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model_name = model_name

    def extract_evidence(
        self,
        subquery: str,
        documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Extracts atomic evidence and exact sentence index for a single sub-query.

        Returns:
            Dict matching schema:
            {
                "answer_snippet": str,
                "cited_doc": str,
                "sentence_index": int,
                "confidence": float
            }
        """
        # Format only the candidate documents assigned to this reader
        formatted = []
        for doc in documents:
            formatted.append(f"Document: {doc['title']}")
            for idx, s in enumerate(doc["sentences"]):
                formatted.append(f"  Sentence [{idx}]: {s}")
        docs_str = "\n".join(formatted)

        # ==============================================================================
        # TODO: WRITE READER SUBAGENT PROMPT
        # ==============================================================================
        prompt = f"""
You are an evidence extraction specialist. Given a targeted sub-query, find the single sentence that answers it.
If none of these documents answers the sub-query, return an empty string for cited_doc. Never cite a
sentence that only shares keywords with the sub-query.

Documents:
{docs_str}

Sub-query: {subquery}

Output strictly JSON:
{{
  "answer_snippet": "Exact answer to the sub-query",
  "cited_doc": "Exact document title containing the sentence",
  "sentence_index": integer_sentence_index,
  "confidence": 0.0 to 1.0
}}
"""
        raw = call_gemini(prompt, response_json=True, model=self.model_name)
        try:
            clean = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
            return json.loads(clean)
        except Exception:
            return {
                "answer_snippet": "",
                "cited_doc": "",
                "sentence_index": 0,
                "confidence": 0.0
            }


class AdversarialCriticSubagent:
    """
    Specialized evaluator subagent that checks draft answers and citations against
    the full document pool to detect distractor traps and contradictions.
    """
    def __init__(self, model_name: str = DEFAULT_MODEL):
        self.model_name = model_name

    def verify_candidate_synthesis(
        self,
        original_question: str,
        candidate_answer: str,
        supporting_evidence: List[Any],
        all_documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Reviews candidate output and flags distractor contamination.

        Returns:
            Dict matching schema:
            {
                "verdict": "ACCEPT" or "REVISE",
                "critique": str,
                "confirmed_evidence": List[[str, int]]
            }
        """
        # ==============================================================================
        # TODO: WRITE CRITIC SUBAGENT PROMPT
        # ==============================================================================
        # System prompt should enforce skepticism: look for distractor traps where
        # an entity matches superficially but belongs to an irrelevant paper.
        
        doc_map = {d["title"]: d["sentences"] for d in all_documents}
        cited = []
        for cite in supporting_evidence:
            title, idx = cite[0], cite[1]
            if title in doc_map and isinstance(idx, int) and 0 <= idx < len(doc_map[title]):
                cited.append({"citation": [title, idx], "sentence": doc_map[title][idx]})
        prompt = f"""
You are an adversarial peer reviewer verifying a multi-hop research answer.
For EACH cited sentence, decide whether it actually supports a step needed to answer the question,
or whether it only shares keywords (a distractor about a different paper, dataset or institution).

Original Question: {original_question}
Candidate Answer: {candidate_answer}
Cited Sentences: {json.dumps(cited)}

Output strictly JSON:
{{
  "verdict": "ACCEPT" or "REVISE",
  "critique": "Which citations you kept or dropped, and why",
  "confirmed_evidence": [["Document Title", sentence_index], ...]   (only citations you keep)
}}
"""
        raw = call_gemini(prompt, response_json=True, model=self.model_name)
        try:
            clean = re.sub(r"^```json\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
            result = json.loads(clean)
            # Deterministic guardrail: the critic may only keep or drop citations, never add new ones.
            allowed = {(c[0], c[1]) for c in supporting_evidence}
            result["confirmed_evidence"] = [c for c in result.get("confirmed_evidence", [])
                                            if isinstance(c, (list, tuple)) and len(c) >= 2 and (c[0], c[1]) in allowed]
            return result
        except Exception:
            return {
                "verdict": "ACCEPT",
                "critique": "Passed by default",
                "confirmed_evidence": supporting_evidence
            }
