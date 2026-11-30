"""Write the issue list into an 'Issues' tab of the Google Sheet (the only tab this script writes)."""
from pathlib import Path

from .load import ROOT


def write_issues_tab(settings, issues, root=ROOT):
    import gspread

    client = gspread.service_account(filename=str(Path(root) / settings["service_account_file"]))
    book = client.open_by_key(settings["sheet_id"])
    name = settings["issues_worksheet"]
    try:
        ws = book.worksheet(name)
        ws.clear()
    except gspread.WorksheetNotFound:
        ws = book.add_worksheet(title=name, rows=max(len(issues) + 10, 100), cols=len(issues.columns))
    values = [list(issues.columns)] + issues.astype(str).values.tolist()
    ws.update(values, "A1")
    ws.freeze(rows=1)
    return len(issues)
