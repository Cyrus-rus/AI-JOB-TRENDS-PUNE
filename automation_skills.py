SKILLS = ["generative ai", "llm", "rag", "langchain", "llamaindex",
          "openai", "prompt engineering", "vector database", "pinecone",
          "faiss", "chroma", "hugging face", "agentic", "ai agent",
          "n8n", "zapier", "python", "fastapi", "nlp", "azure", "aws"]

import sqlite3, pandas as pd
con = sqlite3.connect("jobs.db")
jobs = pd.read_sql("""
    SELECT DISTINCT title, company, location, salary_min, salary_max, created, url
    FROM postings
    ORDER BY created DESC
""", con)
print(jobs.head(30))
jobs.to_csv("ai_jobs.csv", index=False)