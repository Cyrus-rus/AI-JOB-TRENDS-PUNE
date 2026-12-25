"""
AI Job Trends - Pune
Interactive dashboard built on jobs.db (collected daily from the Adzuna API).

Run locally:   streamlit run app.py
"""
import re
import sqlite3
from collections import Counter
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).parent / "jobs.db"

st.set_page_config(page_title="AI Job Trends - Pune", page_icon="📈", layout="wide")

AI_TERMS = [
    "generative ai", "gen ai", "genai", "llm", "llms", "rag", "langchain",
    "llamaindex", "openai", "prompt engineering", "vector database",
    "ai agent", "ai agents", "agentic", "ai automation", "n8n", "nlp",
    "machine learning", "ai engineer", "chatgpt", "hugging face",
]
PATTERN = re.compile(r"\b(?:" + "|".join(map(re.escape, AI_TERMS)) + r")\b")


# ----------------------------------------------------------------- data loading
@st.cache_data(ttl=3600, show_spinner="Loading data...")
def load_data():
    con = sqlite3.connect(DB_PATH)
    postings = pd.read_sql("SELECT * FROM postings", con)
    counts = pd.read_sql("SELECT * FROM daily_counts", con)
    con.close()

    if "url" not in postings.columns:
        postings["url"] = None
    postings["created"] = pd.to_datetime(postings["created"], errors="coerce", utc=True)
    postings["snapshot_date"] = pd.to_datetime(postings["snapshot_date"])
    counts["snapshot_date"] = pd.to_datetime(counts["snapshot_date"])

    text = (postings["title"].fillna("") + " " + postings["description"].fillna("")).str.lower()
    postings["skills"] = text.apply(lambda t: sorted(set(PATTERN.findall(t))))
    postings["salary_mid"] = postings[["salary_min", "salary_max"]].mean(axis=1)

    ai_all = postings[postings["skills"].str.len() > 0].copy()
    return ai_all, counts


if not DB_PATH.exists():
    st.error("jobs.db not found. Run collector.py first (or git pull).")
    st.stop()

ai_all, counts = load_data()
if ai_all.empty:
    st.warning("No AI-related jobs in the database yet.")
    st.stop()

# one row per job: keep the most recent snapshot of each job
first_seen = ai_all.groupby("job_id")["snapshot_date"].min()
latest = (ai_all.sort_values("snapshot_date")
                .drop_duplicates("job_id", keep="last")
                .copy())
latest["first_seen"] = latest["job_id"].map(first_seen)

# ----------------------------------------------------------------- sidebar filters
st.sidebar.header("Filters")

all_skills = sorted({s for lst in latest["skills"] for s in lst})
sel_skills = st.sidebar.multiselect("Skills (match any)", all_skills)

companies = sorted(latest["company"].dropna().unique())
sel_companies = st.sidebar.multiselect("Companies", companies)

kw = st.sidebar.text_input("Search in job title", "")

only_salary = st.sidebar.checkbox("Only jobs that list a salary")

valid_dates = latest["created"].dropna()
if valid_dates.empty:
    date_range = None
else:
    dmin, dmax = valid_dates.min().date(), valid_dates.max().date()
    date_range = st.sidebar.date_input("Posted between", (dmin, dmax),
                                       min_value=dmin, max_value=dmax)

f = latest
if date_range is not None and len(date_range) == 2:
    start = pd.Timestamp(date_range[0], tz="UTC")
    end = pd.Timestamp(date_range[1], tz="UTC") + pd.Timedelta(days=1)
    f = f[f["created"].between(start, end)]
if sel_skills:
    f = f[f["skills"].apply(lambda s: any(x in s for x in sel_skills))]
if sel_companies:
    f = f[f["company"].isin(sel_companies)]
if kw:
    f = f[f["title"].str.contains(kw, case=False, na=False, regex=False)]
if only_salary:
    f = f[f["salary_mid"].notna()]

# ----------------------------------------------------------------- header + KPIs
st.title("📈 AI Job Trends - Pune")
st.caption("GenAI, RAG, LLM and AI-automation openings, collected daily from the Adzuna API.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("AI-related jobs", f"{len(f):,}")
c2.metric("Companies hiring", f"{f['company'].nunique():,}")

sal = f["salary_mid"].dropna()
c3.metric("Median salary", f"{sal.median():,.0f}" if len(sal) >= 3 else "n/a",
          help="Mid-point of the listed salary range. Many jobs list no salary.")

if f["created"].notna().any():
    recent_cut = latest["created"].max() - pd.Timedelta(days=7)
    c4.metric("Posted in last 7 days", f"{(f['created'] >= recent_cut).sum():,}")
else:
    c4.metric("Posted in last 7 days", "n/a")

if f.empty:
    st.info("No jobs match these filters. Try removing one.")
    st.stop()

# ----------------------------------------------------------------- tabs
tab_over, tab_trend, tab_pairs, tab_jobs = st.tabs(
    ["Overview", "Trends over time", "Skills together", "Job list"])

with tab_over:
    left, right = st.columns(2)

    sk = pd.Series(Counter(s for lst in f["skills"] for s in lst)).sort_values()
    fig = px.bar(sk, orientation="h", labels={"value": "Jobs", "index": "Skill"},
                 title="Most requested AI skills")
    fig.update_layout(showlegend=False, yaxis_title=None)
    left.plotly_chart(fig, width="stretch")

    co = f["company"].value_counts().head(15).sort_values()
    fig = px.bar(co, orientation="h", labels={"value": "Jobs", "index": "Company"},
                 title="Top hiring companies")
    fig.update_layout(showlegend=False, yaxis_title=None)
    right.plotly_chart(fig, width="stretch")

    if len(sal) >= 5:
        fig = px.histogram(sal, nbins=15, labels={"value": "Salary (mid-point)"},
                           title="Salary distribution (jobs that list one)")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width="stretch")
    else:
        st.caption("Salary chart appears when at least 5 filtered jobs list a salary.")

with tab_trend:
    n_snaps = ai_all["snapshot_date"].nunique()
    if n_snaps < 2:
        st.info("Only one daily snapshot so far. Trend charts fill in as the "
                "collector runs each day. Come back in a week.")
    else:
        st.caption(f"{n_snaps} daily snapshots collected so far.")

    if not counts.empty:
        fig = px.line(counts, x="snapshot_date", y="total_postings",
                      color="search_term", markers=True,
                      title="Total live postings per search keyword",
                      labels={"snapshot_date": "Snapshot date",
                              "total_postings": "Live postings",
                              "search_term": "Keyword"})
        st.plotly_chart(fig, width="stretch")

    first_day = first_seen.min()
    new_jobs = (f[f["first_seen"] > first_day]
                .groupby("first_seen").size().reset_index(name="new_jobs"))
    if not new_jobs.empty:
        fig = px.bar(new_jobs, x="first_seen", y="new_jobs",
                     title="New AI jobs appearing each day",
                     labels={"first_seen": "First seen", "new_jobs": "New jobs"})
        st.plotly_chart(fig, width="stretch")
        st.caption("The very first snapshot is left out, because every job looks "
                   "'new' on day one.")

    sk_time = (ai_all[["snapshot_date", "job_id", "skills"]].explode("skills")
               .groupby(["snapshot_date", "skills"])["job_id"].nunique()
               .reset_index(name="jobs"))
    top = sk_time.groupby("skills")["jobs"].sum().nlargest(8).index
    sk_time = sk_time[sk_time["skills"].isin(top)]
    if sk_time["snapshot_date"].nunique() >= 2:
        fig = px.line(sk_time, x="snapshot_date", y="jobs", color="skills",
                      markers=True, title="Skill demand over time (top 8 skills)",
                      labels={"snapshot_date": "Snapshot date", "jobs": "Jobs",
                              "skills": "Skill"})
        st.plotly_chart(fig, width="stretch")

with tab_pairs:
    pairs = Counter()
    for lst in f["skills"]:
        for i in range(len(lst)):
            for j in range(i + 1, len(lst)):
                pairs[(lst[i], lst[j])] += 1
    if pairs:
        pp = pd.Series({f"{a} + {b}": n for (a, b), n in pairs.most_common(15)})
        pp = pp.sort_values()
        fig = px.bar(pp, orientation="h", labels={"value": "Jobs", "index": "Skill pair"},
                     title="Skills that appear together in the same posting")
        fig.update_layout(showlegend=False, yaxis_title=None)
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("No job in the current selection mentions two or more skills.")

with tab_jobs:
    show = f.sort_values("created", ascending=False).copy()
    show["skills"] = show["skills"].apply(", ".join)
    show["posted"] = show["created"].dt.strftime("%Y-%m-%d")
    cols = ["title", "company", "location", "posted", "salary_min",
            "salary_max", "skills", "url"]
    st.dataframe(
        show[cols],
        width="stretch",
        hide_index=True,
        column_config={
            "url": st.column_config.LinkColumn("Apply", display_text="Open"),
            "salary_min": st.column_config.NumberColumn("Salary min", format="%d"),
            "salary_max": st.column_config.NumberColumn("Salary max", format="%d"),
        },
    )
    st.download_button("Download this list as CSV",
                       show[cols].to_csv(index=False).encode("utf-8"),
                       file_name="ai_jobs.csv", mime="text/csv")
    if show["url"].isna().all():
        st.caption("Apply links appear for jobs collected after the url column was added.")

st.divider()
st.caption("Data: Adzuna API (adzuna.com). Skills are matched from job-title and "
           "description snippets, so counts are a lower bound. Updated daily.")