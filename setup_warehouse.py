import os
import numpy as np
import pandas as pd
import duckdb

def build_warehouse():
    np.random.seed(42)
    os.makedirs("data/parquet", exist_ok=True)

    print("1. Building dimension tables...")
    n_campaigns = 60
    channels = ["Search - Brand", "Search - Non-Brand", "Video - Display", "Video - In-Stream", "Sponsored Products"]
    regions = ["US", "EU", "IN", "JP"]

    dim_campaign = pd.DataFrame({
        "campaign_id": [f"CMP_{1000 + i}" for i in range(n_campaigns)],
        "campaign_name": [f"Ads_Promo_{regions[i % 4]}_{i+1:02d}" for i in range(n_campaigns)],
        "channel_name": np.random.choice(channels, size=n_campaigns),
        "region": np.random.choice(regions, size=n_campaigns, p=[0.45, 0.25, 0.20, 0.10]),
        "target_roas": np.round(np.random.uniform(3.2, 4.8, size=n_campaigns), 2),
        "allocated_budget": np.round(np.random.uniform(150000, 850000, size=n_campaigns), 2)
    })

    dates = pd.date_range(start="2026-01-01", end="2026-12-31", freq="D")
    dim_fiscal_calendar = pd.DataFrame({
        "date_key": dates.strftime("%Y-%m-%d"),
        "fiscal_year": 2026,
        "fiscal_quarter": "Q" + dates.quarter.astype(str) + "-2026",
        "fiscal_month": dates.strftime("%Y-%m"),
        "is_peak_event": dates.month.isin([7, 11, 12])
    })

    print("2. Generating 500,000 Ads Finance records...")
    n_rows = 500_000
    sampled_dates = np.random.choice(dim_fiscal_calendar["date_key"].values, size=n_rows)
    sampled_campaigns = np.random.choice(dim_campaign["campaign_id"].values, size=n_rows)

    clicks = np.random.poisson(lam=120, size=n_rows) + 5
    impressions = clicks * np.random.randint(15, 45, size=n_rows)
    cpc = np.random.uniform(0.40, 2.20, size=n_rows)

    gross_spend = np.round(clicks * cpc, 2)
    ivt_credit = np.round(gross_spend * np.random.uniform(0.02, 0.06, size=n_rows), 2)
    net_spend = np.round(gross_spend - ivt_credit, 2)

    roas_multiplier = np.random.uniform(2.8, 5.4, size=n_rows)
    attributed_rev = np.round(net_spend * roas_multiplier, 2)
    accrual_recognized_rev = np.round(attributed_rev * np.random.uniform(0.86, 0.92, size=n_rows), 2)
    conversions = np.maximum(1, (clicks * np.random.uniform(0.03, 0.12, size=n_rows)).astype(int))

    fact_ad_spend_daily = pd.DataFrame({
        "date_key": sampled_dates,
        "campaign_id": sampled_campaigns,
        "impressions": impressions,
        "clicks": clicks,
        "gross_spend": gross_spend,
        "ivt_credit": ivt_credit,
        "net_spend": net_spend,
        "attributed_rev": attributed_rev,
        "accrual_recognized_rev": accrual_recognized_rev,
        "conversions": conversions
    })

    print("3. Writing DuckDB warehouse & Parquet files...")
    con = duckdb.connect("data/metricforge.duckdb")
    con.execute("CREATE OR REPLACE TABLE dim_campaign AS SELECT * FROM dim_campaign")
    con.execute("CREATE OR REPLACE TABLE dim_fiscal_calendar AS SELECT * FROM dim_fiscal_calendar")
    con.execute("CREATE OR REPLACE TABLE fact_ad_spend_daily AS SELECT * FROM fact_ad_spend_daily")

    con.execute("COPY dim_campaign TO 'data/parquet/dim_campaign.parquet' (FORMAT PARQUET)")
    con.execute("COPY dim_fiscal_calendar TO 'data/parquet/dim_fiscal_calendar.parquet' (FORMAT PARQUET)")
    con.execute("""
        COPY (
            SELECT f.*, d.fiscal_quarter
            FROM fact_ad_spend_daily f
            JOIN dim_fiscal_calendar d ON f.date_key = d.date_key
        ) TO 'data/parquet/fact_ad_spend_daily'
        (FORMAT PARQUET, PARTITION_BY (fiscal_quarter), OVERWRITE_OR_IGNORE 1)
    """)
    con.close()
    print("Warehouse ready at data/metricforge.duckdb!")

if __name__ == "__main__":
    build_warehouse()
