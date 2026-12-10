import os
import json
from typing import List, Dict, Optional, Any
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from compiler import SemanticCompiler

# Load GEMINI_API_KEY from root .env (works from both notebooks/ and root app.py)
load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


class MetricQueryPlan(BaseModel):
    metrics: List[str] = Field(
        description="List of approved metric names from: Net_ROAS, Budget_Pacing_Pct, CPA_Blended, Ad_Spend_Net, Attributed_Conversions"
    )
    group_by: List[str] = Field(
        default_factory=list,
        description="Dimensions to group by from: channel_name, region, campaign_name, fiscal_quarter, fiscal_month"
    )
    region: Optional[str] = Field(
        default=None,
        description="Region filter if mentioned in prompt: US, EU, IN, JP, or None"
    )
    fiscal_quarter: Optional[str] = Field(
        default=None,
        description="Fiscal quarter filter if mentioned, formatted like Q1-2026, Q2-2026, Q3-2026, Q4-2026, or None"
    )
    fiscal_month: Optional[str] = Field(
        default=None,
        description="Fiscal month filter if mentioned, formatted like 2026-11, or None"
    )
    reasoning: str = Field(
        description="One short sentence explaining which metrics and dimensions were mapped."
    )


class MetricForgeAgent:
    def __init__(self, yaml_path: str, db_path: str, model_name: str = "gemini-2.5-flash"):
        self.compiler = SemanticCompiler(yaml_path=yaml_path, db_path=db_path)
        self.model_name = model_name
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key or api_key == "UNGA_API_KEY_INGA_PODUNGA":
            raise ValueError("GEMINI_API_KEY missing! Please update your .env file with a valid key.")
        self.client = genai.Client(api_key=api_key)

    def _parse_intent(self, user_query: str) -> MetricQueryPlan:
        available_metrics = self.compiler.get_available_metrics()
        available_dims = self.compiler.get_available_dimensions()

        system_instruction = f"""
        You are the intent-routing layer for MetricForge, an Amazon Ads Marketing Finance semantic engine.
        Map the user's natural language question into approved semantic metrics and dimensions.
        Approved metrics: {available_metrics}
        Approved dimensions: {available_dims}
        Rules:
        - Default to ['Net_ROAS', 'Ad_Spend_Net'] if the user asks generally about performance.
        - If the user asks about budget usage or overspending, include 'Budget_Pacing_Pct'.
        - If the user asks about acquisition cost or efficiency per order, include 'CPA_Blended'.
        - Never invent metric or dimension names outside the approved lists.
        """

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=user_query,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=MetricQueryPlan,
                temperature=0.0,
            ),
        )

        parsed = MetricQueryPlan.model_validate_json(response.text)

        # Enforce strict allowlist validation
        valid_metrics = [m for m in parsed.metrics if m in available_metrics]
        parsed.metrics = valid_metrics if valid_metrics else ["Net_ROAS", "Ad_Spend_Net"]
        parsed.group_by = [g for g in parsed.group_by if g in available_dims]
        return parsed

    def _generate_narrative(self, user_query: str, role: str, df_records: List[Dict[str, Any]]) -> str:
        if not df_records:
            return "No matching records were found in the Ads Finance warehouse for the selected filters."

        role_label = self.compiler.catalog["roles"].get(role, {}).get("label", role)
        prompt = f"""
        User Question: {user_query}
        Active User Role: {role_label}
        Verified DuckDB Query Output (JSON):
        {json.dumps(df_records, indent=2)}

        Write a concise, executive-ready Ads Finance summary in 2-3 bullet points based strictly on the JSON data above.
        Highlight top performers, any budget over-pacing (>100%), and key variances. Do not invent any numbers outside the JSON.
        """

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return response.text.strip()

    def ask(
        self,
        user_query: str,
        role: str = "finance",
        context_filters: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        plan = self._parse_intent(user_query)

        # Merge UI context filters with prompt-extracted filters (prompt overrides sidebar if specified)
        filters: Dict[str, str] = {}
        if context_filters:
            for k, v in context_filters.items():
                if v and v != "ALL":
                    filters[k] = v

        if plan.region and plan.region != "ALL":
            filters["region"] = plan.region
        if plan.fiscal_quarter and plan.fiscal_quarter != "ALL":
            filters["fiscal_quarter"] = plan.fiscal_quarter
        if plan.fiscal_month and plan.fiscal_month != "ALL":
            filters["fiscal_month"] = plan.fiscal_month

        # Execute deterministic SQL via SemanticCompiler
        df, compiled_sql, latency_ms, is_cached = self.compiler.execute_query(
            metrics=plan.metrics,
            group_by=plan.group_by,
            filters=filters,
            role=role,
        )

        narrative = self._generate_narrative(
            user_query=user_query,
            role=role,
            df_records=df.to_dict(orient="records"),
        )

        # Pull YAML snippet for the primary metric to display in the UI Evidence panel
        primary_metric = plan.metrics[0]
        metric_yaml_info = self.compiler.catalog["metrics"].get(primary_metric, {})

        return {
            "query": user_query,
            "role": role,
            "metrics": plan.metrics,
            "group_by": plan.group_by,
            "applied_filters": filters,
            "reasoning": plan.reasoning,
            "dataframe": df,
            "compiled_sql": compiled_sql,
            "latency_ms": latency_ms,
            "is_cached": is_cached,
            "narrative": narrative,
            "primary_metric": primary_metric,
            "metric_yaml_info": metric_yaml_info,
            "schema_version": self.compiler.version,
        }
