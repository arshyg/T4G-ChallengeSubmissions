"""
Tech4Good GenAI Division — Challenge 2 Starter Code
Week 2: Single-Agent Research Synthesis Pipeline

STUDENT INSTRUCTIONS:
Implement your single-agent workflow inside the `solve_research_query` function.
Follow the single-agent constraints in agent_workflows/week2/README.md:
  - All reasoning must occur within a single agent context.
  - You may implement an in-agent self-verification loop (re-reading draft).
  - You should use deterministic Python functions to validate quotes and formatting.
"""

import json
import re
from typing import Dict, List, Any, Tuple
from utils.gemini_client import call_gemini, DEFAULT_MODEL


def verify_citations_exist(
    citations: List[Any],
    documents: List[Dict[str, Any]]
) -> Tuple[bool, List[str]]:
    """
    Deterministic helper: Checks if citations exist verbatim in the document set.
    Returns (is_valid, list_of_errors).
    """
    doc_map = {d["title"]: d["sentences"] for d in documents}
    errors = []
    
    if not isinstance(citations, list):
        return False, ["Citations must be a list of [title, sentence_index] pairs."]
        
    for cite in citations:
        if not isinstance(cite, (list, tuple)) or len(cite) < 2:
            errors.append(f"Invalid citation structure: {cite}")
            continue
        title, idx = cite[0], cite[1]
        if title not in doc_map:
            errors.append(f"Document title not found in dossier: '{title}'")
        elif not isinstance(idx, int) or idx < 0 or idx >= len(doc_map[title]):
            errors.append(f"Sentence index {idx} out of range for document '{title}'")
            
    return (len(errors) == 0), errors


class SingleAgentResearcher:
    """
    Week 2 Single-Agent Implementation.
    """
    def __init__(self, model_name: str = DEFAULT_MODEL, max_retries: int = 2):
        self.model_name = model_name
        self.max_retries = max_retries

    def format_documents(self, documents: List[Dict[str, Any]]) -> str:
        """Helper to format the 10 documents into a numbered dossier string."""
        formatted = []
        for i, doc in enumerate(documents):
            formatted.append(f"--- Document [{i+1}]: {doc['title']} ---")
            for j, sent in enumerate(doc["sentences"]):
                formatted.append(f"  Sentence [{j}]: {sent}")
        return "\n".join(formatted)

    def solve_research_query(
        self,
        question: str,
        documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Processes a single multi-hop research question and dossier using a single agent.

        Args:
            question: The multi-hop research query string.
            documents: List of 10 document dicts, each with 'title' and 'sentences'.

        Returns:
            Dict matching the schema:
            {
                "final_answer": str,
                "supporting_evidence": List[[str, int]],
                "reasoning_chain": str,
                "confidence": float
            }
        """
        formatted_docs = self.format_documents(documents)

        # ==============================================================================
        # TODO: MILESTONE 1 — WRITE YOUR SINGLE-AGENT PROMPT
        # ==============================================================================
        # Design a prompt instructing the LLM to:
        # 1. Read all 10 documents carefully.
        # 2. Answer the multi-hop question concisely.
        # 3. Cite exactly the supporting sentences as [Document Title, Sentence Index] pairs.
        # 4. Output strictly valid JSON matching the required schema.
        
        prompt = f"""
You are a research synthesis agent. Read the following 10 research documents and answer the question.
Some documents are distractors that discuss similar topics or authors but do not answer the question.

{formatted_docs}

Question: {question}

Return your answer strictly as a JSON object with this exact structure:
{{
  "final_answer": "Concise direct answer string",
  "supporting_evidence": [["Document Title", sentence_index_integer], ...],
  "reasoning_chain": "Concise step-by-step reasoning linking the evidence",
  "confidence": 0.0 to 1.0
}}
"""
        # ==============================================================================
        # TODO: MILESTONE 2 — RUN GENERATION WITH IN-AGENT VERIFICATION LOOP
        # ==============================================================================
        # 1. Call the model using call_gemini(prompt, response_json=True).
        # 2. Parse the JSON response.
        # 3. (Optional) Check draft against criteria:
        #    - Did the model cite at least 2 distinct documents?
        #    - Do the citations pass verify_citations_exist()?
        # 4. If invalid, prompt the agent again with its prior draft and error message (up to max_retries).
        
        raw_response = call_gemini(prompt, response_json=True, model=self.model_name)
        
        try:
            # Clean markdown code blocks if present
            clean_text = re.sub(r"^```json\s*|\s*```$", "", raw_response.strip(), flags=re.MULTILINE)
            result = json.loads(clean_text)
        except Exception:
            # Fallback structure if parsing fails
            result = {
                "final_answer": raw_response.strip(),
                "supporting_evidence": [],
                "reasoning_chain": "Failed to parse JSON output",
                "confidence": 0.0
            }

        # ==============================================================================
        # TODO: MILESTONE 3 — DETERMINISTIC VALIDATION & CLEANUP
        # ==============================================================================
        # Use verify_citations_exist to check citation integrity.
        # Ensure all required keys exist and types are correct before returning.
        
        return {
            "final_answer": str(result.get("final_answer", "")),
            "supporting_evidence": result.get("supporting_evidence", []),
            "reasoning_chain": str(result.get("reasoning_chain", "")),
            "confidence": float(result.get("confidence", 0.5))
        }
