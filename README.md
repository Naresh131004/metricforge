# MetricForge: Governed Semantic Layer & Context-Aware Agent Engine

**MetricForge** is a low-latency semantic layer and context-aware AI workbench engineered for **Ads Marketing Finance**. Instead of letting LLMs generate error-prone freehand SQL against raw warehouse tables, MetricForge routes natural-language questions through a declarative YAML metric catalog (`metrics.yaml`), resolves caller role context, and compiles deterministic DuckDB queries over a partitioned Parquet Star Schema.

## Architecture Overview

~~~mermaid
flowchart LR
    U[User / Analyst] --> UI[Streamlit Workbench]
    UI --> LLM[Gemini 2.5 Flash Intent Router]
    LLM -->|Typed JSON Schema| COMP[Python Semantic Compiler]
    YAML[(metrics.yaml v2.4.1)] --> COMP
    CTX[Role & Filter Context] --> COMP
    COMP -->|Deterministic CTE SQL| DDB[(DuckDB Engine)]
    DDB <--> PQ[(Partitioned Parquet Lakehouse)]
    DDB --> UI
~~~

## Core Engineering Problems Solved

1. **Eliminating Metric Drift & Join Fan-Out:** Financial KPIs (`Net_ROAS`, `Budget_Pacing_Pct`, `CPA_Blended`) are defined once in version-controlled YAML. The compiler isolates fact aggregations from campaign budget aggregations in separate CTEs before joining, preventing spend double-counting.
2. **Role-Based Context Governance:** Dynamically swaps underlying revenue definitions based on caller identity—serving GAAP/accrual recognized revenue (net of estimated returns) to **Finance Partners** and real-time attributed revenue to **Marketing Managers**.
3. **Sub-Second Analytical Latency & Auditability:** Executes embedded vectorized scans over 500K+ partitioned ad-spend records in **~220 ms** (cold scan) and **<1 ms** on repeat cache hits, surfacing the exact compiled SQL and YAML lineage alongside every response.

## Local Quickstart (8 GB RAM Friendly)

~~~bash
git clone https://github.com/<YOUR_USERNAME>/metricforge.git
cd metricforge
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
echo 'GEMINI_API_KEY="your_api_key_here"' > .env
python setup_warehouse.py
streamlit run app.py
~~~
