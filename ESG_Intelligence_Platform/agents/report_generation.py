"""Agent 12: builds the PDF and Excel report from the run state."""
from pydantic import BaseModel
from agents.base import AgentSpec
from reports.report_builder import build

class ReportOutput(BaseModel):
    report_pdf: str
    report_excel: str

def run(ctx: dict) -> ReportOutput:
    pdf, excel = build(ctx)
    return ReportOutput(report_pdf=pdf, report_excel=excel)

AGENT = AgentSpec("Report Generation", "Creates the structured ESG report as PDF and Excel.",
                  ["ReportLab", "openpyxl"], [], ReportOutput, run, order=12)
