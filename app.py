"""
AI Job Trends - Pune  (v2: friendlier first visit, animations, job cards)
Interactive dashboard built on jobs.db (collected daily from the Adzuna API).

Run locally:   streamlit run app.py
"""
import html
import re
import sqlite3
from collections import Counter
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).parent / "jobs.db"

st.set_page_config(page_title="AI Job Trends - Pune", page_icon="📈", layout="wide")

PALETTE = ["#7C6CF0", "#22D3EE", "#F472B6", "#FBBF24",
           "#34D399", "#60A5FA", "#FB923C", "#A78BFA"]

AI_TERMS = [
    "generative ai", "gen ai", "genai", "llm", "llms", "rag", "langchain",
    "llamaindex", "openai", "prompt engineering", "vector database",
    "ai agent", "ai agents", "agentic", "ai automation", "n8n", "nlp",
    "machine learning", "ai engineer", "chatgpt", "hugging face",
]
PATTERN = re.compile(r"\b(?:" + "|".join(map(re.escape, AI_TERMS)) + r")\b")

# ----------------------------------------------------------------- styling
CSS = """<style>
@property --n { syntax: '<integer>'; inherits: false; initial-value: 0; }
@keyframes count { from { --n: 0; } }
@keyframes fadeUp { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@keyframes shift { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 rgba(74,222,128,.7); } 70% { box-shadow: 0 0 0 8px rgba(74,222,128,0); } 100% { box-shadow: 0 0 0 0 rgba(74,222,128,0); } }

.block-container { padding-top: 2rem; max-width: 1200px; }
footer { visibility: hidden; }

.hero { background: linear-gradient(120deg, #7C6CF0, #22D3EE, #7C6CF0); background-size: 200% 200%;
        border-radius: 20px; padding: 2rem 2.2rem; color: #fff; margin-bottom: 1.2rem;
        animation: fadeUp .7s ease both, shift 14s ease infinite; }
.hero h1 { margin: 0; font-size: 2.2rem; line-height: 1.2; color: #fff; }
.hero p { margin: .5rem 0 0; font-size: 1.05rem; opacity: .95; max-width: 46rem; }
.badge { display: inline-flex; align-items: center; margin-top: 1rem; padding: .25rem .8rem;
         border-radius: 999px; background: rgba(255,255,255,.22); font-size: .82rem; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: #4ade80; margin-right: 8px;
       animation: pulse 1.8s infinite; }

.kpi { background: rgba(124,108,240,.12); border: 1px solid rgba(124,108,240,.3); border-radius: 16px;
       padding: 1rem 1.2rem; transition: transform .2s ease, box-shadow .2s ease; animation: fadeUp .6s ease both; }
.kpi:hover { transform: translateY(-4px); box-shadow: 0 10px 24px rgba(124,108,240,.28); }
.kpi .label { font-size: .85rem; opacity: .75; }
.kpi .value { font-size: 2rem; font-weight: 700; line-height: 1.3; }
.count { counter-reset: num var(--n); animation: count 1.3s ease-out both; }
.count::after { content: counter(num); }

.insight { border-left: 4px solid #22D3EE; background: rgba(34,211,238,.08); border-radius: 8px;
           padding: .7rem 1rem; margin-bottom: .6rem; animation: fadeUp .6s ease both; }

.job { border: 1px solid rgba(128,128,128,.28); border-radius: 14px; padding: .9rem 1.1rem; margin-bottom: .8rem;
       transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease; animation: fadeUp .5s ease both; }
.job:hover { transform: translateY(-3px); border-color: #7C6CF0; box-shadow: 0 8px 20px rgba(124,108,240,.2); }
.job-top { display: flex; justify-content: space-between; gap: 1rem; align-items: baseline; flex-wrap: wrap; }
.job-title { font-weight: 650; font-size: 1.05rem; }
.sal { color: #34D399; font-weight: 600; white-space: nowrap; }
.job-meta { opacity: .7; font-size: .88rem; margin: .15rem 0 .45rem; }
.chip { display: inline-block; background: rgba(124,108,240,.2); border-radius: 999px;
        padding: .08rem .65rem; font-size: .76rem; margin: .15rem .3rem 0 0; }
.apply { display: inline-block; margin-top: .6rem; font-size: .85rem; font-weight: 600;
         color: #22D3EE !important; text-decoration: none; }
.apply:hover { text-decoration: underline; }

[data-testid="stPlotlyChart"] { animation: fadeUp .7s ease both; }
button[data-baseweb="tab"] { font-weight: 600; }

@media (max-width: 640px) {
  .hero { padding: 1.3rem; } .hero h1 { font-size: 1.55rem; } .kpi .value { font-size: 1.6rem; }
}
@media (prefers-reduced-motion: reduce) {
  * { animation: none !important; transition: none !important; }
}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------- helpers
def esc(x):
    """Escape text from the data before placing it in HTML."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return ""
    return html.escape(str(x)).replace("$", "&#36;")


def lakh(v):
    return f"₹{v / 1e5:.1f}L"


def fmt_salary(lo, hi):
    lo = None if pd.isna(lo) else lo
    hi = None if pd.isna(hi) else hi
    if lo and hi and lo != hi:
        return f"{lakh(lo)} – {lakh(hi)}"
    v = lo or hi
    return lakh(v) if v else ""


def posted_ago(ts):
    if pd.isna(ts):
        return ""
    d = (pd.Timestamp.now(tz="UTC") - ts).days
    return "Posted today" if d <= 0 else "Posted 1 day ago" if d == 1 else f"Posted {d} days ago"


def kpi(label, value, i, count=False):
    delay = f"animation-delay:{i * 0.1:.1f}s"
    if count:
        return (f'<div class="kpi" style="{delay}"><div class="label">{label}</div>'
                f'<div class="value count" style="--n:{int(value)}"></div></div>')
    return (f'<div class="kpi" style="{delay}"><div class="label">{label}</div>'
            f'<div class="value">{esc(value)}</div></div>')


def tidy(fig, height=380, legend=True):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=50, b=10), showlegend=legend)
    return fig


def job_card(r, i):
    chips = "".join(f'<span class="chip">{esc(s)}</span>' for s in r["skills"])
    sal = fmt_salary(r["salary_min"], r["salary_max"])
    sal_html = f'<span class="sal">{esc(sal)}</span>' if sal else ""
    meta = " · ".join(x for x in [esc(r["company"]), esc(r["location"]), posted_ago(r["created"])] if x)
    url = r["url"]
    link = ""
    if isinstance(url, str) and url.startswith(("http://", "https://")):
        link = (f'<a class="apply" href="{html.escape(url, quote=True)}" target="_blank" '
                f'rel="noopener noreferrer">Open posting ↗</a>')
    delay = f"animation-delay:{min(i, 11) * 0.05:.2f}s"
    return (f'<div class="job" style="{delay}"><div class="job-top">'
            f'<div class="job-title">{esc(r["title"])}</div>{sal_html}</div>'
            f'<div class="job-meta">{meta}</div><div>{chips}</div>{link}</div>')


# ----------------------------------------------------------------- data
@st.cache_data(ttl=3600, show_spinner="Loading the latest job data...")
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
    return postings[postings["skills"].str.len() > 0].copy(), counts


if not DB_PATH.exists():
    st.error("jobs.db not found. Run collector.py first (or git pull).")
    st.stop()

ai_all, counts = load_data()
if ai_all.empty:
    st.warning("No AI-related jobs in the database yet.")
    st.stop()

first_seen = ai_all.groupby("job_id")["snapshot_date"].min()
latest = (ai_all.sort_values("snapshot_date")
                .drop_duplicates("job_id", keep="last").copy())
latest["first_seen"] = latest["job_id"].map(first_seen)

last_update = ai_all["snapshot_date"].max()
n_snaps = ai_all["snapshot_date"].nunique()

# ----------------------------------------------------------------- hero
st.markdown(
    '<div class="hero"><h1>📈 AI Job Trends · Pune</h1>'
    '<p>Which skills are Pune employers asking for in GenAI, RAG and AI-automation roles? '
    'Explore live job data, refreshed every morning.</p>'
    f'<span class="badge"><span class="dot"></span>Updated {last_update:%d %b %Y} · '
    f'{n_snaps} daily snapshot{"s" if n_snaps != 1 else ""}</span></div>',
    unsafe_allow_html=True)

with st.expander("New here? How to use this dashboard"):
    st.markdown(
        "1. **Pick skills** in the chips below. The whole page updates.\n"
        "2. Use the **sidebar** to filter by company, title, salary or date.\n"
        "3. Open **Trends over time** and press ▶ to watch skill demand change day by day.\n"
        "4. Browse real openings in **Job list**, with links to the original posting."
    )

# ----------------------------------------------------------------- filters
freq = Counter(s for lst in latest["skills"] for s in lst)
skill_options = [s for s, _ in freq.most_common()]

st.markdown("**Start here: pick one or more skills** (leave empty to see everything)")
sel_skills = st.pills("Skills", skill_options, selection_mode="multi",
                      key="skills", label_visibility="collapsed") or []

valid_dates = latest["created"].dropna()
date_bounds = (valid_dates.min().date(), valid_dates.max().date()) if not valid_dates.empty else None


def reset_filters():
    st.session_state["skills"] = []
    st.session_state["companies"] = []
    st.session_state["kw"] = ""
    st.session_state["only_salary"] = False
    if date_bounds:
        st.session_state["date_range"] = date_bounds


st.sidebar.header("More filters")
sel_companies = st.sidebar.multiselect("Companies", sorted(latest["company"].dropna().unique()),
                                       key="companies")
kw = st.sidebar.text_input("Search in job title", key="kw")
only_salary = st.sidebar.checkbox("Only jobs that list a salary", key="only_salary")
date_range = None
if date_bounds:
    date_range = st.sidebar.date_input("Posted between", date_bounds, min_value=date_bounds[0],
                                       max_value=date_bounds[1], key="date_range")
st.sidebar.button("↺ Reset all filters", on_click=reset_filters, width="stretch")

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

if f.empty:
    st.info("No jobs match these filters. Try removing a skill or press **Reset all filters** in the sidebar.")
    st.stop()

st.caption(f"Showing {len(f):,} of {len(latest):,} AI-related jobs")

# ----------------------------------------------------------------- KPI cards
sal = f["salary_mid"].dropna()
recent_cut = latest["created"].max() - pd.Timedelta(days=7)
recent = int((f["created"] >= recent_cut).sum()) if f["created"].notna().any() else 0

cols = st.columns(4)
cols[0].markdown(kpi("AI-related jobs", len(f), 0, count=True), unsafe_allow_html=True)
cols[1].markdown(kpi("Companies hiring", f["company"].nunique(), 1, count=True), unsafe_allow_html=True)
cols[2].markdown(kpi("Median salary", lakh(sal.median()) if len(sal) >= 3 else "n/a", 2),
                 unsafe_allow_html=True)
cols[3].markdown(kpi("Posted in last 7 days", recent, 3, count=True), unsafe_allow_html=True)

# ----------------------------------------------------------------- quick insights
skill_counts = Counter(s for lst in f["skills"] for s in lst)
pair_counts = Counter()
for lst in f["skills"]:
    for a in range(len(lst)):
        for b in range(a + 1, len(lst)):
            pair_counts[(lst[a], lst[b])] += 1

insights = []
if skill_counts:
    s, n = skill_counts.most_common(1)[0]
    insights.append(f"🔥 <b>{esc(s)}</b> is the most requested skill, in {n / len(f):.0%} of these jobs.")
top_co = f["company"].value_counts()
if not top_co.empty:
    insights.append(f"🏢 <b>{esc(top_co.index[0])}</b> has the most openings ({top_co.iloc[0]}).")
if pair_counts:
    (a, b), n = pair_counts.most_common(1)[0]
    insights.append(f"🤝 <b>{esc(a)}</b> and <b>{esc(b)}</b> appear together most often ({n} jobs).")
if len(sal) >= 3:
    insights.append(f"💰 Listed salaries have a median of <b>{lakh(sal.median())}</b> "
                    f"({len(sal)} jobs list one).")

st.markdown("#### 💡 Quick insights")
ic = st.columns(2)
for i, text in enumerate(insights):
    ic[i % 2].markdown(f'<div class="insight" style="animation-delay:{i * 0.1:.1f}s">{text}</div>',
                       unsafe_allow_html=True)

# ----------------------------------------------------------------- tabs
tab_over, tab_trend, tab_pairs, tab_jobs = st.tabs(
    ["Overview", "Trends over time", "Skills together", "Job list"])

with tab_over:
    left, right = st.columns(2)

    sk = pd.DataFrame(skill_counts.most_common(), columns=["skill", "jobs"]).sort_values("jobs")
    fig = px.bar(sk, x="jobs", y="skill", orientation="h", title="Most requested AI skills",
                 color_discrete_sequence=[PALETTE[0]])
    fig.update_layout(yaxis_title=None, xaxis_title="Jobs")
    left.plotly_chart(tidy(fig, 420, legend=False), width="stretch")

    co = f["company"].value_counts().head(15).rename_axis("company").reset_index(name="jobs")
    fig = px.bar(co.sort_values("jobs"), x="jobs", y="company", orientation="h",
                 title="Top hiring companies", color_discrete_sequence=[PALETTE[1]])
    fig.update_layout(yaxis_title=None, xaxis_title="Jobs")
    right.plotly_chart(tidy(fig, 420, legend=False), width="stretch")

    if len(sal) >= 5:
        fig = px.histogram(sal, nbins=15, labels={"value": "Salary (mid-point)"},
                           title="Salary distribution (jobs that list one)",
                           color_discrete_sequence=[PALETTE[2]])
        st.plotly_chart(tidy(fig, 340, legend=False), width="stretch")
    else:
        st.caption("The salary chart appears when at least 5 filtered jobs list a salary.")

with tab_trend:
    if n_snaps < 2:
        st.info("Only one daily snapshot so far. Trend charts fill in as the collector runs each "
                "day, so come back in a few days.")
    else:
        st.caption(f"{n_snaps} daily snapshots collected so far. Trend charts show all AI jobs, "
                   "not just the filtered ones.")

    sk_time = (ai_all[["snapshot_date", "job_id", "skills"]].explode("skills")
               .groupby(["snapshot_date", "skills"])["job_id"].nunique().reset_index(name="jobs"))
    top = sk_time.groupby("skills")["jobs"].sum().nlargest(10).index.tolist()
    if sk_time["snapshot_date"].nunique() >= 2:
        grid = (sk_time[sk_time["skills"].isin(top)]
                .pivot(index="skills", columns="snapshot_date", values="jobs").fillna(0))
        race = grid.reset_index().melt(id_vars="skills", var_name="snapshot_date", value_name="jobs")
        race = race.sort_values("snapshot_date")
        race["day"] = pd.to_datetime(race["snapshot_date"]).dt.strftime("%d %b")
        fig = px.bar(race, x="jobs", y="skills", orientation="h", animation_frame="day",
                     color="skills", color_discrete_sequence=PALETTE,
                     category_orders={"skills": top[::-1]},
                     range_x=[0, max(1, race["jobs"].max()) * 1.1],
                     title="Skill demand day by day (press ▶)")
        fig.update_layout(yaxis_title=None, xaxis_title="Jobs")
        st.plotly_chart(tidy(fig, 480, legend=False), width="stretch")

    if not counts.empty:
        fig = px.line(counts, x="snapshot_date", y="total_postings", color="search_term",
                      markers=True, color_discrete_sequence=PALETTE,
                      title="Total live postings per search keyword",
                      labels={"snapshot_date": "Snapshot date", "total_postings": "Live postings",
                              "search_term": "Keyword"})
        st.plotly_chart(tidy(fig), width="stretch")

    new_jobs = (latest[latest["first_seen"] > first_seen.min()]
                .groupby("first_seen").size().reset_index(name="new_jobs"))
    if not new_jobs.empty:
        fig = px.bar(new_jobs, x="first_seen", y="new_jobs", title="New AI jobs appearing each day",
                     labels={"first_seen": "First seen", "new_jobs": "New jobs"},
                     color_discrete_sequence=[PALETTE[4]])
        st.plotly_chart(tidy(fig, 340, legend=False), width="stretch")
        st.caption("The very first snapshot is left out, because every job looks 'new' on day one.")

with tab_pairs:
    if pair_counts:
        pp = pd.DataFrame([(f"{a} + {b}", n) for (a, b), n in pair_counts.most_common(15)],
                          columns=["pair", "jobs"]).sort_values("jobs")
        fig = px.bar(pp, x="jobs", y="pair", orientation="h",
                     title="Skills that appear together in the same posting",
                     color_discrete_sequence=[PALETTE[5]])
        fig.update_layout(yaxis_title=None, xaxis_title="Jobs")
        st.plotly_chart(tidy(fig, 480, legend=False), width="stretch")
    else:
        st.info("No job in the current selection mentions two or more skills.")

with tab_jobs:
    show = f.sort_values("created", ascending=False).copy()
    view = st.radio("View", ["Cards", "Table"], horizontal=True, label_visibility="collapsed")

    if view == "Cards":
        st.session_state.setdefault("n_cards", 12)
        n = st.session_state["n_cards"]
        cards = "".join(job_card(r, i) for i, (_, r) in enumerate(show.head(n).iterrows()))
        st.markdown(cards, unsafe_allow_html=True)
        if n < len(show):
            st.button(f"Show more ({len(show) - n} left)",
                      on_click=lambda: st.session_state.update(n_cards=st.session_state["n_cards"] + 12))
    else:
        tbl = show.copy()
        tbl["skills"] = tbl["skills"].apply(", ".join)
        tbl["posted"] = tbl["created"].dt.strftime("%Y-%m-%d")
        cols_t = ["title", "company", "location", "posted", "salary_min", "salary_max", "skills", "url"]
        st.dataframe(
            tbl[cols_t], width="stretch", hide_index=True,
            column_config={
                "url": st.column_config.LinkColumn("Apply", display_text="Open"),
                "salary_min": st.column_config.NumberColumn("Salary min", format="%d"),
                "salary_max": st.column_config.NumberColumn("Salary max", format="%d"),
            })

    csv = show.assign(skills=show["skills"].apply(", ".join))[
        ["title", "company", "location", "created", "salary_min", "salary_max", "skills", "url"]
    ].to_csv(index=False).encode("utf-8")
    st.download_button("⬇ Download this list as CSV", csv, file_name="ai_jobs.csv", mime="text/csv")
    if show["url"].isna().all():
        st.caption("Apply links appear for jobs collected after the url column was added.")

st.divider()
st.caption("Data: Adzuna API (adzuna.com). Skills are matched from job-title and description snippets, "
           "so counts are a lower bound. Updated daily. Built with Python, SQLite, GitHub Actions and Streamlit.")