# 📊 MetricForge: Governed Semantic Layer & Context-Aware Agent Engine

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-Embedded_OLAP-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)
![Gemini](https://img.shields.io/badge/Gemini_2.5_Flash-Intent_Router-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Workbench-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Parquet](https://img.shields.io/badge/Apache_Parquet-Partitioned_Lakehouse-50ABF1?style=for-the-badge)

> **Built for Ads Marketing Finance Workflows:** Replaces error-prone freehand LLM SQL generation with a YAML-governed semantic compiler, role-based revenue resolution, and sub-second DuckDB execution over a 500K-row partitioned Star Schema.

---

## 🖥️ Interactive Workbench Preview

### 1. Role-Based Semantic Execution & SQL Lineage Trace
![MetricForge Main Dashboard](docs/dashboard_main.png)

### 2. Sub-Millisecond Query Plan Caching & YAML Governance
![MetricForge YAML & Cache Hit](docs/cache_and_yaml.png)

---

## 🏗️ System Architecture

~~~mermaid
flowchart LR
    U[User / Analyst] --> UI[Streamlit Workbench]
    UI --> LLM[Gemini 2.5 Flash Intent Router]
    LLM -->|Pydantic Typed JSON| COMP[Python Semantic Compiler]
    YAML[(metrics.yaml v2.4.1)] --> COMP
    CTX[Role & Filter Context] --> COMP
    COMP -->|Deterministic CTE SQL| DDB[(DuckDB Engine)]
    DDB <--> PQ[(Partitioned Parquet Lakehouse)]
    DDB --> UI
~~~

---

## 🔍 Click to Inspect Technical Internals

<details>
<summary><strong>📐 1. View Governed Metric Definitions (<code>semantic/metrics.yaml</code>)</strong></summary>

~~~yaml
roles:
  finance:
    label: "Finance Partner (GAAP / Accrual)"
    revenue_column: "accrual_recognized_rev"
  marketing:
    label: "Marketing Manager (Real-Time Attributed)"
    revenue_column: "attributed_rev"

metrics:
  Net_ROAS:
    role_dependent: true
    formula_template: "ROUND(fa.total_rev / NULLIF(fa.total_net_spend, 0), 2)"
  Budget_Pacing_Pct:
    role_dependent: false
    formula_template: "ROUND((fa.total_net_spend / NULLIF(ba.period_budget, 0)) * 100, 1)"
  CPA_Blended:
    role_dependent: false
    formula_template: "ROUND(fa.total_net_spend / NULLIF(fa.total_conversions, 0), 2)"
~~~
</details>

<details>
<summary><strong>⚙️ 2. View Sample Deterministically Compiled SQL (Anti-Fan-Out CTEs)</strong></summary>

~~~sql
WITH filtered_campaigns AS (
    SELECT campaign_id, channel_name, region, campaign_name, allocated_budget
    FROM dim_campaign
    WHERE 1=1 AND region = 'US'
),
fact_agg AS (
    SELECT
        c.channel_name,
        SUM(f.net_spend) AS total_net_spend,
        SUM(f.accrual_recognized_rev) AS total_rev,
        SUM(f.conversions) AS total_conversions
    FROM fact_ad_spend_daily f
    JOIN filtered_campaigns c ON f.campaign_id = c.campaign_id
    JOIN dim_fiscal_calendar d ON f.date_key = d.date_key
    WHERE 1=1 AND d.fiscal_quarter = 'Q4-2026'
    GROUP BY c.channel_name
),
budget_agg AS (
    SELECT
        channel_name,
        SUM(allocated_budget) * (0.25) AS period_budget
    FROM filtered_campaigns
    GROUP BY channel_name
)
SELECT
    fa.channel_name,
    ROUND(fa.total_rev / NULLIF(fa.total_net_spend, 0), 2) AS Net_ROAS,
    ROUND((fa.total_net_spend / NULLIF(ba.period_budget, 0)) * 100, 1) AS Budget_Pacing_Pct
FROM fact_agg fa
JOIN budget_agg ba ON fa.channel_name = ba.channel_name
ORDER BY fa.channel_name;
~~~
</details>

<details>
<summary><strong>🗄️ 3. View Star Schema & Performance Benchmarks (8 GB RAM Profile)</strong></summary>

* **`fact_ad_spend_daily` (500,000 rows):** Partitioned on disk by `fiscal_quarter` (`Q1-2026` to `Q4-2026`) in Apache Parquet format.
* **`dim_campaign` & `dim_fiscal_calendar`:** Conformed dimensions supporting region, channel, target ROAS, and fiscal boundary slicing.
* **Measured Latency:** ~220 ms cold Parquet scan | <1 ms repeat cache hit | <450 MB peak RAM footprint.
</details>

---

## 🚀 Run Locally in 60 Seconds

~~~bash
git clone https://github.com/Naresh131004/metricforge.git
cd metricforge
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
echo 'GEMINI_API_KEY="your_api_key_here"' > .env
python setup_warehouse.py
streamlit run app.py
~~~
