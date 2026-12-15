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
    "honeybee_beekeeping_guide.pdf": {
        "title": "Urban Beekeeping Guide - Linden Hill Apiary Club",
        "pages": [
            [
                ("h", "1. Getting started"),
                ("p", "The Linden Hill Apiary Club was founded in 2011 and keeps 46 hives spread across 9 rooftop sites in the city. New members must complete a 14-hour introductory course before they are allowed to open a hive without supervision. The course fee is 85 euros and includes a veil, gloves and a hive tool."),
                ("p", "The club recommends the Carniolan honeybee (Apis mellifera carnica) for urban sites because it is gentle, winters in small clusters and builds up quickly in spring. Members are advised not to place hives closer than 4 metres to a public footpath, and the hive entrance should face south-east so the colony warms up early in the morning."),
                ("p", "Every rooftop site has a water source within 30 metres. Bees need water to cool the hive on hot days and to dilute stored honey for feeding larvae. A shallow tray with stones or floating corks prevents bees from drowning."),
            ],
            [
                ("h", "2. Seasonal calendar"),
                ("table", [
                    ["Month", "Main task", "Inspection interval"],
                    ["March", "First inspection, check queen and stores", "every 14 days"],
                    ["May", "Swarm prevention, add supers", "every 7 days"],
                    ["July", "Main honey harvest", "every 10 days"],
                    ["September", "Varroa treatment with oxalic acid", "every 14 days"],
                    ["November", "Winter check, mouse guards", "once a month"],
                ]),
                ("p", "In 2025 the club harvested 612 kilograms of honey, an average of 13.3 kilograms per hive. The rooftop at Mill Street 22 produced the most, 71 kilograms from four hives, mostly from nearby lime trees."),
                ("p", "Swarming is the main risk in May. If an inspection finds more than three capped queen cells, members must call the swarm coordinator, Petra Vondrak, on the club hotline before taking any action."),
            ],
            [
                ("h", "3. Varroa mite control"),
                ("p", "The varroa mite is the most serious pest for honeybees. The club counts mites with a sugar roll test: about 300 bees are shaken in powdered sugar and the mites that fall out are counted. A count above 9 mites per 300 bees in August means the colony must be treated immediately."),
                ("p", "Treatment uses oxalic acid trickled between the frames when the colony has no brood, usually in late November or early December. Formic acid strips may be used in late summer, but only when the outside temperature stays below 29 degrees Celsius for the whole week."),
            ],
        ],
    },
    "volcano_field_report.pdf": {
        "title": "Field Report: Mount Keral Volcanic Monitoring, Season 2025",
        "pages": [
            [
                ("h", "Summary"),
                ("p", "Mount Keral is a stratovolcano with a summit elevation of 2,874 metres. Its last confirmed eruption was in 1931, when a lava flow 6.2 kilometres long reached the village of Orvai. The 2025 monitoring season ran from 3 April to 28 September and was led by Dr. Ines Marrow from the Northern Geophysical Institute."),
                ("p", "The team operated 12 seismometers, 4 GPS stations and 2 gas spectrometers. In total 1,184 small earthquakes were recorded during the season, 37 more than in 2024. The largest had a magnitude of 2.9 and occurred on 17 July at a depth of 5.4 kilometres."),
            ],
            [
                ("h", "Gas measurements"),
                ("p", "Sulfur dioxide (SO2) emissions from the summit crater averaged 410 tonnes per day, compared with 380 tonnes per day in 2024. The highest single reading, 690 tonnes per day, was taken on 22 August after a week of heavy rain, which the team believes temporarily sealed and then reopened small vents."),
                ("p", "Carbon dioxide measured at the north flank spring rose by 8 percent. The ratio of carbon dioxide to sulfur dioxide is watched closely because a rising ratio can indicate fresh magma at depth."),
                ("h", "Ground deformation"),
                ("p", "The GPS station KER-3 on the east flank moved upward by 11 millimetres over the season. The other three stations moved by less than 3 millimetres, which is within normal seasonal variation."),
            ],
            [
                ("h", "Recommendations"),
                ("p", "The alert level remains at Yellow (level 2 of 4). The team recommends adding two seismometers on the east flank near KER-3, increasing gas measurements from weekly to twice weekly, and keeping the hiking trail above 2,400 metres closed until the end of the 2026 spring survey. The estimated cost of the extra equipment is 148,000 euros."),
            ],
        ],
    },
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
    "moon_base_orientation.pdf": {
        "title": "Orientation Notes for New Crew - Selene Research Station (fictional)",
        "pages": [
            [
                ("h", "Station basics"),
                ("p", "Selene Research Station is a fictional training scenario used in this document. The station is located near the Shackleton crater rim and houses a crew of 8 for rotations of 120 days. It is made up of five modules: Habitat, Lab, Greenhouse, Workshop and Airlock."),
                ("p", "The station's day follows Coordinated Universal Time. Wake-up is at 06:30, the daily briefing is at 07:15 in the Habitat module, and lights dim at 22:00."),
            ],
            [
                ("h", "Greenhouse"),
                ("p", "The greenhouse module grows lettuce, radishes, dwarf tomatoes and strawberries under LED lights for 16 hours a day. In the last rotation it produced 41 kilograms of fresh food. Each crew member must spend at least 3 hours a week on greenhouse duty."),
                ("h", "Safety rules"),
                ("p", "Before any walk outside, two crew members must check each other's suits using the 22-point checklist. Outside walks are limited to 4 hours. If the radiation alarm sounds, the whole crew moves to the storm shelter in the Workshop module within 10 minutes."),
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
