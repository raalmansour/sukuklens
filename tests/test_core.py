import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from sukuklens.core import DocumentIndex, parse_pdf, field_for
from app import app
from evaluate import evaluate

ROOT=Path(__file__).resolve().parents[1]
class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=(ROOT/"examples/demo_northstar.pdf").read_bytes()
        cls.idx=DocumentIndex(parse_pdf(cls.data))
    def test_pdf_pages(self):
        self.assertEqual(len(self.idx.pages),3)
    def test_arabic_query(self):
        ans=self.idx.ask("ما تاريخ الاستحقاق؟")
        self.assertEqual(ans["answer"],"15 Jan 2030")
        self.assertEqual(ans["citation"],"[p. 2]")
    def test_bilingual_alias(self):
        self.assertEqual(field_for("ما حجم الإصدار؟"),"Issue amount")
    def test_unsupported_abstains(self):
        self.assertEqual(self.idx.ask("Who is the CEO?")["status"],"not_found")
    def test_no_inferred_rate(self):
        self.assertEqual(DocumentIndex([(1,"A fictional issuer with no explicit rate.")]).ask("What is the profit rate?")["status"],"not_found")
    def test_invalid_pdf(self):
        with self.assertRaises(ValueError): parse_pdf(b"not pdf")
    def test_benchmark(self):
        m=evaluate()
        self.assertGreaterEqual(m["hybrid_tfidf"]["hit_at_3"],m["word_tfidf"]["hit_at_3"])
        self.assertEqual(m["questions"],33)
    def test_api_workflow(self):
        with TestClient(app) as api:
            self.assertEqual(api.get("/").status_code,200)
            r=api.post("/api/examples/demo_northstar.pdf")
            self.assertEqual(r.status_code,200)
            doc=r.json()["document_id"]
            ans=api.post("/api/ask",json={"document_id":doc,"question":"What is the denomination?"}).json()
            self.assertEqual(ans["answer"],"SAR 1,000")
            self.assertEqual(api.post("/api/ask",json={"document_id":doc,"question":"issuer","mode":"llm"}).status_code,400)
            self.assertEqual(api.post("/api/upload",files={"file":("bad.pdf",b"bad","application/pdf")}).status_code,400)
            self.assertEqual(api.post("/api/upload",files={"file":("new.pdf",self.data,"application/pdf")}).status_code,200)
if __name__=="__main__":unittest.main()
