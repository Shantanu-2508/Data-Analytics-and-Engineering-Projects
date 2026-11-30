# ML Course Project

## Car price regularisation assignment

The assignment files are grouped in `Advanced_regression_Car_Price/`:

```text
ML Course Project/
├── README.md
├── requirements.txt
├── Run_Notebook.bat
└── Advanced_regression_Car_Price/
    ├── Car_Price_data.csv
    ├── Regularisation_Assg_Car_Price_Prediction_Starter.ipynb
    └── RR_Car_Price_Prediction_Nilesh_Sharma.ipynb
```

The solution notebook and CSV are kept together. It also finds the CSV when launched from this project root.

## Set up and run on Windows

Open PowerShell in this folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m notebook .\Advanced_regression_Car_Price\RR_Car_Price_Prediction_Nilesh_Sharma.ipynb
```

You can also double-click `Run_Notebook.bat` after completing setup. In VS Code, open this project folder (not a downloaded checkpoint), open `Advanced_regression_Car_Price/RR_Car_Price_Prediction_Nilesh_Sharma.ipynb`, and select the `.venv` Python kernel. Then choose **Run > Run All Cells**.

Use Python 3.10 or newer. Keep `Car_Price_data.csv` in the assignment folder if you move the notebook. The notebook searches both the current folder and `Advanced_regression_Car_Price/` for the CSV.

The notebook has been run top-to-bottom in the project `.venv` with no cell errors. The final holdout results were Ridge MAE 1,475.62, Lasso MAE 1,476.00, and baseline MAE 1,476.50 price units. First execution takes several minutes because it cross-validates both regularised models.

## Troubleshooting the downloaded checkpoint

The checkpoint errors were caused by a missing dependency in the selected kernel and a CSV path that assumed the project folder was the working directory. The notebook now checks the current directory and the local OneDrive project path. Install the packages above and use the `.venv` kernel in VS Code.
