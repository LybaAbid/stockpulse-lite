import os
from pathlib import Path
import pandas as pd
import requests
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parent.parent

# Read the documents and make them searchable
files = list((ROOT / "knowledge").glob("*.md"))
texts = [f.read_text(encoding="utf-8") for f in files]
sources = [{"source": f.name} for f in files]
splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
chunks = splitter.create_documents(texts, metadatas=sources)
db = FAISS.from_documents(chunks, FastEmbedEmbeddings())

sales = pd.read_csv(ROOT / "data" / "clean_sales.csv.gz", dtype={"Invoice": str, "StockCode": str})


def assistant(question):
    q = question.lower()
    calculated = ["calculated from sales data"]

    if "top product" in q or "most revenue" in q:
        top = sales.groupby("Description")["Revenue"].sum().nlargest(5)
        text = ", ".join(f"{name}: GBP {value:,.2f}" for name, value in top.items())
        return {"answer": text, "sources": calculated}
    if "total revenue" in q:
        return {"answer": f"GBP {sales['Revenue'].sum():,.2f}", "sources": calculated}
    if "how many orders" in q:
        return {"answer": f"{sales['Invoice'].nunique():,} orders", "sources": calculated}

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
