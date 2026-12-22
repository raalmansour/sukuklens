"""Create fictional, text-based PDF documents and labeled evaluation questions.
No documents or values belong to a real issuer."""
from pathlib import Path
import json
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor

ROOT=Path(__file__).parent
EXAMPLES=ROOT/"examples"
EXAMPLES.mkdir(exist_ok=True)
DOCS=[
 ("demo_northstar.pdf","Northstar Example Trading",
  "SAR 12,000,000","SAR 1,000","15 Jan 2027","15 Jan 2030","7.20%","Quarterly",
  "Murabaha","Purchase of inventory and working capital","Not rated","Payment delay and counterparty default."),
 ("demo_oasis.pdf","Oasis Example Logistics",
  "SAR 25,000,000","SAR 5,000","01 Feb 2027","01 Feb 2032","8.10%","Semiannual",
  "Ijara","Acquisition of logistics equipment","Not rated","Asset damage and operational disruption."),
 ("demo_cedar.pdf","Cedar Example Manufacturing",
  "SAR 8,000,000","SAR 1,000","10 Mar 2027","10 Mar 2029","6.75%","Monthly",
  "Murabaha","Purchase of manufacturing materials","Not rated","Supply chain disruption and liquidity risk."),
]
questions=[
 ("Who is the issuer?","Issuer",1),("ما قيمة الاصدار؟","Issue amount",1),
 ("What is the denomination?","Denomination",1),("ما تاريخ الاستحقاق؟","Maturity date",2),
 ("What is the annual distribution rate?","Annual distribution rate",2),
 ("ما دورية التوزيع؟","Distribution frequency",2),
 ("What is the use of proceeds?","Use of proceeds",3),
 ("ما نوع الصك؟","Structure",3),
 ("What are the risk factors?","Risk factors",3),
 ("What is the current stock price?","",None),
 ("ما اسم الرئيس التنفيذي؟","",None),
]
def make():
    bench=[]
    for filename, issuer, amount, denom, issued, maturity, rate, freq, structure, purpose, rating, risks in DOCS:
        sections=[
          ("1. Offering overview", [("Issuer",issuer),("Issue amount",amount),("Denomination",denom),("Issue date",issued)]),
          ("2. Distribution and maturity", [("Maturity date",maturity),("Annual distribution rate",rate),("Distribution frequency",freq)]),
          ("3. Structure and disclosures", [("Structure",structure),("Use of proceeds",purpose),("Credit rating",rating),("Risk factors",risks)]),
        ]
        c=canvas.Canvas(str(EXAMPLES/filename),pagesize=A4)
        width,height=A4
        for page,(title,fields) in enumerate(sections,1):
            c.setFillColor(HexColor("#18334a")); c.rect(0,height-100,width,100,fill=1,stroke=0)
            c.setFillColor(HexColor("#ffffff")); c.setFont("Helvetica-Bold",20)
            c.drawString(44,height-50,"FICTIONAL SUKUK TERMS")
            c.setFont("Helvetica",11);c.drawString(44,height-73,"SukukLens demonstration dataset | Not a real offering")
            y=height-146
            c.setFillColor(HexColor("#18334a")); c.setFont("Helvetica-Bold",15);c.drawString(44,y,title)
            y-=44
            c.setFont("Helvetica",11)
            for label,val in fields:
                c.drawString(44,y,f"{label}: {val}");y-=38
            c.setFont("Helvetica",10); c.setFillColor(HexColor("#536477"))
            c.drawString(44,62,"Synthetic educational document. No investment recommendation.")
            c.drawRightString(width-44,42,f"Page {page}");c.showPage()
        c.save()
        fieldvalues={k:v for _,fields in sections for k,v in fields}
        for q,field,page in questions:
            bench.append({"document":filename,"question":q,"expected_page":page,
                          "expected_answer":fieldvalues.get(field),"answerable":bool(field)})
    (EXAMPLES/"benchmark.json").write_text(json.dumps(bench,ensure_ascii=False,indent=2),encoding="utf-8")
if __name__=="__main__": make()
