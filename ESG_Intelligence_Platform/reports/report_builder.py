"""ESG report with the ten required sections, as PDF and Excel."""
from xml.sax.saxutils import escape
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
import config
from agents.conflicts import find_conflicts
from agents.rag_agent import load_facts
from backend import database as db
from document_processing.metric_extractor import METRICS

GREEN = colors.HexColor("#14532d")

def collect(ctx: dict) -> list[tuple[str, str, list]]:
    """Return sections as (title, note, rows-with-header)."""
    facts, answers = load_facts(), db.query("SELECT * FROM answers WHERE run_id=?", (ctx.get("run_id"),))
    documents = db.query("SELECT * FROM documents")
    conflicts = find_conflicts()
    findings = ctx.get("findings", [])
    gaps = [f for f in findings if f["result"] in ("Missing disclosure", "Potential non-compliance", "Needs review")]

    def performance(category):
        rows = [["Indicator", "Year", "Facility", "Value", "Unit", "Source"]]
        seen = set()
        for f in facts:
            key = (f["metric"], f["year"], f["facility"], f["value"])
            if f["category"] == category and key not in seen:
                seen.add(key)
                value = f["raw_value"] if f["unit"] == "policy" else f"{f['value']:,.2f}"
                rows.append([METRICS[f["metric"]]["label"], f["year"] or "-", f["facility"] or "Company",
                             value, f["unit"], f"{f['document']}, {f['location']}"])
        return rows

    missing = sorted({m for m in METRICS if m not in {f["metric"] for f in facts}})
    summary = (f"{len(documents)} source(s) analysed, {len(facts)} data points extracted, "
               f"{len(answers)} questionnaire answers, {len(conflicts)} data conflict(s) detected, "
               f"{len(gaps)} framework gap(s) flagged.")
    recommendations = [["Recommendation"]]
    recommendations += [[f"Resolve conflict in {METRICS[c['metric']]['label']} ({c['year']}) with primary evidence."]
                        for c in conflicts if not c["resolution"]]
    recommendations += [[f"{f['framework']} {f['code']}: collect evidence for {f['requirement']} ({f['result'].lower()})."]
                        for f in gaps[:15]]
    return [
        ("1. Company overview", "", [["Company", "Documents"],
            [ctx.get("company") or "Not provided", ", ".join(d["name"] for d in documents) or "None"]]),
        ("2. Executive summary", summary, []),
        ("3. Environmental performance", "", performance("Environmental")),
        ("4. Social performance", "", performance("Social")),
        ("5. Governance performance", "", performance("Governance")),
        ("6. Carbon emission calculations", "Emissions = activity data x emission factor.",
            [["Scope", "Year", "tCO2e", "Formula", "Factor source"]] +
            [[c["scope"], c["year"], c["tco2e"], c["formula"], c["factor_source"]] for c in ctx.get("calculations", [])]),
        ("7. Evidence references", "", [["ID", "Question", "Answer", "Status", "Approval"]] +
            [[a["qid"], a["question"], a["answer"][:300], a["status"], a["approval"]] for a in answers]),
        ("8. Compliance findings", ctx.get("disclaimer", ""), [["Framework", "Code", "Requirement", "Result"]] +
            [[f["framework"], f["code"], f["requirement"], f["result"]] for f in findings]),
        ("9. Missing information and open conflicts", "", [["Item"]] +
            [[f"No evidence for {METRICS[m]['label']}"] for m in missing] + [[s] for s in ctx.get("skipped", [])]),
        ("10. Recommendations", "", recommendations),
    ]

def build(ctx: dict) -> tuple[str, str]:
    sections = collect(ctx)
    folder = config.DB_PATH.parent / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    pdf_path = folder / f"esg_report_run_{ctx.get('run_id', 0)}.pdf"
    excel_path = pdf_path.with_suffix(".xlsx")
    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=7.5, leading=9)
    head = small.clone("head", textColor=colors.white)
    story = [Paragraph("ESG Sustainability Report", styles["Title"]),
             Paragraph(f"Generated {db.now()} (UTC)", styles["Normal"])]
    for title, note, rows in sections:
        story += [Spacer(1, 10), Paragraph(title, styles["Heading2"])]
        if note:
            story.append(Paragraph(escape(note), styles["BodyText"]))
        if len(rows) > 1:
            cells = [[Paragraph(escape(str(v)), head if i == 0 else small) for v in row] for i, row in enumerate(rows)]
            table = Table(cells, repeatRows=1, colWidths=[523 / len(rows[0])] * len(rows[0]))
            table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), GREEN),
                                       ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                                       ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story.append(table)
        elif rows:
            story.append(Paragraph("No data.", styles["BodyText"]))
    SimpleDocTemplate(str(pdf_path), leftMargin=36, rightMargin=36).build(story)

    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, note, rows in sections:
        sheet = book.create_sheet(title[:31])
        for row in rows or [[note]]:
            # a leading apostrophe stops text from documents being run as an Excel formula
            sheet.append(["'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for v in row])
        for cell in sheet[1]:
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="14532D")
        for column in "ABCDEF":
            sheet.column_dimensions[column].width = 30
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    book.save(excel_path)
    return str(pdf_path), str(excel_path)
