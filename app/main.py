from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import search
from app.answer import ask

#Creates web app
app = FastAPI()

#Shape of the question for validation
class Question(BaseModel):
    question: str

#Sends the index.html to browser
@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

#Return a list of all uploaded documents.
@app.get("/documents")
def documents():
    return sorted({chunk["doc"] for chunk in search.chunks})

#Uploads files, chekcs if they are pdf or docx and if they are already uploaded.
@app.post("/upload")
def upload(files: list[UploadFile]):
    results = []
    for file in files:
        if not file.filename.lower().endswith((".pdf", ".docx")):
            results.append({"name": file.filename, "status": "only PDF and DOCX files are supported"})
            continue
        try:
            added = search.add_document(file.filename, file.file.read())
            results.append({"name": file.filename, "status": "added" if added else "already uploaded"})
        except ValueError as error:
            results.append({"name": file.filename, "status": str(error)})
    return results

#Asks question, if empty return error, otherwise return answer and citations.
@app.post("/ask")
def ask_question(body: Question):
    if not body.question.strip():
        raise HTTPException(400, "Please type a question.")
    return ask(body.question.strip())
