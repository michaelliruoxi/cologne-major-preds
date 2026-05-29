from __future__ import annotations

import math

from .schemas import MatchExplanation, MatchOdds, Team, TeamFeatures, TeamOverride


def american_to_decimal(american_odds: int | float) -> float:
    if american_odds == 0:
        raise ValueError("American odds cannot be 0")
    if american_odds < 0:
        return 1 + 100 / abs(float(american_odds))
    return 1 + float(american_odds) / 100


def normalize_two_way_american(team_a_american: int, team_b_american: int) -> tuple[float, float]:
    implied_a = 1 / american_to_decimal(team_a_american)
    implied_b = 1 / american_to_decimal(team_b_american)
    total = implied_a + implied_b
    if total <= 0:
        raise ValueError("Implied probability total must be positive")
    return implied_a / total, implied_b / total


class ProbabilityModel:
    def __init__(
        self,
        teams: list[Team],
        odds: list[MatchOdds],
        overrides: list[TeamOverride],
        features: list[TeamFeatures] | None = None,
        market_weight: float = 0.75,
        bo3_favorite_multiplier: float = 1.12,
    ) -> None:
        if not 0 <= market_weight <= 1:
            raise ValueError("market_weight must be between 0 and 1")
        self.teams = {team.name: team for team in teams}
        self.odds = {_pair_key(row.team_a, row.team_b): row for row in odds}
        self.overrides = {row.team: row for row in overrides}
        self.features = {row.team: row for row in features or []}
        self.market_weight = market_weight
        self.stats_weight = 1 - market_weight
        self.bo3_favorite_multiplier = bo3_favorite_multiplier

    def match_probability(self, team_a: str, team_b: str, best_of: int) -> float:
        return self.explain_match(team_a, team_b, best_of).probability

    def explain_match(self, team_a: str, team_b: str, best_of: int) -> MatchExplanation:
        stats_probability = self._stats_probability(team_a, team_b, best_of)
        market_probability = self._market_probability(team_a, team_b)

        if market_probability is None:
            return MatchExplanation(
                team_a=team_a,
                team_b=team_b,
                best_of=best_of,
                probability=stats_probability,
                stats_probability=stats_probability,
                market_probability=None,
                source="stats",
            )

        combined_logit = (
            self.market_weight * _logit(market_probability)
            + self.stats_weight * _logit(stats_probability)
        )
        probability = _sigmoid(combined_logit)
        return MatchExplanation(
            team_a=team_a,
            team_b=team_b,
            best_of=best_of,
            probability=probability,
            stats_probability=stats_probability,
            market_probability=market_probability,
            source="market+stats",
        )

    def _stats_probability(self, team_a: str, team_b: str, best_of: int) -> float:
        rating_delta = self._rating(team_a, best_of) - self._rating(team_b, best_of)
        probability = _sigmoid(0.65 * rating_delta)
        if best_of >= 3:
            probability = _sigmoid(_logit(probability) * self.bo3_favorite_multiplier)
        return probability

    def _rating(self, team_name: str, best_of: int) -> float:
        team = self.teams[team_name]
        hltv_rank = team.hltv_rank or 80
        vrs_rank = team.vrs_rank or hltv_rank
        seed = team.seed
        override = self.overrides.get(team_name)
        adjustment = override.rating_adjustment if override else 0.0
        return (
            -1.25 * math.log(hltv_rank)
            -0.8 * math.log(vrs_rank)
            -0.25 * math.log(seed)
            + adjustment
            + self._feature_adjustment(team_name, best_of)
        )

    def _feature_adjustment(self, team_name: str, best_of: int) -> float:
        features = self.features.get(team_name)
        if features is None:
            return 0.0

        match_reliability = min(1.0, (features.matches_sample or 0) / 20)
        map_reliability = min(1.0, (features.maps_sample or 0) / 50)
        adjustment = 0.0

        if features.elo_rating is not None:
            adjustment += 0.85 * ((features.elo_rating - 1500) / 400)
        adjustment += 0.35 * _rate_signal(features.recent_match_win_rate, match_reliability)
        adjustment += 0.25 * _rate_signal(features.recent_map_win_rate, map_reliability)
        adjustment += 0.25 * _rate_signal(
            features.bo3_win_rate if best_of >= 3 else features.bo1_win_rate,
            match_reliability,
        )
        adjustment += 0.55 * _centered_signal(features.map_pool_score, map_reliability)
        adjustment += 0.20 * _rate_signal(features.lan_win_rate, match_reliability)
        adjustment += 0.35 * _centered_signal(features.roster_stability, match_reliability)
        return adjustment

    def _market_probability(self, team_a: str, team_b: str) -> float | None:
        row = self.odds.get(_pair_key(team_a, team_b))
        if row is None:
            return None
        probability_a, probability_b = normalize_two_way_american(
            row.team_a_american,
            row.team_b_american,
        )
        if row.team_a == team_a:
            return probability_a
        if row.team_b == team_a:
            return probability_b
        raise ValueError(f"Odds row does not contain requested team {team_a}")


def _pair_key(team_a: str, team_b: str) -> tuple[str, str]:
    return tuple(sorted((team_a, team_b)))


def _logit(probability: float) -> float:
    clipped = min(max(probability, 1e-6), 1 - 1e-6)
    return math.log(clipped / (1 - clipped))


def _sigmoid(value: float) -> float:
    return 1 / (1 + math.exp(-value))


def _rate_signal(value: float | None, reliability: float) -> float:
    if value is None:
        return 0.0
    return _logit(value) * reliability


def _centered_signal(value: float | None, reliability: float) -> float:
    if value is None:
        return 0.0
    return (value - 0.5) * 2 * reliability
