import logging
from dataclasses import dataclass
from typing import Dict, Any

logger = logging.getLogger("cost_models")

@dataclass
class TransactionCosts:
    brokerage_cost: float
    stt_cost: float
    gst_cost: float
    stamp_duty: float
    transaction_charges: float
    total_cost: float

class CostModel:
    """
    Calculates realistic transaction costs for different markets.
    """
    
    @staticmethod
    def calculate_india_equity_delivery(
        buy_value: float, 
        sell_value: float, 
        brokerage_pct: float = 0.0 # Many discount brokers have 0 brokerage for delivery
    ) -> TransactionCosts:
        """
        Calculates costs for India Equity Delivery trades.
        """
        # 1. Brokerage
        brokerage = (buy_value + sell_value) * brokerage_pct
        
        # 2. STT/CTT (0.1% on both Buy and Sell for delivery)
        stt = (buy_value + sell_value) * 0.001
        
        # 3. Transaction Charges (NSE: 0.00345%)
        txn_charges = (buy_value + sell_value) * 0.0000345
        
        # 4. GST (18% on Brokerage + Transaction Charges)
        gst = (brokerage + txn_charges) * 0.18
        
        # 5. SEBI Charges (Rs. 10 / crore)
        sebi_charges = (buy_value + sell_value) * 0.0000001
        
        # 6. Stamp Duty (0.015% on Buy value only for delivery)
        stamp_duty = buy_value * 0.00015
        
        total = brokerage + stt + txn_charges + gst + sebi_charges + stamp_duty
        
        return TransactionCosts(
            brokerage_cost=brokerage,
            stt_cost=stt,
            gst_cost=gst,
            stamp_duty=stamp_duty,
            transaction_charges=txn_charges + sebi_charges,
            total_cost=total
        )

    @staticmethod
    def calculate_us_equity(
        buy_value: float, 
        sell_value: float, 
        commission: float = 0.0
    ) -> TransactionCosts:
        """
        Calculates costs for US Equity trades (usually low/zero commission).
        SEC Fee: $22.90 per million (sell only)
        TAF Fee: $0.000119 per share (sell only, max $5.95)
        """
        # Simplified US model
        sec_fee = sell_value * 0.0000229
        total = commission + sec_fee
        
        return TransactionCosts(
            brokerage_cost=commission,
            stt_cost=sec_fee, # Mapped to SEC fee
            gst_cost=0.0,
            stamp_duty=0.0,
            transaction_charges=0.0,
            total_cost=total
        )
