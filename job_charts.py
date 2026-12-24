"""
EDA for jobs.db created by job_trends_adzuna.py
    pip install matplotlib
Run from the same folder as jobs.db:  python eda_jobs.py
Charts are saved as PNG files in an 'eda_charts' folder.
"""
import os
import re
import sqlite3

import matplotlib.pyplot as plt
import pandas as pd

DB_PATH = "jobs.db"
OUT = "eda_charts"
os.makedirs(OUT, exist_ok=True)
pd.set_option("display.width", 150)
pd.set_option("display.max_columns", 20)

con = sqlite3.connect(DB_PATH)
postings = pd.read_sql("SELECT * FROM postings", con)
counts = pd.read_sql("SELECT * FROM daily_counts", con)
skills = pd.read_sql("SELECT * FROM skill_counts", con)
con.close()

# ---------------------------------------------------------------- 1. overview
print("\n=== 1. OVERVIEW ===")
print("Rows:", len(postings), "| Snapshots:", postings["snapshot_date"].nunique())
print(postings.dtypes)
print("\nMissing values (%):")
print((postings.isna().mean() * 100).round(1).sort_values(ascending=False))

# ---------------------------------------------------------------- 2. cleaning
postings["created"] = pd.to_datetime(postings["created"], errors="coerce", utc=True)
postings["snapshot_date"] = pd.to_datetime(postings["snapshot_date"])
before = len(postings)
# the same job can match several keywords, so keep one row per job per snapshot
unique = postings.drop_duplicates(subset=["snapshot_date", "job_id"]).copy()
print(f"\nDuplicates removed: {before - len(unique)} (kept {len(unique)} unique jobs)")

unique["salary_mid"] = unique[["salary_min", "salary_max"]].mean(axis=1)
unique["age_days"] = (
    unique["snapshot_date"].dt.tz_localize("UTC") - unique["created"]
).dt.days

# ---------------------------------------------------------------- 3. demand
print("\n=== 3. TOTAL POSTINGS PER KEYWORD ===")
latest = counts[counts["snapshot_date"] == counts["snapshot_date"].max()]
latest = latest.sort_values("total_postings", ascending=False)
print(latest[["search_term", "total_postings"]].to_string(index=False))

ax = latest.plot.barh(x="search_term", y="total_postings", legend=False, figsize=(8, 4))
ax.invert_yaxis()
ax.set_title("Total postings by keyword (latest snapshot)")
plt.tight_layout()
plt.savefig(f"{OUT}/01_demand_by_keyword.png", dpi=150)
plt.close()

# ---------------------------------------------------------------- 4. companies, titles, locations
print("\n=== 4. TOP COMPANIES ===")
top_co = unique["company"].value_counts().head(15)
print(top_co)
top_co.sort_values().plot.barh(figsize=(8, 5), title="Top hiring companies")
plt.tight_layout()
plt.savefig(f"{OUT}/02_top_companies.png", dpi=150)
plt.close()

print("\n=== TOP JOB TITLES ===")
print(unique["title"].str.lower().str.strip().value_counts().head(15))

print("\n=== TOP LOCATIONS ===")
print(unique["location"].value_counts().head(10))

print("\n=== CATEGORIES ===")
print(unique["category"].value_counts().head(10))

# ---------------------------------------------------------------- 5. salary
print("\n=== 5. SALARY ===")
sal = unique.dropna(subset=["salary_mid"])
print(f"Jobs with salary: {len(sal)} of {len(unique)} ({len(sal)/len(unique):.0%})")
if len(sal) > 5:
    print(sal["salary_mid"].describe().round(0))
    sal["salary_mid"].plot.hist(bins=25, figsize=(8, 4), title="Salary distribution (mid-point)")
    plt.xlabel("Salary")
    plt.tight_layout()
    plt.savefig(f"{OUT}/03_salary_hist.png", dpi=150)
    plt.close()

    print("\nMedian salary by keyword:")
    print(sal.groupby("search_term")["salary_mid"].agg(["count", "median"]).round(0)
          .sort_values("median", ascending=False))

# ---------------------------------------------------------------- 6. skills
print("\n=== 6. SKILL DEMAND ===")
latest_sk = skills[skills["snapshot_date"] == skills["snapshot_date"].max()]
agg = latest_sk.groupby("skill")[["mentions", "sample_size"]].sum()
agg["pct_of_jobs"] = (agg["mentions"] / agg["sample_size"] * 100).round(1)
agg = agg.sort_values("pct_of_jobs", ascending=False)
print(agg)
agg["pct_of_jobs"].sort_values().plot.barh(figsize=(8, 5), title="% of job descriptions mentioning each skill")
plt.tight_layout()
plt.savefig(f"{OUT}/04_skills.png", dpi=150)
plt.close()

# ---------------------------------------------------------------- 7. freshness
print("\n=== 7. POSTING AGE (days since posted) ===")
print(unique["age_days"].describe().round(1))
unique["age_days"].dropna().clip(upper=60).plot.hist(bins=30, figsize=(8, 4), title="How old are the postings (days, capped at 60)")
plt.tight_layout()
plt.savefig(f"{OUT}/05_posting_age.png", dpi=150)
plt.close()

print(f"\nDone. Charts saved in ./{OUT}/")
plt.show()
