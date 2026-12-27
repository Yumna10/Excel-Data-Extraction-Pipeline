
# Excel Data Extraction Pipeline

A Python-based ETL pipeline that extracts data from multi-sheet Excel workbooks, cleans Arabic and English text, transforms different worksheet structures into a unified dataset, and validates the results before exporting them to CSV.

## Project Overview

The project was developed to handle Excel workbooks containing multiple sheets with different layouts and Arabic/English labels.

The pipeline standardizes the extracted data into a consistent structure that can be used for reporting and further analysis.

## Pipeline Workflow

1. Read Excel workbooks and worksheets.
2. Normalize Arabic and English text.
3. Apply sheet-specific transformation rules.
4. Combine the transformed records into a unified dataset.
5. Run data validation checks.
6. Export the results to CSV.

## Project Structure

```text
Excel-Data-Extraction-Pipeline/
├── input/
│   └── Sample_Input.xlsx
├── output/
│   └── Sample_Output.csv
├── logs/
│   └── pipeline.log
├── src/
│   ├── main.py
│   ├── excel_reader.py
│   ├── arabic_cleaning.py
│   ├── transformations.py
│   └── validation.py
├── docs/
│   └── Technical_Assessment.md
├── requirements.txt
└── .gitignore
```

## Technologies

- Python
- Pandas
- OpenPyXL
- SQL
- Git

## Setup and Installation

Clone the repository:

```bash
git clone https://github.com/Yumna10/Excel-Data-Extraction-Pipeline.git
cd Excel-Data-Extraction-Pipeline
```

Create and activate a virtual environment.

**Windows:**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Run the Pipeline

Place the Excel input workbook inside the `input/` directory, then run:

```bash
python .\src\main.py
```

The transformed dataset will be generated inside the `output/` directory.

## Validation Results

The pipeline was tested with the provided sample workbook.

| Metric | Result |
|---|---:|
| Worksheets processed | 4 |
| Output records | 4,872 |
| Output columns | 12 |
| Duplicate output rows | 0 |
| Missing values in `value` | 0 |
| Negative values | 0 |
| Validation checks passed | 5/5 |

All five implemented validation checks passed successfully.

## Documentation

The technical assessment document is available at:

`docs/Technical_Assessment.md`

It covers the architecture design, data modeling, SSIS lookup strategies, ClickHouse optimization, SQL tasks, Linux commands, and the implementation of the Excel pipeline.
