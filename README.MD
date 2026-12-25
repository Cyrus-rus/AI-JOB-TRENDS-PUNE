# AI Job Trends - Pune

An automated data pipeline and live dashboard that tracks demand for **GenAI, RAG, LLM and AI-automation** skills in Pune job postings.

**Live dashboard:** https://ai-jobs-pune.streamlit.app/

![Dashboard screenshot](docs/dashboard.png)

## Why I built this

I am an entry-level data analyst based in Pune. I wanted to know which AI skills local employers actually ask for, instead of guessing. So I built a pipeline that collects job postings every day and a dashboard that shows how demand changes over time.

## What it does

- Collects job postings from the Adzuna API every morning, automatically
- Stores every daily snapshot in a SQLite database, so trends build up over time
- Detects AI-related jobs by matching skills (LLM, RAG, LangChain, agents, n8n, NLP and more) in titles and descriptions
- Shows an interactive dashboard: filter by skill, company, date and salary, explore trends, and open apply links

## Architecture

```
GitHub Actions (daily schedule)
        |
        v
collector.py  --->  Adzuna API
        |
        v
jobs.db (SQLite, one snapshot per day, committed to the repo)
        |
        v
app.py (Streamlit + Plotly)  --->  public dashboard
```

## Tech stack

Python, Pandas, SQLite, Requests, Plotly, Streamlit, GitHub Actions

## Dashboard features

- KPI cards: AI-related jobs, companies hiring, median salary, jobs posted in the last 7 days
- Most requested skills and top hiring companies
- Skills that appear together in the same posting
- Trends over time: live postings per keyword, new jobs per day, skill demand per day
- Searchable job list with apply links and CSV download

## Key findings

_Fill these in after a few weeks of data. Examples of the kind of line to write:_

- _"X% of AI postings in Pune mention Python; Y% mention LangChain."_
- _"RAG and LLM appear together in N postings."_
- _"The most active hiring companies are A, B and C."_

## Run it locally

```bash
git clone https://github.com/Cyrus-rus/AI-JOB-TRENDS-PUNE.git
cd AI-JOB-TRENDS-PUNE
pip install -r requirements.txt
streamlit run app.py
```

To collect your own data, get a free key at https://developer.adzuna.com and create a `key.env` file:

## How the automation works

A GitHub Actions workflow (`.github/workflows/collect.yml`) runs `collector.py` every day, appends the new snapshot to `jobs.db`, and commits it. The Streamlit app reads the updated database. API keys are stored as GitHub Secrets and never appear in the code.

## Limitations

- Adzuna returns only postings that are live now, so history starts on the day collection began
- Job descriptions are short snippets, so skill counts are a lower bound
- Many postings list no salary, so salary figures are indicative only
- Adzuna's coverage in India is smaller than on LinkedIn or Naukri, so this is a sample of the market, not all of it

## Future improvements

- Add more cities and roles
- Skill demand forecasting
- Email or Telegram alert for new matching jobs

## Data source and credit

Job data from the [Adzuna API](https://developer.adzuna.com). Not affiliated with Adzuna.

## Author

Mayur - B.Sc. Statistics, Pune. [GitHub](https://github.com/Cyrus-rus) | [LinkedIn](https://www.linkedin.com/in/mayursingh05/)	