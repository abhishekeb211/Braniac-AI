"""
Automation and Bots package.
"""

from market_ai.automation.bot_engine import BotEngine, BotSafetyViolation
from market_ai.automation.rule_engine import RuleEngine

__all__ = ["BotEngine", "RuleEngine", "BotSafetyViolation"]
