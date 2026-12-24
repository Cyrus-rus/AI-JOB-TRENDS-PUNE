"""
Adzuna job trend collector.
Run it daily or weekly; each run adds a dated snapshot to jobs.db.

Setup:
    pip install requests pandas
    Set environment variables ADZUNA_APP_ID and ADZUNA_APP_KEY
    (see the notes in the chat for how to set them).
"""
import os
import re
import sqlite3
import time
from datetime import date

import pandas as pd
import requests
from dotenv import load_dotenv
load_dotenv("key.env")
APP_ID = os.environ["ADZUNA_APP_ID"]
APP_KEY = os.environ["ADZUNA_APP_KEY"]
COUNTRY = "in"          # India
LOCATION = "Pune"       # use "" for all of India
PAGES = 3               # 50 results per page
DB_PATH = "jobs.db"

KEYWORDS = [
    "generative ai",
    "gen ai",
    "llm",
    "rag",
    "ai engineer",
    "machine learning engineer",
    "prompt engineer",
    "ai automation",
    "langchain",
    "ai agent",
    "nlp engineer",
    "data scientist",
]

SKILLS = ["generative ai", "llm", "rag", "langchain", "llamaindex",
          "openai", "prompt engineering", "vector database", "pinecone",
          "faiss", "chroma", "hugging face", "agentic", "ai agent",
          "n8n", "zapier", "python", "fastapi", "nlp", "azure", "aws"]

BASE = f"https://api.adzuna.com/v1/api/jobs/{COUNTRY}/search/{{page}}"


def fetch(keyword):
    rows, total = [], 0
    today = date.today().isoformat()
    for page in range(1, PAGES + 1):
        params = {
            "app_id": APP_ID,
            "app_key": APP_KEY,
            "what": keyword,
            "results_per_page": 50,
            "content-type": "application/json",
            "max_days_old": 180,
        }
        if LOCATION:
            params["where"] = LOCATION
        try:
            r = requests.get(BASE.format(page=page), params=params, timeout=30)
            r.raise_for_status()
        except requests.RequestException as e:
            print(f"  ! {keyword} page {page}: {e}")
            break
        data = r.json()
        total = data.get("count", total)
        results = data.get("results", [])
        if not results:
            break
        for j in results:
            rows.append({
                "snapshot_date": today,
                "search_term": keyword,
                "job_id": str(j.get("id")),
                "title": j.get("title"),
                "company": (j.get("company") or {}).get("display_name"),
                "location": (j.get("location") or {}).get("display_name"),
                "category": (j.get("category") or {}).get("label"),
                "salary_min": j.get("salary_min"),
                "salary_max": j.get("salary_max"),
                "created": j.get("created"),
                "description": j.get("description"),
                "url": j.get("redirect_url"),
            })
        time.sleep(1)  # be polite to the free tier
    return pd.DataFrame(rows), total


def skill_counts(df, keyword):
    out = []
    text = df["description"].fillna("").str.lower()
    for s in SKILLS:
        pattern = r"\b" + re.escape(s) + r"\b"
        out.append({
            "snapshot_date": date.today().isoformat(),
            "search_term": keyword,
            "skill": s,
            "mentions": int(text.str.contains(pattern, regex=True).sum()),
            "sample_size": len(df),
        })
    return pd.DataFrame(out)


def main():
    con = sqlite3.connect(DB_PATH)
    counts = []
    for kw in KEYWORDS:
        print(f"Fetching: {kw}")
        df, total = fetch(kw)
        counts.append({
            "snapshot_date": date.today().isoformat(),
            "search_term": kw,
            "location": LOCATION or COUNTRY,
            "total_postings": total,
        })
        if df.empty:
            continue
        df.to_sql("postings", con, if_exists="append", index=False)
        skill_counts(df, kw).to_sql("skill_counts", con,
                                    if_exists="append", index=False)
        print(f"  {len(df)} rows, {total} total postings")
    pd.DataFrame(counts).to_sql("daily_counts", con,
                                if_exists="append", index=False)
    con.close()
    print("Done.")


if __name__ == "__main__":
    main()

import sqlite3, pandas as pd
con = sqlite3.connect("jobs.db")
print(pd.read_sql("SELECT * FROM daily_counts", con))
print(pd.read_sql("SELECT * FROM skill_counts ORDER BY mentions DESC LIMIT 10", con))
