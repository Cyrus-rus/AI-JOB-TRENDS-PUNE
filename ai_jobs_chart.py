"""
Extract GenAI / RAG / AI-automation jobs from jobs.db, save them to CSV,
and draw charts.

Run from the same folder as jobs.db:
    pip install matplotlib pandas
    python ai_jobs_charts.py

Outputs:
    ai_jobs_filtered.csv      - the extracted AI jobs
    ai_charts/*.png           - the charts
Set SHOW = True to also pop the charts up in windows.
"""
import os
import re
import sqlite3
from collections import Counter

import matplotlib.pyplot as plt
import pandas as pd

DB_PATH = "jobs.db"
OUT_CSV = "ai_jobs_filtered.csv"
OUT_DIR = "ai_charts"
SHOW = False

os.makedirs(OUT_DIR, exist_ok=True)

# ------------------------------------------------------------------ 1. EXTRACT
con = sqlite3.connect(DB_PATH)
df = pd.read_sql("SELECT * FROM postings", con)
con.close()

if "url" not in df.columns:
    df["url"] = None

df = df.drop_duplicates(subset="job_id").copy()
df["created"] = pd.to_datetime(df["created"], errors="coerce", utc=True)

AI_TERMS = [
            "generative ai", "llm", "rag", "langchain", "llamaindex",
            "openai", "prompt engineering", "vector database", "pinecone",
            "faiss", "chroma", "hugging face", "agentic", "ai agent",
            "n8n", "zapier", "python", "fastapi", "nlp", "azure", "aws"

]
pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, AI_TERMS)) + r")\b")

text = (df["title"].fillna("") + " " + df["description"].fillna("")).str.lower()
df["matched_skills"] = text.apply(lambda t: sorted(set(pattern.findall(t))))
ai = df[df["matched_skills"].str.len() > 0].copy()
ai["skills_text"] = ai["matched_skills"].apply(", ".join)
ai["salary_mid"] = ai[["salary_min", "salary_max"]].mean(axis=1)

print(f"{len(ai)} AI-related jobs out of {len(df)} unique jobs")

cols = ["title", "company", "location", "salary_min", "salary_max",
        "created", "skills_text", "url"]
ai_out = ai[cols].sort_values("created", ascending=False)

try:
    ai_out.to_csv(OUT_CSV, index=False)
    print(f"Saved {OUT_CSV}")
except PermissionError:
    alt = "ai_jobs_filtered_new.csv"
    ai_out.to_csv(alt, index=False)
    print(f"{OUT_CSV} is open elsewhere, saved as {alt} instead")

if ai.empty:
    raise SystemExit("No AI jobs found. Collect data with AI keywords first.")


def finish(name):
    plt.tight_layout()
    plt.savefig(f"{OUT_DIR}/{name}.png", dpi=150)
    if SHOW:
        plt.show()
    plt.close()


# ------------------------------------------------------------------ 2. CHARTS
# Chart 1: which AI skills appear most
skill_counts = Counter(s for lst in ai["matched_skills"] for s in lst)
sk = pd.Series(skill_counts).sort_values()
sk.plot.barh(figsize=(8, 6), title="AI skills mentioned in Pune job postings")
plt.xlabel("Number of jobs")
finish("01_ai_skills")

# Chart 2: top companies hiring
top_co = ai["company"].value_counts().head(15).sort_values()
top_co.plot.barh(figsize=(8, 6), title="Top companies with AI-related openings")
plt.xlabel("Number of jobs")
finish("02_top_companies")

# Chart 3: postings over time
daily = ai.dropna(subset=["created"]).set_index("created").resample("D").size()
daily.plot(figsize=(9, 4), marker="o", title="AI-related jobs posted per day")
plt.ylabel("Jobs")
finish("03_posted_per_day")

# Chart 4: job role types (based on the title)
def role(title):
    t = str(title).lower()
    if "manager" in t or "lead" in t or "head" in t:
        return "Manager / Lead"
    if "data scientist" in t:
        return "Data Scientist"
    if "analyst" in t:
        return "Analyst"
    if "machine learning" in t or "ml " in t:
        return "ML Engineer"
    if "ai" in t.split() or "genai" in t or "llm" in t:
        return "AI Engineer / Specialist"
    if "developer" in t or "engineer" in t:
        return "Developer / Engineer"
    return "Other"

ai["role_type"] = ai["title"].apply(role)
ai["role_type"].value_counts().sort_values().plot.barh(
    figsize=(8, 4), title="Role types among AI-related jobs")
plt.xlabel("Number of jobs")
finish("04_role_types")

# Chart 5: skill pairs that appear together (top 10)
pairs = Counter()
for lst in ai["matched_skills"]:
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            pairs[(lst[i], lst[j])] += 1
if pairs:
    pp = pd.Series({f"{a} + {b}": n for (a, b), n in pairs.most_common(10)})
    pp.sort_values().plot.barh(figsize=(8, 5), title="Skills that appear together")
    plt.xlabel("Number of jobs")
    finish("05_skill_pairs")

# Chart 6: salary (only if enough jobs list one)
sal = ai["salary_mid"].dropna()
if len(sal) >= 5:
    sal.plot.hist(bins=15, figsize=(8, 4), title="Salary of AI-related jobs (mid-point)")
    plt.xlabel("Salary")
    finish("06_salary")
else:
    print(f"Only {len(sal)} AI jobs list a salary, skipping the salary chart.")

print(f"\nDone. Charts are in ./{OUT_DIR}/")

