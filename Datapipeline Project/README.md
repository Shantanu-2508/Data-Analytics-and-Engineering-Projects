# DataPipe — Daily Sales Data Pipeline

DataPipe collects daily sales from four stores, validates the records, stores new valid orders in an Excel workbook, and writes a summary and run history.

## Problem

Pune and Nagpur provide CSV files. Mumbai and Nashik provide REST API data. Their records can use different date formats, inconsistent product casing, duplicate order IDs, or invalid and missing values. Manually combining these records can produce incorrect totals.

DataPipe automates the process and keeps invalid rows with their rejection reasons so they can be reviewed.

## ETL and report workflow

1. **Extract:** Read the Pune and Nagpur CSV files and request Mumbai and Nashik sales from their APIs.
2. **Transform:** Normalize text and dates, validate order IDs, products, quantities, and prices, and calculate each valid order's amount.
3. **Load:** Append new valid orders to the Sales sheet. Store rejected records once and skip order IDs already in Sales.
4. **Report:** Rebuild the Summary sheet from all stored sales and append one Run_History row for the current run.

If a source is unavailable, DataPipe continues with the other sources and reports PARTIAL status.

## Technologies

- Python
- Requests
- OpenPyXL
- CSV
- REST APIs

## Project structure

~~~text
.
├── main.py
├── sources.py
├── extract.py
├── transform.py
├── load.py
├── report.py
├── requirements.txt
├── .gitignore
├── README.md
├── data/
│   ├── pune.csv
│   └── nagpur.csv
├── screenshots/
│   ├── sales.png
│   ├── rejected.png
│   ├── summary.png
│   └── run_history.png
└── datapipe_output.xlsx  (created when the program runs; ignored by Git)
~~~

## Windows setup

This workspace has Python 3.12.10 available through the python command. The py launcher did not find an installed interpreter here, so these instructions use python.

From the project folder, create and activate a virtual environment:

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

If PowerShell blocks script activation, use Command Prompt instead:

~~~bat
.venv\Scripts\activate.bat
~~~

Install the dependencies:

~~~powershell
python -m pip install -r requirements.txt
~~~

Run the pipeline from the project folder:

~~~powershell
python main.py
~~~

The output workbook is created in the project folder. Close it in Excel before running again if Excel prevents the file from being replaced.

## Excel sheets

- **Sales:** One row for each valid order. Amount is quantity multiplied by price.
- **Rejected:** The submitted values for each invalid or duplicate row and the reason it was rejected.
- **Summary:** Total revenue and revenue grouped by store and product, calculated from all rows in Sales.
- **Run_History:** One row per saved execution, including status, row counts, and failed source names.

The workbook centers its populated cells, uses readable column widths, and capitalizes the first letter of each column heading.

## Cleaning and validation

DataPipe trims text, uppercases order IDs, and converts product names to title case. It accepts dates in YYYY-MM-DD, DD/MM/YYYY, or DD-MM-YYYY format and stores them as YYYY-MM-DD. Quantities must be positive whole numbers. Prices must be positive finite numbers.

Rows with one or more validation problems are written to Rejected with the applicable reasons. A repeated valid order ID within one extraction run is rejected after its first occurrence.

## Duplicate prevention and rerun safety

Before appending a valid order, DataPipe checks its order ID against the Sales sheet. It also tracks new IDs while appending the current batch. Rejected rows are compared using a normalized key so blank Excel cells do not cause the same rejection to be added again.

The Summary sheet is rebuilt from the complete Sales sheet on each run. Run_History is appended. The workbook is saved to a temporary file and then replaced, which reduces the chance of leaving a partially written workbook.

## Partial source failures

CSV file errors, API network/HTTP errors, invalid JSON, and malformed API response structures are reported against the affected store. Other stores continue to be processed. A run with any failed source has PARTIAL status.

The live API endpoints could not be reached in the environment used for these checks because DNS resolution for pythongurukool.com failed. The code uses the configured endpoints and does not substitute sample API data when a request fails. Run DataPipe again when those endpoints are reachable to verify the complete certificate results.

## Verification results

The certificate expects each live API to return three rows. Runs 1–4 used the real API requests, but the API host could not be resolved in that environment. A later run succeeded after connectivity returned.

| Run | Expected by certificate | Observed result |
| --- | --- | --- |
| 1: initial run | SUCCESS; 18 read, 10 loaded, 8 rejected, 0 skipped; no failed sources | PARTIAL; 12 read, 6 loaded, 6 rejected, 0 skipped; Mumbai and Nashik failed DNS resolution |
| 2: rerun unchanged | SUCCESS; 18 read, 0 loaded, 8 rejected, 10 skipped; no failed sources | PARTIAL; 12 read, 0 loaded, 6 rejected, 6 skipped; Mumbai and Nashik failed DNS resolution |
| 3: add PUN-1006 | SUCCESS; 19 read, 1 loaded, 8 rejected, 10 skipped; no failed sources | PARTIAL; 13 read, 1 loaded, 6 rejected, 6 skipped; Mumbai and Nashik failed DNS resolution |
| 4: rename Nagpur CSV | PARTIAL; 14 read, 0 loaded, 6 rejected, 8 skipped; Nagpur failed | PARTIAL; 7 read, 0 loaded, 4 rejected, 3 skipped; Nagpur was missing and Mumbai and Nashik failed DNS resolution |
| 5: retry with APIs available | No separate certificate run | SUCCESS; 18 read, 4 loaded, 8 rejected, 6 skipped; no failed sources |
| 6: rerun with no changes | SUCCESS; 18 read, 0 loaded, 8 rejected, 10 skipped; no failed sources | SUCCESS; 18 read, 0 loaded, 8 rejected, 10 skipped; no failed sources |

The first four runs confirmed that available stores continue through source failures, new sales are not duplicated, rejected rows remain unique, and Run_History gains one row per saved run. Run 5 loaded the four valid API orders missing from the earlier partial runs and added the two API rejections. Run 6 confirmed that rerunning with no changes adds no duplicate sales or rejected rows. The current workbook contains 11 sales rows, 8 rejected rows, and 6 history rows. Its total revenue is 2165 because it also includes PUN-1006 from Run 3.

Additional checks:

- **Product casing:** A valid FLOUR order was run in an isolated temporary folder and appeared in Sales as Flour. The submitted CSV files were not changed.
- **Permission handling:** A simulated PermissionError produced the required friendly message, withheld the success report, and cleaned up the temporary file. Excel itself was not open during this check, so the actual Excel-open behavior remains unverified.
- **CSV restoration:** The original Pune and Nagpur CSV files were restored after the required run checks.

## Screenshots

![Sales sheet](screenshots/sales.png)
![Summary sheet](screenshots/summary.png)
![Rejected sheet](screenshots/rejected.png)
![Run History sheet](screenshots/run_history.png)

## GitHub submission

The generated workbook is excluded by .gitignore. After reviewing the files and adding the genuine screenshots, create and push a public repository with your own GitHub account:

~~~powershell
git init
git add .gitignore README.md requirements.txt sources.py extract.py transform.py load.py report.py main.py data screenshots
git status
git commit -m "Build DataPipe daily sales pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/datapipe.git
git push -u origin main
~~~

Do not add datapipe_output.xlsx to Git. No GitHub repository has been created or published as part of this project.

The certificate PDF lists a deadline of 31 January 2027. It says the WhatsApp submission must include five details, while its sample message displays only name, email, and repository link. Confirm the complete message format with the organizer at 9175312389 before sending your submission.
