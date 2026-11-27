# Document Chatbot

User can upload documents in pdf or docx format and ask chatbot about its content. Every answer comes with the exact quote, document and page where it was found on, or clear not found. App accepts one or more documents at once.

## How to run

Requirements: Python 3.12 and a Gemini API key (free at https://aistudio.google.com/apikey).

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

On Mac or Linux use `source .venv/bin/activate` instead of the second command and `cp` instead of `copy`.

Open `.env` and paste your key after `GEMINI_API_KEY=`. Then start the app:

```
uvicorn app.main:app
```

Its accessible through http://localhost:8000 in the browser, upload the desired documents and ask questions.

Every uploaded document is saved in the 'data' folder, they are accessible even after a restart. To start fresh, delete the 'data' folder.


## How it works

1. **Reading:** PDFs are read page by page with PyMuPDF, DOCX files with python-docx. Tables are read row by row, so that every value keeps its column name. Pages that are only a scanned image are sent to Gemini to read the text with OCR.
2. **Chunking:** text is split into chunks of around 1000 characters, with a 150 characters overlap between them. Chunk is fixed only for 1 page, so that the page in the citation is always exact.
3. **Search:** each question is searched by meaning(Gemini embeddings) and by exact keyword (BM25). They are both combined into one rank with RRF(Reciprocal rank fusion) and the top 8 chunks are only used.
4. **Answer:** Gemini gets only chunks and must answer with short quotes in JSON. If we have conflict between two documents, newer one wins and answer says what changed.
5. **Quote check:** the code checks each quote againts the real text. Exact match is kept, close match (>= 90%) is replaced with real text and anything else is removed.
6. **Not found:** if no quote is left after check, app answers that it couldn't find in the documents, instead of guessing.

## Decisions and trade offs

- **DOCX pages:** a DOCX file has no fixed pages, Word does calculation on screen from fonts and paper size. If Word saved page markers in file, I use them, if not the page is estimated and marked with "estimated". Exact quote is always shown, so the text can be found with search(Ctrl + F)
- **Newer documents override older ones:** policy update changes rules from the handbook and the travel policy, so the answer always gives the newest rules and cites from both documents.
- **No vector databse:** Currently for handful of documents, keeping the index in memory and saving it to two files is fast and needs no additional and extra setup, for thousands of documents I would use a vector database.
- **Gemini flash-lite:** free tier allows 500 requests per day and flash model 20. Tested both and got the same accuracy, and the quote check protects the answers anyway.
- **Retries and a backup model:** free model is often busy or rate limited, so requests are retried with waiting time. Cascade made for a second model, its used if the first one fails.
- **Duplicates:** same file uploaded twice is detected by its hash and it is not indexed again.

## Evaluation

'eval/questions.json' has 18 test questions that are label, they have expected document, page and answer. They cover tricky parts of the test documents: scanned page, rules changed by policy update, tables, DOCX file, a questions that needs multiple documents, a question in Serbian and one question that is not in the documents.

Run it after uploading the 4 documents:

```
python -m eval.run_eval
```

Current result: retrieval 17/17 , citations 17/17, answers 18/18. Did additional tests including an 88-page document (EU GDPR) and scored 5/5 for answers and exact pages.

## Limitations and what i would do with more time

- On the free Gemini tier bigger documents take a few minutes to index because of rate limits.
- Fully scanned PDFs are slow, each page is one Gemini call. Charts and pictures inside text pages arent read.
- More test questions, especially those written from people who did not build the app.
- Re rank of search results, a vector database for many documents, separate documents per user. 
