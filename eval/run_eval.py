import json
from pathlib import Path

from app.answer import NOT_FOUND, ask
from app.search import search

#Loads test questions
cases = json.loads((Path(__file__).parent / "questions.json").read_text("utf-8"))
#Questions that have an answer in documents.
answerable = [case for case in cases if case["doc"]]
totals = {"retrieval": 0, "citation": 0, "answer": 0}

#Runs all test questions, check if the asnwer is correct, then grades it
for case in cases:
    result = ask(case["question"])
    if case["doc"]: #Chekcs if the page is in top 8, is the citation in answer and if the answer contains the expected words.
        expected = (case["doc"], case["page"])
        retrieval = expected in [(chunk["doc"], chunk["page"]) for chunk in search(case["question"])]
        citation = expected in [(cited["doc"], cited["page"]) for cited in result["citations"]]
        correct = any(text.lower() in result["answer"].lower() for text in case["answer"])
        totals["retrieval"] += retrieval
        totals["citation"] += citation
    else: #If question is not answerable, check if the answer is not found.
        retrieval = citation = None
        correct = result["answer"] == NOT_FOUND
    totals["answer"] += correct
    print(f"{'PASS' if correct else 'FAIL'} | retrieval {retrieval} | citation {citation} | {case['question']}")
    print(f"     {result['answer']}")

#Print scores.
print(f"\nRetrieval: {totals['retrieval']}/{len(answerable)}")
print(f"Citation:  {totals['citation']}/{len(answerable)}")
print(f"Answer:    {totals['answer']}/{len(cases)}")
