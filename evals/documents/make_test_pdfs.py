"""Generate small test PDFs with made-up facts for the rag-doc-agent project.

Every document contains specific invented details (codes, figures, names) so you can
check that answers come from the documents and not from the model's own knowledge.
Each "## Page" block becomes its own PDF page, so page sources can be tested too.
"""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle

DOCS = {
    "sourdough_bakery_handbook.pdf": {
        "title": "Staff Handbook - Crumb and Crust Bakery",
        "pages": [
            [
                ("h", "Our starter"),
                ("p", "The bakery's sourdough starter is called 'Old Bruno' and has been kept alive since 2016. It is fed twice a day, at 6:00 and 18:00, with equal weights of rye flour and water at 26 degrees Celsius. Only the head baker, Tomas Lindqvist, may change the feeding ratio."),
                ("p", "If the starter has not doubled within 6 hours after feeding, staff must record it in the starter log and inform the head baker. A backup portion of the starter is dried and stored in the office freezer every first Monday of the month."),
            ],
            [
                ("h", "Country loaf recipe (batch of 20)"),
                ("table", [
                    ["Ingredient", "Amount", "Baker's %"],
                    ["Bread flour", "9.0 kg", "90%"],
                    ["Whole wheat flour", "1.0 kg", "10%"],
                    ["Water", "7.6 kg", "76%"],
                    ["Starter", "2.0 kg", "20%"],
                    ["Salt", "0.22 kg", "2.2%"],
                ]),
                ("p", "Bulk fermentation takes about 4 hours at 25 degrees Celsius with four sets of stretch and folds in the first two hours. Shaped loaves are retarded overnight in the cold room at 4 degrees Celsius for 12 to 16 hours. Loaves are baked at 250 degrees Celsius for 20 minutes with steam and then 22 minutes at 230 degrees Celsius without steam."),
            ],
            [
                ("h", "Opening hours and shifts"),
                ("p", "The shop is open Tuesday to Sunday from 7:00 to 15:00 and closed on Mondays. Morning bakers start at 3:30. Each shift has a paid 30-minute break. Staff receive one free loaf per shift and a 25 percent discount on all products."),
                ("p", "Allergen labels must list wheat, rye, sesame and nuts. The seeded rye loaf contains sesame and sunflower seeds and must always be placed on the separate shelf on the left side of the counter."),
            ],
        ],
    },
    "project_heron_launch_plan.pdf": {
        "title": "Project Heron - Product Launch Plan",
        "pages": [
            [
                ("h", "Overview"),
                ("p", "Project Heron is the launch of a smart water bottle that tracks how much the user drinks and reminds them through a phone app. The launch date is 14 April 2027 in Germany, Austria and Czechia. The project owner is Lena Hoffmann and the total launch budget is 420,000 euros."),
                ("p", "The bottle will sell for 49 euros. The target for the first six months is 18,000 units sold, with at least 35 percent of buyers activating the companion app within the first week."),
            ],
            [
                ("h", "Budget breakdown"),
                ("table", [
                    ["Item", "Amount (EUR)"],
                    ["Online advertising", "165,000"],
                    ["Influencer partnerships", "90,000"],
                    ["Retail displays", "70,000"],
                    ["Launch event in Vienna", "55,000"],
                    ["Contingency", "40,000"],
                ]),
                ("p", "The contingency of 40,000 euros may only be used with written approval from the finance director, Marek Dusek."),
            ],
            [
                ("h", "Risks"),
                ("p", "The main risk is a delay in the second production batch from the factory in Brno, which would leave only 6,000 units available on launch day. A second risk is the battery certification, which is expected on 2 February 2027. If certification slips beyond 1 March 2027, the launch will move to 12 May 2027."),
            ],
        ],
    },
    "project_otter_launch_plan.pdf": {
        "title": "Project Otter - Product Launch Plan",
        "pages": [
            [
                ("h", "Overview"),
                ("p", "Project Otter is the launch of a foldable kayak paddle made from recycled carbon fibre. The launch date is 3 June 2027 in Slovakia, Poland and Hungary. The project owner is Jakub Novak and the total launch budget is 260,000 euros."),
                ("p", "The paddle will sell for 129 euros. The target for the first six months is 4,500 units sold, mostly through outdoor shops and the company website."),
            ],
            [
                ("h", "Budget breakdown"),
                ("table", [
                    ["Item", "Amount (EUR)"],
                    ["Outdoor shop partnerships", "95,000"],
                    ["Online advertising", "80,000"],
                    ["Demo days at lakes", "45,000"],
                    ["Product photography", "15,000"],
                    ["Contingency", "25,000"],
                ]),
                ("p", "Demo days will be held at six lakes, starting at Liptovska Mara on 6 June 2027."),
            ],
            [
                ("h", "Risks"),
                ("p", "The main risk is the supply of recycled carbon fibre from the Gdansk supplier, which has a lead time of 10 weeks. A second risk is weak demand if the summer is cold and rainy; in that case the online advertising budget will be cut by 30 percent and moved to the autumn season."),
            ],
        ],
    },
}

styles = getSampleStyleSheet()


def build(path: Path, doc: dict) -> None:
    pdf = SimpleDocTemplate(str(path), pagesize=A4, title=doc["title"],
                            leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    story = [Paragraph(doc["title"], styles["Title"]), Spacer(1, 0.4 * cm)]
    for i, page in enumerate(doc["pages"]):
        if i:
            story.append(PageBreak())
        for kind, content in page:
            if kind == "h":
                story.append(Paragraph(content, styles["Heading2"]))
            elif kind == "p":
                story.append(Paragraph(content, styles["BodyText"]))
                story.append(Spacer(1, 0.25 * cm))
            elif kind == "table":
                t = Table(content, hAlign="LEFT")
                t.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]))
                story += [t, Spacer(1, 0.4 * cm)]
    pdf.build(story)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "test_pdfs")
    out.mkdir(parents=True, exist_ok=True)
    for name, doc in DOCS.items():
        build(out / name, doc)
        print("wrote", out / name)
