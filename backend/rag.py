import calendar
import os
import re
from pathlib import Path
import pandas as pd
import requests
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parent.parent

files = list((ROOT / "knowledge").glob("*.md"))
texts = [f.read_text(encoding="utf-8") for f in files]
sources = [{"source": f.name} for f in files]
splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
chunks = splitter.create_documents(texts, metadatas=sources)
db = FAISS.from_documents(chunks, FastEmbedEmbeddings())

sales = pd.read_csv(ROOT / "data" / "clean_sales.csv.gz", parse_dates=["InvoiceDate"],
                    dtype={"Invoice": str, "StockCode": str})
LATEST = sales["InvoiceDate"].max()


def find_period(q):
    """Find the time period mentioned in the question."""
    for word, code in [("quarter", "Q"), ("month", "M"), ("year", "Y")]:
        if f"this {word}" in q:
            return pd.Period(LATEST, code)
        if f"last {word}" in q:
            return pd.Period(LATEST, code) - 1

    quarter = re.search(r"\bq([1-4])\s*(2009|2010|2011)\b", q)
    if quarter:
        return pd.Period(f"{quarter[2]}Q{quarter[1]}", "Q")

    year = re.search(r"\b(2009|2010|2011)\b", q)
    if year:
        for number in range(1, 13):
            if calendar.month_name[number].lower() in q:
                return pd.Period(f"{year[1]}-{number:02d}", "M")
        return pd.Period(year[1], "Y")
    return None


def calculate(q):
    """Answer number questions from the data. Return None for other questions."""
    top = "top product" in q or "most revenue" in q
    total = "total revenue" in q
    orders = "how many orders" in q
    if not (top or total or orders):
        return None

    data, label = sales, "all data"
    period = find_period(q)
    if period is not None:
        data = sales[sales["InvoiceDate"].between(period.start_time, period.end_time)]
        label = str(period)
        if period.end_time > LATEST:
            label += f", data up to {LATEST:%d %b %Y}"
    if data.empty:
        return f"No sales data for {label}."

    if top:
        best = data.groupby("Description")["Revenue"].sum().nlargest(5)
        text = ", ".join(f"{name}: GBP {value:,.2f}" for name, value in best.items())
    elif total:
        text = f"GBP {data['Revenue'].sum():,.2f}"
    else:
        text = f"{data['Invoice'].nunique():,} orders"
    return f"({label}) {text}"


def assistant(question):
    q = question.lower()

    answer = calculate(q)
    if answer:
        return {"answer": answer, "sources": ["calculated from sales data"]}

    docs = db.similarity_search(question, k=3)
    context = "\n\n".join(d.page_content for d in docs)
    prompt = f"""Answer in one or two sentences using the information below.
If it does not cover the topic, say: "I don't have enough information."

Information:
{context}

Question: {question}"""

    reply = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
        json={"model": "openai/gpt-oss-20b",
              "messages": [{"role": "user", "content": prompt}],
              "temperature": 0},
        timeout=60,
    )
    reply.raise_for_status()
    return {"answer": reply.json()["choices"][0]["message"]["content"],
            "sources": sorted({d.metadata["source"] for d in docs})}
