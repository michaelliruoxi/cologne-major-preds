from cologne_pickems.probability import (
    ProbabilityModel,
    american_to_decimal,
    normalize_two_way_american,
)
from cologne_pickems.schemas import MatchOdds, Team, TeamFeatures, TeamOverride


def test_no_vig_probability_removes_margin_and_preserves_favorite_order() -> None:
    p_favorite, p_underdog = normalize_two_way_american(-155, 120)

    assert round(p_favorite + p_underdog, 10) == 1.0
    assert p_favorite > p_underdog
    assert american_to_decimal(-155) < american_to_decimal(120)


def test_probability_model_uses_rank_fallback_when_no_market_odds() -> None:
    teams = [
        Team(name="Alpha", seed=1, hltv_rank=5, vrs_rank=5, region="Europe"),
        Team(name="Bravo", seed=16, hltv_rank=70, vrs_rank=64, region="Asia"),
    ]
    model = ProbabilityModel(teams=teams, odds=[], overrides=[])

    explanation = model.explain_match("Alpha", "Bravo", best_of=1)

    assert explanation.probability > 0.5
    assert explanation.market_probability is None
    assert explanation.source == "stats"


def test_probability_model_blends_market_odds_and_manual_adjustments() -> None:
    teams = [
        Team(name="Alpha", seed=1, hltv_rank=10, vrs_rank=10, region="Europe"),
        Team(name="Bravo", seed=2, hltv_rank=12, vrs_rank=12, region="Europe"),
    ]
    odds = [MatchOdds(team_a="Alpha", team_b="Bravo", team_a_american=-120, team_b_american=100)]
    overrides = [TeamOverride(team="Bravo", rating_adjustment=-0.2, note="stand-in")]
    model = ProbabilityModel(teams=teams, odds=odds, overrides=overrides, market_weight=0.7)

    explanation = model.explain_match("Alpha", "Bravo", best_of=3)

    assert explanation.market_probability is not None
    assert explanation.probability > explanation.market_probability
    assert explanation.source == "market+stats"


def test_probability_model_uses_feature_signals_with_sample_shrinkage() -> None:
    teams = [
        Team(name="Alpha", seed=8, hltv_rank=30, vrs_rank=30, region="Europe"),
        Team(name="Bravo", seed=8, hltv_rank=30, vrs_rank=30, region="Europe"),
    ]
    features = [
        TeamFeatures(
            team="Alpha",
            elo_rating=1600,
            recent_match_win_rate=0.7,
            recent_map_win_rate=0.65,
            map_pool_score=0.7,
            lan_win_rate=0.65,
            roster_stability=0.9,
            matches_sample=30,
            maps_sample=80,
        ),
        TeamFeatures(
            team="Bravo",
            elo_rating=1450,
            recent_match_win_rate=0.45,
            recent_map_win_rate=0.48,
            map_pool_score=0.4,
            lan_win_rate=0.45,
            roster_stability=0.5,
            matches_sample=30,
            maps_sample=80,
        ),
    ]
    model = ProbabilityModel(teams=teams, odds=[], overrides=[], features=features)

    assert model.match_probability("Alpha", "Bravo", best_of=1) > 0.5


def test_probability_model_uses_best_of_specific_form_signals() -> None:
    teams = [
        Team(name="Alpha", seed=8, hltv_rank=30, vrs_rank=30, region="Europe"),
        Team(name="Bravo", seed=8, hltv_rank=30, vrs_rank=30, region="Europe"),
    ]
    features = [
        TeamFeatures(team="Alpha", bo1_win_rate=0.8, bo3_win_rate=0.35, matches_sample=30),
        TeamFeatures(team="Bravo", bo1_win_rate=0.35, bo3_win_rate=0.8, matches_sample=30),
    ]
    model = ProbabilityModel(teams=teams, odds=[], overrides=[], features=features)

    assert model.match_probability("Alpha", "Bravo", best_of=1) > 0.5
    assert model.match_probability("Alpha", "Bravo", best_of=3) < 0.5
