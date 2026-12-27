
from pathlib import Path
import pandas as pd


def load_workbook(file_path):
    """Read all Excel sheets without assuming a header row."""

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Input file not found: {file_path}")

    sheets = {}

    with pd.ExcelFile(file_path) as workbook:
        for sheet_name in workbook.sheet_names:
            sheets[sheet_name] = pd.read_excel(
                workbook,
                sheet_name=sheet_name,
                header=None,
                dtype=object
            )

    return sheets


def inspect_sheets(sheets):
    """Display basic information about the loaded sheets."""

    for sheet_name, df in sheets.items():
        print(f"\n{'=' * 50}")
        print(f"Sheet: {sheet_name}")
        print(f"Rows: {df.shape[0]}")
        print(f"Columns: {df.shape[1]}")
        print("\nFirst 7 rows:")
        print(df.head(7).to_string(index=True, header=False))


if __name__ == "__main__":
    input_file = Path("input") / "Sample_Input.xlsx"

    data = load_workbook(input_file)
    inspect_sheets(data)
    
def iter_workbooks(input_dir):
    """Process Excel workbooks one at a time."""

    input_dir = Path(input_dir)

    excel_files = sorted(
        list(input_dir.glob("*.xlsx"))
        + list(input_dir.glob("*.xls"))
    )

    for file_path in excel_files:
        yield file_path, load_workbook(file_path)
