"""Creates SYNTHETIC test documents (fictional company) with known ground truth."""
import json
from pathlib import Path
import openpyxl
import pymupdf
from docx import Document

OUT = Path(__file__).parent / "sample_documents"

def pdf():
    doc = pymupdf.open()
    pages = [
        ["Verdant Components Ltd (fictional) - Sustainability Report FY2024-25",
         "SYNTHETIC SAMPLE DATA FOR TESTING ONLY.",
         "Environmental performance",
         "Total electricity consumption was 4,850 MWh in FY2024-25.",
         "Water consumption stood at 38,200 kL in FY2024-25.",
         "Diesel consumption was 125,000 litres in FY2024-25.",
         "Total waste generated was 640 tonnes in FY2024-25.",
         "Waste sent to landfill was 85 tonnes in FY2024-25.",
         "Scope 3 emissions were not assessed this year."],
        ["Social and governance",
         "Total employees: 1,240 in FY2024-25.",
         "Women employees made up 31% of the workforce in FY2024-25.",
         "The lost time injury frequency rate was 0.42 in FY2024-25.",
         "Work-related fatalities: 0 in FY2024-25.",
         "The company has an anti-corruption policy approved by the board.",
         "A whistleblower mechanism is available to all employees and vendors.",
         "Independent directors form 50% of the board in FY2024-25.",
         "Total revenue was INR 920 crore in FY2024-25."]]
    for lines in pages:
        page = doc.new_page()
        for i, line in enumerate(lines):
            page.insert_text((50, 60 + 26 * i), line, fontsize=11)
    doc.save(OUT / "Verdant_Sustainability_Report_FY2024-25.pdf")

def xlsx():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Facility Data"
    sheet.append(["Verdant facility register FY2024-25 (synthetic)"])
    sheet.merge_cells("A1:E1")
    sheet.append(["Facility", "Year", "Electricity (MWh)", "Water (m3)", "Diesel (litres)"])
    sheet.append(["Chennai", "FY2024-25", 3100, 24000, 80000])
    sheet.append(["Pune", "FY2024-25", 1750, 14200, 45000])
    sheet.append(["Total", "FY2024-25", "=SUM(C3:C4)", "=SUM(D3:D4)", "=SUM(E3:E4)"])
    hidden = book.create_sheet("Estimates")
    hidden.append(["Indicator", "Unit", "FY2024-25"])
    hidden.append(["Natural gas consumption (estimated)", "m3", 18000])
    hidden.sheet_state = "hidden"
    book.save(OUT / "Verdant_Facility_Data_FY2024-25.xlsx")

def docx():
    doc = Document()
    doc.add_heading("Safety and HR memo FY2024-25 (synthetic)", 1)
    doc.add_paragraph("Average training hours per employee: 22 in FY2024-25.")
    doc.add_paragraph("The company does not have a formal human rights policy; drafting is under way.")
    table = doc.add_table(rows=2, cols=3)
    for row, values in zip(table.rows, [["Indicator", "Unit", "FY2024-25"], ["Women on board", "%", "25"]]):
        for cell, value in zip(row.cells, values):
            cell.text = value
    doc.save(OUT / "Verdant_HR_Memo_FY2024-25.docx")

def conflict_csv():
    (OUT / "Verdant_Utility_Estimate_FY2024-25.csv").write_text(
        "Indicator,Unit,FY2024-25\nWater consumption (estimated),kL,41500\n", encoding="utf-8")

def questionnaire():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(["Ref", "Buyer's query", "Your response"])
    questions = json.loads((OUT.parent / "ground_truth.json").read_text())["questions"]
    for i, item in enumerate(questions, 1):
        sheet.append([i, item["q"], ""])
    book.save(OUT / "questionnaire.xlsx")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    pdf(); xlsx(); docx(); conflict_csv(); questionnaire()
    print("Sample files written to", OUT)
