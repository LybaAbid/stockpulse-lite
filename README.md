# stockpulse-lite

\## Dataset

Online Retail II (Kaggle): https://www.kaggle.com/mashlyn/online-retail-ii-uci



Source: Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D (CC BY 4.0). The file in data/ is a cleaned and compressed version.



\## Data Cleaning and EDA

Notebook: `01\_cleaning\_eda.ipynb`

\- Removed duplicates, invalid rows, non-product codes and matched cancellations (997,035 sales rows remain).

\- Missing Customer IDs are kept, except in customer analysis. Partial returns are not handled.

\- Revenue peaks in November. The UK is the main market, and 72.4% of identified customers are repeat buyers.



\## Prediction Model

Linear Regression using each product's previous three months and a peak-month flag.



| Test | Baseline MAE | Model MAE |

|---|---|---|

| June to August 2011 | 105.93 | 97.52 |

| September to November 2011 | 146.67 | 209.31 |



The model did not beat "same as last month" in the peak season, so predictions are rough estimates.



\## AI Assistant

\- Definition questions are answered from the documents in `knowledge/`, using FAISS and a Groq model.

\- A few number questions (total revenue, top products, order count) are calculated from the data.

\- Limitation: it recognises only certain phrases and does not filter by date.



\## API

\- `POST /assistant` with `{"question": "..."}`

\- `GET /predict?stock\_code=85123A\&month=2011-12`



\## Run the Backend

Use Python 3.12 (Windows Command Prompt):

```

py -3.12 -m venv .venv

.venv\\Scripts\\activate

cd backend

pip install -r requirements.txt

set GROQ\_API\_KEY=your-key

uvicorn app.main:app --reload

```

Then open http://127.0.0.1:8000/docs

