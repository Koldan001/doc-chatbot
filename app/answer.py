from google.genai import types
from pydantic import BaseModel
from rapidfuzz import fuzz

from app.llm import generate
from app.search import search

#Constants for answer generation and citation verification
NOT_FOUND = "I couldn't find this in the uploaded documents."
QUOTE_MARKS = str.maketrans("‘’“”–—", "''\"\"--")
RULES = """You answer questions using only the numbered sources you are given.
- Use only facts stated in the sources. Never use outside knowledge.
- Support every fact with a citation: the source id and a quote copied word for word from that source. Keep each quote short, one sentence or one table row.
- If sources disagree, the rule in the document with the later date (for example a policy update) replaces the older one. Give the current rule, say what it replaced, and cite both.
- Mention conditions, dates and exceptions that change the answer.
- If the sources do not contain the answer, return an empty list of citations.
- Must answer in the same language as the question."""

#JSON schema for answer and citations, validating LLM otuput.
class Citation(BaseModel):
    source_id: int
    quote: str


class Answer(BaseModel):
    answer: str
    citations: list[Citation]


def normalize(text):
    return " ".join(text.translate(QUOTE_MARKS).split())

#Checks if quote is in text, if not fuzzy keeps above 90% match but replaces with real text from source, otherwise none
def verify(quote, text):
    quote, text = normalize(quote), normalize(text)
    start = text.lower().find(quote.lower())
    if start >= 0:
        return text[start:start + len(quote)]
    match = fuzz.partial_ratio_alignment(quote.lower(), text.lower())
    if match.score >= 90:
        return text[match.dest_start:match.dest_end]
    return None

#Searches top 8 chunks for question, builds the prompt, checks the answer and citations and return answer
def ask(question):
    sources = search(question)
    if not sources:
        return {"answer": NOT_FOUND, "citations": []}
    context = "\n\n".join(f"[{source['id']}] {source['doc']}, page {source['page']}\n{source['text']}" for source in sources)
    response = generate(
        f"Sources:\n{context}\n\nQuestion: {question}",
        types.GenerateContentConfig(
            system_instruction=RULES,
            response_mime_type="application/json",
            response_schema=Answer,
            temperature=0,
        ),
    )
    result = Answer.model_validate_json(response.text)

    citations = []
    for citation in result.citations:
        for source in sorted(sources, key=lambda source: source["id"] != citation.source_id): #Cheks first the LLM cited source, if not found checks rest of the sources
            quote = verify(citation.quote, source["text"])
            if quote:
                found = {"doc": source["doc"], "page": source["page"], "estimated": source["estimated"], "quote": quote}
                if found not in citations:
                    citations.append(found)
                break
    #If no citations are found, return a not found answer
    if not citations:
        return {"answer": NOT_FOUND, "citations": []}
    return {"answer": result.answer, "citations": citations}
