"""
Phase 11: Agentic Orchestration with LangGraph.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any, Dict, List, Optional, TypedDict, Union
from datetime import datetime, timezone

from langgraph.graph import StateGraph, END
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from market_ai.db.models import Asset, OhlcvBar, ModelRegistry
from market_ai.data.assets.asset_resolver import resolve_to_record
from market_ai.features.feature_builder import FeatureBuilder
from market_ai.risk.risk_manager import RiskManager, RiskInput
from market_ai.agents.agents import TechnicalAnalysisAgent, SentimentAgent, ExplanationAgent

logger = logging.getLogger(__name__)

# ── State Definition ─────────────────────────────────────────────────────────

class AgentState(TypedDict):
    """The state maintained throughout the graph execution."""
    symbol: str
    asset_record: Optional[Dict[str, Any]]
    asset_obj: Optional[Any]
    feature_df: Optional[Any]  # pd.DataFrame
    prediction: Optional[Dict[str, Any]]
    sentiment: Optional[Dict[str, Any]]
    risk_result: Optional[Any]
    final_decision: Optional[Dict[str, Any]]
    errors: List[str]
    metadata: Dict[str, Any]


# ── Node Implementations ──────────────────────────────────────────────────────

async def resolve_symbol_node(state: AgentState, db: AsyncSession):
    """Node 1: Resolve the input symbol to internal canonical format."""
    logger.info("Node: resolve_symbol_node for %s", state["symbol"])
    try:
        record = resolve_to_record(state["symbol"])
        result = await db.execute(
            select(Asset).where(Asset.internal_symbol == record["internal_symbol"])
        )
        asset_obj = result.scalar_one_or_none()
        
        return {
            "asset_record": record,
            "asset_obj": asset_obj,
            "metadata": {"step": "resolved"}
        }
    except Exception as exc:
        return {"errors": [f"Resolution failed: {exc}"]}


async def data_quality_node(state: AgentState, db: AsyncSession):
    """Node 2: Check if existing data is fresh enough for prediction."""
    asset = state.get("asset_obj")
    if not asset:
        return {"errors": ["No asset object found for quality check"]}

    logger.info("Node: data_quality_node for %s", asset.internal_symbol)
    
    # Check last bar
    res = await db.execute(
        select(OhlcvBar.time)
        .where(OhlcvBar.asset_id == asset.id)
        .order_by(OhlcvBar.time.desc())
        .limit(1)
    )
    last_time = res.scalar_one_or_none()
    
    is_stale = True
    if last_time:
        age = (datetime.now(timezone.utc) - last_time.replace(tzinfo=timezone.utc)).total_seconds() / 3600
        is_stale = age > 24 # Stale if older than 24h
    
    return {
        "metadata": {"is_stale": is_stale, "last_data_at": last_time.isoformat() if last_time else None}
    }


async def feature_builder_node(state: AgentState, db: AsyncSession):
    """Node 3: Compute technical indicators and prepare wide feature frame."""
    asset = state["asset_obj"]
    logger.info("Node: feature_builder_node for %s", asset.internal_symbol)
    
    builder = FeatureBuilder(db)
    df = await builder.load_wide(asset)
    
    if df.empty:
        return {"errors": ["Feature builder returned empty dataframe"]}
        
    return {"feature_df": df}


async def prediction_node(state: AgentState, db: AsyncSession):
    """Node 4: Execute ensemble model inference."""
    # This node leverages the existing DecisionAgent._predict logic or similar
    from market_ai.agents.decision_agent import DecisionAgent
    agent = DecisionAgent(db)
    
    asset_record = state["asset_record"]
    feature_df = state["feature_df"]
    
    logger.info("Node: prediction_node for %s", asset_record["internal_symbol"])
    
    pred = await agent._predict(feature_df, asset_record["asset_type"], "ensemble_v1")
    return {"prediction": pred}


async def sentiment_node(state: AgentState):
    """Node 5: Execute FinBERT sentiment analysis on news headlines."""
    asset_record = state["asset_record"]
    logger.info("Node: sentiment_node for %s", asset_record["internal_symbol"])
    
    agent = SentimentAgent()
    res = await agent.analyse_for_asset(asset_record["internal_symbol"], asset_record["asset_type"])
    return {"sentiment": res}


async def risk_manager_node(state: AgentState):
    """Node 6: Apply risk gates and safety checks."""
    from market_ai.risk.risk_manager import RiskManager, RiskInput
    
    asset_record = state["asset_record"]
    pred = state["prediction"]
    
    logger.info("Node: risk_manager_node for %s", asset_record["internal_symbol"])
    
    risk_inp = RiskInput(
        internal_symbol=asset_record["internal_symbol"],
        asset_type=asset_record["asset_type"],
        direction_prob=pred.get("direction_prob", 0.5),
        confidence=pred.get("confidence", 0.0),
        predicted_return=pred.get("predicted_return"),
        lgbm_prob=pred.get("lgbm_prob"),
        catboost_prob=pred.get("catboost_prob"),
    )
    
    res = RiskManager().evaluate(risk_inp)
    return {"risk_result": res}


async def decision_node(state: AgentState):
    """Node 7: Final compilation and natural language explanation."""
    asset_record = state["asset_record"]
    risk_res = state["risk_result"]
    pred = state["prediction"]
    sent = state["sentiment"]
    
    logger.info("Node: decision_node for %s", asset_record["internal_symbol"])
    
    # Use ExplanationAgent
    # First, get patterns from TechnicalAnalysisAgent
    ta_agent = TechnicalAnalysisAgent()
    # We need the last feature row
    feature_df = state["feature_df"]
    last_row = feature_df.iloc[-1].to_dict() if feature_df is not None and not feature_df.empty else {}
    ta_res = ta_agent.summarise(last_row)
    
    decision_dict = {
        "symbol": asset_record["internal_symbol"],
        "display_name": asset_record.get("display_symbol"),
        "signal": risk_res.signal,
        "action_class": risk_res.action_class.value,
        "confidence": pred.get("confidence"),
        "direction_prob": pred.get("direction_prob"),
        "risk_flags": risk_res.risk_flags,
        "sentiment": sent,
        "detected_patterns": ta_res.get("detected_patterns", []),
    }
    
    explanation = ExplanationAgent().explain(decision_dict)
    decision_dict["explanation"] = explanation
    decision_dict["timestamp"] = datetime.now(timezone.utc).isoformat()
    
    return {"final_decision": decision_dict}


# ── Graph Construction ────────────────────────────────────────────────────────

def create_market_graph(db: AsyncSession):
    """Construct the LangGraph workflow."""
    workflow = StateGraph(AgentState)

    # Define nodes with DB session injection where needed
    workflow.add_node("resolver", lambda s: resolve_symbol_node(s, db))
    workflow.add_node("quality_check", lambda s: data_quality_node(s, db))
    workflow.add_node("feature_builder", lambda s: feature_builder_node(s, db))
    workflow.add_node("predictor", lambda s: prediction_node(s, db))
    workflow.add_node("sentimentalist", sentiment_node)
    workflow.add_node("risk_gate", risk_manager_node)
    workflow.add_node("decider", decision_node)

    # Build edges
    workflow.set_entry_point("resolver")
    workflow.add_edge("resolver", "quality_check")
    workflow.add_edge("quality_check", "feature_builder")
    workflow.add_edge("feature_builder", "predictor")
    workflow.add_edge("feature_builder", "sentimentalist")
    
    # Wait for both predictor and sentimentalist
    workflow.add_edge("predictor", "risk_gate")
    workflow.add_edge("sentimentalist", "risk_gate")
    
    workflow.add_edge("risk_gate", "decider")
    workflow.add_edge("decider", END)

    return workflow.compile()


# ── Public Interface ──────────────────────────────────────────────────────────

class AgenticOrchestrator:
    """Wrapper for the LangGraph market reasoning workflow."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.graph = create_market_graph(db)

    async def run(self, symbol: str) -> Dict[str, Any]:
        """Execute the agentic workflow."""
        initial_state: AgentState = {
            "symbol": symbol,
            "asset_record": None,
            "asset_obj": None,
            "feature_df": None,
            "prediction": None,
            "sentiment": None,
            "risk_result": None,
            "final_decision": None,
            "errors": [],
            "metadata": {}
        }
        
        try:
            final_state = await self.graph.ainvoke(initial_state)
            if final_state["errors"]:
                return {"error": final_state["errors"][-1], "all_errors": final_state["errors"]}
            return final_state["final_decision"]
        except Exception as exc:
            logger.exception("Agentic workflow failed: %s", exc)
            return {"error": f"Workflow execution error: {exc}"}
