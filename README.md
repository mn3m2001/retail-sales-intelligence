# Retail Demand & Sales Intelligence Platform

A retail analytics and demand-forecasting project built using the Walmart M5 dataset. The platform helps explore which products, categories, stores, regions, and periods generate sales, and estimates the number of units a product may sell in a specific store during the following week.

**Live application:** https://retail-demand-sales-intelligence-platform.streamlit.app/

**Digital Egypt Pioneers Initiative · AI & Data Science**

This is my personal copy of our [DEPI team project](https://github.com/ENG-AhmedFayez/Retail-Demand-Sales-Intelligence-Platform). I built the Streamlit interface, connected it to the data and model, and prepared the report and presentation.

## Project documentation and demo

| Material | Files | What to look for |
|---|---|---|
| Project documentation | [PDF](DEPI-Submission/Documentation/Project-Documentation.pdf) · [Word](DEPI-Submission/Documentation/Project-Documentation.docx) | Project planning, stakeholder analysis, database design and UI/UX design |
| Team presentation | [13-slide PDF](DEPI-Submission/Presentation/Team-Presentation.pdf) | The business problem, workflow, results and team roles |
| Video demonstration | [Watch or download the MP4](https://raw.githubusercontent.com/mn3m2001/retail-sales-intelligence/main/DEPI-Submission/Presentation/Walkthrough.mp4) · [File](DEPI-Submission/Presentation/Walkthrough.mp4) | Dashboard filters, a one-week forecast, a price scenario and error analysis. English captions, no audio, 1 min 42 sec. |
| Submission links | [PDF](DEPI-Submission/DEPI-Submission-Links.pdf) · [Plain text](DEPI-Submission/DEPI-Submission-Links.txt) | The three links for DEPI, including the team's source repository |

[Team presentation (13 slides)](DEPI_Project_Roadmap_Slide.pptx) · [Report](report.docx) · [Full-resolution infographic](images/DEPI_Project_Roadmap_Infographic.png) · [Team contributions](#10-team-members-and-contributions)

![From Walmart sales data to next-week demand forecasts and delivery](images/DEPI_Project_Roadmap_Infographic.png)

---

## 1. Project Overview

Retail businesses often have large amounts of historical sales data but still struggle to answer practical questions:

- Which products and categories contribute most to revenue?
- Which stores and states have the strongest sales performance?
- How does demand change across months and seasons?
- How many units is a specific product expected to sell in a specific store next week?

This project combines data preparation, exploratory data analysis (EDA), SQL database design, regression modeling, model evaluation, and an interactive application.

### Main features

- Interactive sales dashboard with filters for state, store, category, department, product, and date.
- Sales and revenue analysis by product, category, store, region, and time.
- Seasonal and weekly demand analysis.
- Next-week unit-sales prediction for a selected product and store.
- Price simulation to explore how changing the planned price affects the model's prediction.
- Comparison of regression models and simple forecasting baselines.

## 2. Dataset

The project uses the **Walmart M5 Forecasting** dataset, specifically the *M5 Forecasting Parquet and Aggregations* version published on Kaggle.

Dataset source: https://www.kaggle.com/datasets/tbierhance/m5-forecasting-parquet-and-aggregations

The selected data covers:

- 105 top-selling products.
- 10 stores across three US states: California (CA), Texas (TX), and Wisconsin (WI).
- Weekly sales from January 2011 to May 2016.
- 277 complete weeks after removing the incomplete first and last weeks.
- 290,850 product-store-week sales records in the prepared analysis dataset.

The source data is provided through three CSV files:

| File | Description |
|---|---|
| `data/weekly_sales_items_top105.csv` | Weekly unit sales for the selected products and stores. |
| `data/sell_prices_top105.csv` | Product selling prices by store and week. |
| `data/calendar.csv` | Calendar information, dates, events, and SNAP indicators. |

**Data note:** The dataset contains product IDs rather than descriptive product names. The analysis therefore uses product codes. The Kaggle dataset page identifies its license as unknown; the dataset is included for educational/coursework use in this project.

## 3. Project Workflow

1. **Data loading and preparation:** Load the sales, price, and calendar files; inspect missing values and duplicates; align the data by week, store, and product; remove incomplete boundary weeks; and calculate revenue where a valid price is available.
2. **Exploratory data analysis:** Examine revenue and units sold across products, categories, stores, states, and time periods. Study seasonal patterns and price-related differences.
3. **SQL database:** Store the prepared data in a SQLite database named `sales.db`.
4. **Feature engineering:** Prepare historical sales features (lags and rolling averages) together with product, store, price, and calendar information.
5. **Regression modeling:** Train and compare regression models using a chronological train/test split.
6. **Application and reporting:** Present the analysis and forecasting results through the Streamlit application, dashboard, and project report.

## 4. Database Structure

The SQLite database contains four related tables:

| Table | Contents |
|---|---|
| `stores` | Store identifiers and state/region information. |
| `items` | Product identifiers, departments, and categories. |
| `weeks` | Week/date information, event days, and SNAP-related information. |
| `sales` | Store, product, week, units sold, price, and revenue records. |

The sales table is connected to the related dimension tables using keys. SQL queries aggregate revenue and units sold by product, category, store, state, and year.

The database can be rebuilt by running the analysis notebook from top to bottom.

## 5. Machine Learning

### Prediction objective

The model predicts **the number of units sold next week for a particular product in a particular store**. This is a regression task because the target is a numeric sales quantity.

### Input features

The feature set includes:

- Store, state, product, department, and category identifiers.
- Week of year and month.
- Event-day and SNAP-day information.
- Planned selling price.
- Previous sales values (including recent weekly lags and the corresponding week from the previous year).
- The average sales over the previous four weeks.

Historical sales features are aligned by calendar week rather than relying only on row order. The target week's actual sales are not used as an input.

### Models compared

- Linear Regression
- Random Forest Regressor
- Gradient Boosting Regressor

The models are compared with simple forecasting baselines, including using last week's sales, the same week from the previous year, and the average of the previous four weeks.

Training uses 172,099 rows through April 25, 2015. The test set contains 57,709 rows over **55 weeks** from May 2, 2015 to May 14, 2016. Each prediction uses history available before its target week. These are repeated one-week forecasts.

| Method | MAE | RMSE | R² |
|---|---:|---:|---:|
| Previous week | 13.69 | 26.43 | 0.880 |
| Same week last year | 22.37 | 41.77 | 0.700 |
| Four-week mean | 13.48 | 28.81 | 0.857 |
| Linear regression | 12.97 | 24.37 | 0.898 |
| Random forest | **12.12** | 23.50 | 0.905 |
| Gradient boosting | 12.14 | **23.21** | **0.907** |

We selected gradient boosting by RMSE. Against the previous-week rule, the lowest-RMSE baseline, it reduces MAE by 11.3% and RMSE by 12.2%. The four-week mean has the lowest baseline MAE. See [saved results](artifacts/model_metrics.json).

The app displays up to 16 weeks of history and forecasts **one week** ahead. The latest observed week starts May 14, 2016. For the May 21 forecast, the 52-week lag comes from May 23, 2015. The four-week mean includes lag 4, which is not a separate model input.

## 6. Technologies and Libraries

| Technology / library | Purpose |
|---|---|
| Python | Main programming language. |
| Pandas | Loading, cleaning, transforming, and aggregating tabular data. |
| NumPy | Numerical operations. |
| SQLite / `sqlite3` | Relational database storage and SQL queries. |
| Scikit-learn | Regression models and evaluation metrics. |
| Matplotlib | Exploratory charts and visual analysis. |
| Plotly | Interactive charts and dashboard visualizations. |
| Jupyter Notebook | Running and documenting the analysis workflow. |
| Joblib | Save and load the fitted model bundle. |
| SciPy | Numerical routines used by scikit-learn. |
| MLflow | Optional local experiment tracking in the notebook. |
| python-pptx, Pillow | Export slides and check image dimensions. |
| Chrome or Chromium | Render the infographic at 2560 × 1440. |
| Streamlit | Web application interface (used by the deployed application). |

The notebook and scripts also use Python standard-library modules such as `json` and `pathlib`.

## 7. Repository structure

| Path | Purpose |
|---|---|
| [app.py](app.py), [run_demo.bat](run_demo.bat) | Streamlit application and optional Windows launcher |
| [data](data), [sales.db](sales.db) | Raw CSV files and ready-to-use SQLite database |
| [NootBook.ipynb](NootBook.ipynb) | Data cleaning, SQL, exploration, forecasting and dashboard generation |
| [train_model.py](train_model.py), [artifacts](artifacts) | Training, model bundle, forecast inputs and evaluation outputs |
| [test_forecast.py](test_forecast.py) | Forecast, metric and application checks |
| [dashboard.html](dashboard.html), [presentation.html](presentation.html) | Standalone dashboard and supplementary web presentation |
| [images](images), [presentation_assets](presentation_assets) | Project infographic, experiment screenshots and charts |
| [build_roadmap_infographic.py](build_roadmap_infographic.py), [build_presentation.py](build_presentation.py) | Generate the roadmap and supplementary presentation |

## 8. Run locally

Use Python 3.12–3.14 (tested locally with 3.14). The saved database and fitted model are included. Start in a terminal with Git installed.

```bash
git clone https://github.com/mn3m2001/retail-sales-intelligence.git
cd retail-sales-intelligence
python -m venv .venv
```

Activate the environment in Windows Command Prompt with `.venv\Scripts\activate.bat`, in PowerShell with `.\.venv\Scripts\Activate.ps1`, or on macOS/Linux with `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open http://localhost:8501. Stop the server with Ctrl+C. To run the automated checks, use `python -m unittest -v test_forecast`. You can also open `dashboard.html` directly in your browser.

### Reproduce the analysis in a working copy

1. From the repository root run `python -m pip install -r requirements-dev.txt`, then `jupyter notebook NootBook.ipynb`.
2. Choose **Restart & Run All**. The notebook reads relative paths under `data/` and replaces `sales.db` and `dashboard.html`. To log experiments locally, install `mlflow` separately and set `TRACK_RUNS = True` in the tracking cell.
3. Run `python train_model.py` to rebuild the files in `artifacts/`. Restart Streamlit after replacing the artifacts. Run the tests again.
4. For the infographic run `python build_roadmap_infographic.py`. Set `CHROME_EXE` to your Chrome or Chromium executable if needed. The script writes the PNG in `images/` and a single-slide copy in `build/`.
5. Run `python build_presentation.py` for the supplementary ten-slide deck in `build/`, the charts and `presentation.html`. The main 13-slide team presentation is maintained separately.

## 9. Using the Deployed Streamlit Application

The project is also available online:

**https://retail-demand-sales-intelligence-platform.streamlit.app/**

The application provides four main areas:

1. **Dashboard:** Explore sales KPIs, charts, and filtered sales performance.
2. **Next-week forecast:** Select a store and product, provide the relevant planned inputs, and view the predicted units and revenue.
3. **Price simulator:** Change the planned price and compare the resulting model predictions.
4. **Model evaluation:** Review model comparisons, evaluation metrics, category-level errors, and actual-versus-predicted results.

The deployed application runs on Streamlit Community Cloud. It may take a short time to wake up after a period of inactivity.

## 10. Team Members and Contributions

The following responsibilities are taken from the project's presentation.

### Ahmed — Data Cleaning, Descriptive Analysis, and Feature Engineering

- Prepared and cleaned the source sales, calendar, and price data.
- Handled incomplete weeks and missing price information.
- Performed descriptive analysis and produced the main analytical figures used in the report and dashboard.
- Created the model feature table, including historical sales lags and the four-week average.
- Handed over the prepared data and engineered features for model training.

### Mohamed Farid — Database Design and SQL Queries

- Designed and created the SQLite database.
- Structured the database into four related tables: `stores`, `items`, `weeks`, and `sales`.
- Defined the relationships and keys between the tables.
- Prepared SQL queries to calculate sales and revenue metrics across products, categories, stores, states, and time.
- Delivered the database and query outputs used by the analysis and application.

### Karim Osama — Model Training and Evaluation

- Developed the regression modeling workflow for next-week unit-sales prediction.
- Compared three regression models: Linear Regression, Random Forest, and Gradient Boosting.
- Evaluated the models against simple forecasting baselines using the same chronological test period.
- Reviewed MAE, RMSE, and R² results and selected Gradient Boosting based on the lowest RMSE in the reported experiment.
- Prepared the selected model and result artifacts for use by the application.

### Abdel Moneim — Streamlit Application, Report, and Project Defence

- Developed the Streamlit application and connected the project outputs to its user interface.
- Implemented the application screens for the dashboard, next-week forecast, price simulation, and model evaluation.
- Prepared the written project report and presentation.
- Prepared the project explanation and defence material for the final discussion.

## 11. Main Project Deliverables

The [submission folder](DEPI-Submission/) contains the final documentation, slides, video and links. For reproducible results, use [NootBook.ipynb](NootBook.ipynb) and the model in [artifacts](artifacts/). The original [analysis notebook](analysis.ipynb) and [10-slide presentation](Retail_Sales_Intelligence_Presentation.pptx) are retained as earlier versions and may report different metrics.

- Prepared retail sales dataset.
- SQLite relational database (`sales.db`).
- SQL queries and exploratory analysis notebook.
- Regression models and evaluation results.
- Interactive HTML dashboard.
- Deployed Streamlit application.
- Written project report and presentation.

## 12. Limitations

- The analysis covers a selected sample of 105 top-selling products and 10 stores, not the full Walmart catalog.
- Product names are not available in the selected data; product IDs are used.
- The model is evaluated on one chronological test period.
- The model's forecast error is still meaningful at product-store-week level, so predictions should be treated as decision support rather than guaranteed sales.
- The dataset's published license is listed as unknown; use it in accordance with the source's terms.

---

**Project:** Retail Demand & Sales Intelligence Platform
**Application:** https://retail-demand-sales-intelligence-platform.streamlit.app/
