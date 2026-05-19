from market_ai.signals.score_engine import ComponentScore, ScoreBundle, SignalScoreEngine


def test_score_bundle_confidence_and_direction():
    bundle = ScoreBundle(
        trend=ComponentScore(0.9),
        momentum=ComponentScore(0.8),
        pattern=ComponentScore(0.95),
        setup=ComponentScore(0.9),
        news=ComponentScore(0.7),
        dq_penalty=0.2,
    )
    assert bundle.direction() == "BUY"
    assert 0.6 < bundle.overall_confidence() < 0.9
    data = bundle.to_dict()
    assert data["trend"]["value"] == 0.9
    assert data["dq_penalty"] == 0.2


def test_score_engine_indicator_scoring_paths():
    engine = SignalScoreEngine(db=None)
    indicators = {
        "close": 120.0,
        "sma_50": 110.0,
        "sma_200": 100.0,
        "ema_20": 118.0,
        "ema_50": 112.0,
        "adx": 30.0,
        "rsi_14": 35.0,
        "macd_hist": 0.5,
        "stoch_k": 25.0,
        "bb_upper": 130.0,
        "bb_lower": 100.0,
        "atr_14": 2.0,
        "obv_slope": 1.0,
        "volume_zscore": 2.0,
    }
    assert engine._score_trend(indicators).available is True
    assert engine._score_momentum(indicators).available is True
    assert engine._score_volatility(indicators).available is True
    assert engine._score_volume(indicators).available is True

