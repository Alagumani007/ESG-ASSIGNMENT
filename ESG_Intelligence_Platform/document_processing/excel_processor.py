"""Multi-sheet XLSX (merged cells, hidden sheets, formulas) and CSV."""
import csv, re
import openpyxl
from openpyxl.utils import get_column_letter
from document_processing.common import table_block

SUM_FORMULA = re.compile(r"^=SUM\(([A-Z]+\d+):([A-Z]+\d+)\)$", re.I)

def process_xlsx(path: str) -> tuple[list, list]:
    values_book = openpyxl.load_workbook(path, data_only=True)      # cached results
    formula_book = openpyxl.load_workbook(path, data_only=False)    # formulas
    blocks, warnings = [], []
    for sheet in formula_book.worksheets:
        cached = values_book[sheet.title]
        grid = {(c.row, c.column): cached[c.coordinate].value for row in sheet.iter_rows() for c in row}
        # formulas without a cached result: evaluate simple SUM ranges only, never guess others
        for row in sheet.iter_rows():
            for cell in row:
                formula = cell.value
                if isinstance(formula, str) and formula.startswith("=") and grid[(cell.row, cell.column)] is None:
                    match = SUM_FORMULA.match(formula.replace(" ", ""))
                    if match:
                        cells = sheet[f"{match.group(1)}:{match.group(2)}"]
                        grid[(cell.row, cell.column)] = sum(
                            c.value for r in cells for c in r if isinstance(c.value, (int, float)))
                    else:
                        warnings.append(f"{sheet.title}!{cell.coordinate}: formula has no saved value")
        for merged in sheet.merged_cells.ranges:      # copy merged value into every covered cell
            value = grid.get((merged.min_row, merged.min_col))
            for r in range(merged.min_row, merged.max_row + 1):
                for c in range(merged.min_col, merged.max_col + 1):
                    grid[(r, c)] = value
        rows = []
        for r in range(1, sheet.max_row + 1):
            cells = [grid.get((r, c)) for c in range(1, sheet.max_column + 1)]
            if any(v not in (None, "") for v in cells):
                rows.append((f"A{r}:{get_column_letter(sheet.max_column)}{r}", cells))
        hidden = " (hidden)" if sheet.sheet_state != "visible" else ""
        if hidden:
            warnings.append(f"Sheet '{sheet.title}' is hidden but was read")
        if rows:
            blocks.append(table_block(f"sheet '{sheet.title}'{hidden}", rows))
    return blocks, warnings

def process_csv(path: str) -> tuple[list, list]:
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as handle:
        rows = [(f"row {i}", row) for i, row in enumerate(csv.reader(handle), start=1) if any(row)]
    return [table_block("csv", rows)] if rows else [], []
