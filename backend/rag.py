import calendar
import os
import re
from functools import lru_cache
from pathlib import Path
import pandas as pd
import requests
from langchain_community.vectorstores import FAISS
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.data_loader import load_sales_data

ROOT = Path(__file__).resolve().parent.parent

GEMINI_MODEL = "models/gemini-embedding-001"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/{GEMINI_MODEL}:batchEmbedContents"


class GeminiEmbeddings(Embeddings):
    """Turn text into embeddings with Google's service, so no model is loaded here."""

    def _embed(self, texts, task_type):
        vectors = []
        for start in range(0, len(texts), 100):  # at most 100 texts per request
            reply = requests.post(
                GEMINI_URL,
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                json={"requests": [
                    {"model": GEMINI_MODEL, "taskType": task_type,
                     "content": {"parts": [{"text": text}]}}
                    for text in texts[start:start + 100]
                ]},
                timeout=60,
            )
            reply.raise_for_status()
            vectors += [item["values"] for item in reply.json()["embeddings"]]
        return vectors

    def embed_documents(self, texts):
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text):
        return self._embed([text], "RETRIEVAL_QUERY")[0]


@lru_cache(maxsize=1)
def get_db():
    """Build the FAISS index on the first document question, then reuse it."""
    files = list((ROOT / "knowledge").glob("*.md"))
    texts = [f.read_text(encoding="utf-8") for f in files]
    sources = [{"source": f.name} for f in files]
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    chunks = splitter.create_documents(texts, metadatas=sources)
    return FAISS.from_documents(chunks, GeminiEmbeddings())


sales = load_sales_data()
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

    docs = get_db().similarity_search(question, k=3)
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