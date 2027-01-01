"""
Adzuna job trend collector (v1.1).

Changes from v1:
  - Fails loudly: if every API call fails, the script exits with an error, so the
    GitHub Action turns red and nothing is committed.
  - Never saves fake zero counts for calls that failed.
  - Safe to run twice on the same day (replaces that day's rows, no duplicates).
  - Prints the HTTP status and Adzuna's reply on errors, but never the API key.
  - Strips stray spaces/newlines from the keys (a common cause of 401 errors).
"""
import os
import re
import sqlite3
import sys
import time
from datetime import date

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv("key.env")
APP_ID = os.environ["ADZUNA_APP_ID"].strip()
APP_KEY = os.environ["ADZUNA_APP_KEY"].strip()

# Catch a common mistake: pasting "NAME=value" or quote marks into the secret.
for _name, _value in (("ADZUNA_APP_ID", APP_ID), ("ADZUNA_APP_KEY", APP_KEY)):
    if any(ch in _value for ch in ("=", " ", "'", '"', "\n", "\r")):
        sys.exit(f"ERROR: {_name} looks malformed. It must contain only the value itself, "
                 f"with no name, '=', spaces or quote marks.")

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


def get_page(keyword, page):
    """Return the parsed JSON for one page, or None if the call failed."""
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
    for attempt in range(2):
        try:
            r = requests.get(BASE.format(page=page), params=params, timeout=30)
        except requests.RequestException as e:
            print(f"  ! {keyword} page {page}: network error ({type(e).__name__})")
            return None
        if r.status_code == 429 and attempt == 0:
            print("  ... rate limited, waiting 20 seconds")
            time.sleep(20)
            continue
        if r.status_code != 200:
            print(f"  ! {keyword} page {page}: HTTP {r.status_code}: {r.text[:200]}")
            return None
        try:
            return r.json()
        except ValueError:
            print(f"  ! {keyword} page {page}: reply was not valid JSON")
            return None
    return None


def fetch(keyword):
    """Return (DataFrame of postings, total count, failed flag)."""
    rows, total, failed = [], None, False
    today = date.today().isoformat()
    for page in range(1, PAGES + 1):
        data = get_page(keyword, page)
        if data is None:
            failed = True
            break
        total = data.get("count", total)
        results = data.get("results", [])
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
        if len(results) < 50:
            break
        time.sleep(1)  # be polite to the free tier
    return pd.DataFrame(rows), total, failed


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


def replace_today(con, keyword, today):
    """Delete today's earlier rows for this keyword, so a re-run never duplicates."""
    for table in ("postings", "skill_counts", "daily_counts"):
        try:
            con.execute(f"DELETE FROM {table} WHERE snapshot_date = ? AND search_term = ?",
                        (today, keyword))
        except sqlite3.OperationalError:
            pass  # table does not exist yet


def main():
    today = date.today().isoformat()
    collected = []          # (keyword, postings df, total)
    for kw in KEYWORDS:
        print(f"Fetching: {kw}")
        df, total, failed = fetch(kw)
        if failed and df.empty:
            print("  skipped: the API call failed, nothing saved for this keyword")
            continue
        collected.append((kw, df, total))
        print(f"  {len(df)} rows, {total} total postings")

    if not collected:
        print("ERROR: every Adzuna call failed, so nothing was saved. "
              "Check ADZUNA_APP_ID and ADZUNA_APP_KEY (and the HTTP error above).")
        sys.exit(1)

    con = sqlite3.connect(DB_PATH)
    for kw, df, total in collected:
        replace_today(con, kw, today)
        con.commit()
        if not df.empty:
            df.to_sql("postings", con, if_exists="append", index=False)
            skill_counts(df, kw).to_sql("skill_counts", con, if_exists="append", index=False)
        pd.DataFrame([{
            "snapshot_date": today,
            "search_term": kw,
            "location": LOCATION or COUNTRY,
            "total_postings": total or 0,
        }]).to_sql("daily_counts", con, if_exists="append", index=False)
    con.close()

    skipped = len(KEYWORDS) - len(collected)
    print(f"Done. Saved {len(collected)} of {len(KEYWORDS)} keywords"
          + (f" ({skipped} failed, see messages above)." if skipped else "."))


if __name__ == "__main__":
    main()