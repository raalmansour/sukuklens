from pathlib import Path
import uuid
import json
from collections import OrderedDict

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sukuklens.core import parse_pdf, DocumentIndex
from sukuklens import llm

ROOT=Path(__file__).parent
app=FastAPI(title="SukukLens",version="1.0.0")
app.mount("/assets",StaticFiles(directory=ROOT/"web"),name="assets")
documents=OrderedDict()
MAX_DOCUMENTS=8
LIMIT=10 * 1024 * 1024

class Question(BaseModel):
    document_id:str
    question:str=Field(min_length=1,max_length=400)
    mode:str="extractive"
    allow_external:bool=False

def index(data,name):
    try:
        idx=DocumentIndex(parse_pdf(data),Path(name).name)
    except Exception as ex:
        raise HTTPException(400,str(ex) if isinstance(ex,ValueError) else "Could not read this PDF.")
    if len(documents)>=MAX_DOCUMENTS:documents.popitem(last=False)
    docid=uuid.uuid4().hex
    documents[docid]=idx
    return {"document_id":docid,"name":idx.name,"pages":len(idx.pages),"chunks":len(idx.chunks),
            "fields":idx.fields,"fictional":idx.name.startswith("demo_")}

@app.get("/",response_class=HTMLResponse)
def main():return (ROOT/"web/index.html").read_text(encoding="utf-8")

@app.get("/api/info")
def info():
    return {"llm_ready":llm.configured(),"examples":sorted(p.name for p in (ROOT/"examples").glob("*.pdf"))}

@app.post("/api/examples/{name}")
def example(name:str):
    allowed={p.name:p for p in (ROOT/"examples").glob("*.pdf")}
    if name not in allowed:raise HTTPException(404,"Example not found.")
    return index(allowed[name].read_bytes(),name)

@app.post("/api/upload")
async def upload(file:UploadFile=File(...)):
    data=await file.read(LIMIT+1)
    try:
        if len(data)>LIMIT:raise HTTPException(413,"PDF exceeds 10 MB.")
        return index(data,file.filename or "document.pdf")
    finally:await file.close()

@app.post("/api/ask")
def ask(req:Question):
    doc=documents.get(req.document_id)
    if not doc:raise HTTPException(404,"Load your PDF again.")
    if req.mode=="extractive":return doc.ask(req.question)
    if req.mode!="llm":raise HTTPException(400,"Invalid mode.")
    if not req.allow_external:raise HTTPException(400,"Confirm sending excerpts to the LLM service.")
    if not llm.configured():raise HTTPException(503,"Optional LLM is not configured.")
    try:return llm.generate(req.question,doc.retrieve(req.question, k=8))
    except Exception:raise HTTPException(502,"LLM request failed. Check the server API configuration or use offline mode.")

@app.get("/api/metrics")
def metrics():
    path=ROOT/"results/metrics.json"
    return json.loads(path.read_text()) if path.exists() else {}
