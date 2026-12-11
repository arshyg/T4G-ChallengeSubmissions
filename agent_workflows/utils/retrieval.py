"""
Tech4Good GenAI Division — simple document routing for multi-agent pipelines.

rank_documents() scores each document by how many of the query's content words it
contains and returns the best few. It needs no API call, so routing doesn't cost quota.
It's a deliberately simple baseline: students can replace it (for example, with an LLM
call that picks documents, or embeddings) and measure whether routing improves.
"""

import re
from typing import Any, Dict, List

STOPWORDS = set("""a an and are as at be by did do does for from had has have how in is it its of on or
that the their them these this those to used uses using was were what when where which who whom
whose why with paper papers method model proposed introduced authors study research""".split())


def _words(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS and len(w) > 1]


def rank_documents(query: str, documents: List[Dict[str, Any]], k: int = 3) -> List[Dict[str, Any]]:
    """The k documents whose title and sentences share the most content words with the query."""
    query_words = set(_words(query))

    def score(doc: Dict[str, Any]) -> float:
        title_words = set(_words(doc["title"]))
        body_words = set(_words(" ".join(doc["sentences"])))
        # Title matches count double: a document named after the entity is usually the right one.
        return 2 * len(query_words & title_words) + len(query_words & body_words)

    ranked = sorted(documents, key=score, reverse=True)
    return ranked[:k]
