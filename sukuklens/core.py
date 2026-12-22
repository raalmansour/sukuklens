"""PDF ingestion, bilingual query normalization, sparse retrieval and evidence-based extraction."""
from dataclasses import dataclass, asdict
from io import BytesIO
import re
import unicodedata

from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Arabic queries are mapped to domain keywords. This is a small dictionary, not a translation model.
FIELDS = {
    "Issuer": ("issuer", "issuing company", "المصدر", "جهة الاصدار", "الشركة المصدرة"),
    "Issue amount": ("issue amount", "issue size", "aggregate nominal amount", "financing amount", "حجم الاصدار", "قيمة الاصدار", "مبلغ التمويل", "قيمة التمويل"),
    "Denomination": ("denomination", "face value", "nominal value per sukuk", "قيمة الصك", "القيمة الاسمية", "فئة الصك"),
    "Issue date": ("issue date", "issuance date", "تاريخ الاصدار"),
    "Maturity date": ("maturity date", "maturity", "redemption date", "تاريخ الاستحقاق", "الاستحقاق"),
    "Annual distribution rate": ("annual distribution rate", "profit rate", "annual return", "periodic distribution rate", "نسبة العائد", "معدل الربح", "العائد السنوي", "نسبة الربح"),
    "Distribution frequency": ("distribution frequency", "payment frequency", "how often", "توزيع الارباح", "دورية التوزيع", "وتيرة التوزيع", "متى توزع"),
    "Structure": ("structure", "sukuk type", "صيغة الصكوك", "نوع الصك", "هيكل الصك"),
    "Use of proceeds": ("use of proceeds", "purpose", "use of funds", "الغرض", "استخدام المتحصلات", "استخدام الاموال"),
    "Credit rating": ("credit rating", "تصنيف ائتماني", "التصنيف الائتماني"),
    "Risk factors": ("risk factors", "risks", "risk", "المخاطر", "مخاطر"),
}
LABELS = {k: tuple(dict.fromkeys((k, *v))) for k, v in FIELDS.items()}

def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    text = re.sub("[أإآٱ]", "ا", text).replace("ى", "ي").replace("ة", "ه")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())

def field_for(question):
    normalized = f" {normalize(question)} "
    matches = []
    for field, aliases in LABELS.items():
        for alias in aliases:
            token = normalize(alias)
            if f" {token} " in normalized:
                matches.append((len(token), field))
    return max(matches, default=(0, None))[1]

def expand_query(question):
    field = field_for(question)
    return question if not field else question + " " + field + " " + " ".join(LABELS[field][:3])

@dataclass(frozen=True)
class Chunk:
    page: int
    text: str
    chunk_id: str

def parse_pdf(data: bytes, max_pages=40):
    if len(data) > 10 * 1024 * 1024:
        raise ValueError("PDFs must be 10 MB or smaller.")
    if not data.startswith(b"%PDF"):
        raise ValueError("Upload a valid PDF file.")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("Password-protected PDFs are not supported.")
    if len(reader.pages) > max_pages:
        raise ValueError(f"Use a PDF with {max_pages} pages or fewer.")
    pages = [(i+1, p.extract_text() or "") for i, p in enumerate(reader.pages)]
    if not any(t.strip() for _, t in pages):
        raise ValueError("No readable text found. Scanned PDFs need OCR (not included).")
    return pages

def make_chunks(pages, max_chars=700):
    """Preserve page number; avoid splitting ordinary label/value lines."""
    chunks = []
    for page, text in pages:
        lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines() if l.strip()]
        buffer = []
        size = 0
        i = 0
        for line in lines:
            # Very long paragraphs are split with a small word overlap.
            if len(line) > max_chars:
                words = line.split()
                parts=[]; pos=0
                while pos < len(words):
                    end=pos; length=0
                    while end < len(words) and (length + len(words[end]) + 1 <= max_chars or end==pos):
                        length += len(words[end]) + 1; end += 1
                    parts.append(" ".join(words[pos:end]))
                    pos = max(pos+1,end-12) if end < len(words) else end
            else: parts=[line]
            for part in parts:
                if buffer and (size+len(part)>max_chars or len(buffer)>=3):
                    i+=1; chunks.append(Chunk(page,"\n".join(buffer),f"p{page}-c{i}")); buffer=[];size=0
                buffer.append(part);size+=len(part)+1
        if buffer:
            i+=1; chunks.append(Chunk(page,"\n".join(buffer),f"p{page}-c{i}"))
    if not chunks:
        raise ValueError("No readable text found.")
    return chunks

class DocumentIndex:
    def __init__(self, pages, name="document.pdf"):
        self.pages = pages
        self.name = name
        self.chunks = make_chunks(pages)
        corpus = [normalize(c.text) or "empty" for c in self.chunks]
        self.word = TfidfVectorizer(ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b", sublinear_tf=True)
        self.char = TfidfVectorizer(analyzer="char", ngram_range=(2,4), sublinear_tf=True)
        self.word_matrix = self.word.fit_transform(corpus)
        self.char_matrix = self.char.fit_transform(corpus)
        self.fields = extract_fields(pages)

    def retrieve(self, question, k=3, hybrid=True):
        normalized_question = normalize(question)
        summary_terms = (
            "لخص", "ملخص", "شروط الصك",
            "summarize", "summary", "overview"
        )

        if hybrid and any(term in normalized_question for term in summary_terms):
            query = normalize(question + " " + " ".join(FIELDS))
            k = max(k, 12)
        else:
            query = normalize(expand_query(question) if hybrid else question)        
        word_scores = cosine_similarity(self.word.transform([query]), self.word_matrix)[0]
        if hybrid:
            char_scores = cosine_similarity(self.char.transform([query]), self.char_matrix)[0]
            scores = .7 * word_scores + .3 * char_scores
        else:
            scores = word_scores
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        return [{**asdict(self.chunks[i]), "score": round(float(scores[i]),4)}
                for i in ranked[:k] if scores[i] > 0.015]

    def ask(self, question, k=3):
        hits = self.retrieve(question,k)
        field = field_for(question)
        # For an extractive answer, require the exact source line be in a retrieved chunk.
        if field and field in self.fields:
            datum = self.fields[field]
            supporting = next((h for h in hits if h["page"] == datum["page"] and
                               normalize(datum["evidence"]) in normalize(h["text"])), None)
            if supporting:
                return {"status":"answered", "answer":datum["value"], "field":field,
                        "citation":f"[p. {datum['page']}]", "evidence":datum["evidence"],
                        "hits":hits, "mode":"extractive"}
        # Never manufacture answers from merely similar passages.
        return {"status":"not_found","answer":"No verified answer was found in the document.",
                "field":field, "citation":None, "evidence":None, "hits":hits, "mode":"extractive"}

def extract_fields(pages):
    """Conservative label:value extraction; no inferred numbers or calculations."""
    found = {}
    for page, text in pages:
        for line in text.splitlines():
            parts = re.split(r"\s*[:：]\s*",line.strip(),maxsplit=1)
            if len(parts)!=2 or not parts[1].strip():
                continue
            label,value=parts
            match = next((field for field, aliases in LABELS.items()
                          if normalize(label) in {normalize(a) for a in aliases}),None)
            if match and match not in found:
                found[match]={"value": value.strip(),"page":page,"evidence":line.strip()}
    return found
