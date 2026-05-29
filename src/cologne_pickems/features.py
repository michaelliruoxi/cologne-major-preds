from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .schemas import Team, TeamFeatures


@dataclass
class _TeamAccumulator:
    elo_rating: float = 1500.0
    match_weight: float = 0.0
    match_win_weight: float = 0.0
    map_weight: float = 0.0
    map_win_weight: float = 0.0
    bo1_weight: float = 0.0
    bo1_win_weight: float = 0.0
    bo3_weight: float = 0.0
    bo3_win_weight: float = 0.0
    lan_weight: float = 0.0
    lan_win_weight: float = 0.0
    matches_sample: int = 0
    maps_sample: int = 0


def build_team_features_from_history(
    match_history_path: Path | str,
    teams: list[Team],
    cutoff_date: date | None = None,
    half_life_days: float = 45.0,
    elo_k: float = 32.0,
) -> list[TeamFeatures]:
    path = Path(match_history_path)
    rows = _read_match_rows(path)
    team_names = [team.name for team in teams]
    team_set = set(team_names)
    accumulators = {team: _TeamAccumulator() for team in team_names}
    if not rows:
        return [_to_features(team, accumulators[team]) for team in team_names]

    max_date = max(row["date"] for row in rows)
    cutoff = cutoff_date or max_date
    for row in sorted(rows, key=lambda item: item["date"]):
        team_a = row["team_a"]
        team_b = row["team_b"]
        if team_a not in team_set or team_b not in team_set or row["date"] > cutoff:
            continue

        maps_a = int(row["team_a_maps"])
        maps_b = int(row["team_b_maps"])
        best_of = int(row["best_of"])
        lan = _truthy(row.get("lan", ""))
        score_a = 1.0 if maps_a > maps_b else 0.0
        _update_elo(accumulators[team_a], accumulators[team_b], score_a, elo_k)

        age_days = max(0, (cutoff - row["date"]).days)
        weight = 0.5 ** (age_days / half_life_days) if half_life_days > 0 else 1.0
        _update_rates(accumulators[team_a], maps_a, maps_b, best_of, lan, weight)
        _update_rates(accumulators[team_b], maps_b, maps_a, best_of, lan, weight)

    return [_to_features(team, accumulators[team]) for team in team_names]


def write_team_features(features: list[TeamFeatures], output_path: Path | str) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(TeamFeatures.model_fields)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for feature in features:
            writer.writerow(feature.model_dump())


def _read_match_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["date"] = datetime.strptime(row["date"], "%Y-%m-%d").date()
    return rows


def _update_elo(team_a: _TeamAccumulator, team_b: _TeamAccumulator, score_a: float, k: float) -> None:
    expected_a = 1 / (1 + 10 ** ((team_b.elo_rating - team_a.elo_rating) / 400))
    expected_b = 1 - expected_a
    score_b = 1 - score_a
    team_a.elo_rating += k * (score_a - expected_a)
    team_b.elo_rating += k * (score_b - expected_b)


def _update_rates(
    accumulator: _TeamAccumulator,
    maps_for: int,
    maps_against: int,
    best_of: int,
    lan: bool,
    weight: float,
) -> None:
    won = maps_for > maps_against
    maps_played = maps_for + maps_against
    accumulator.match_weight += weight
    accumulator.match_win_weight += weight if won else 0.0
    accumulator.map_weight += weight * maps_played
    accumulator.map_win_weight += weight * maps_for
    if best_of == 1:
        accumulator.bo1_weight += weight
        accumulator.bo1_win_weight += weight if won else 0.0
    else:
        accumulator.bo3_weight += weight
        accumulator.bo3_win_weight += weight if won else 0.0
    if lan:
        accumulator.lan_weight += weight
        accumulator.lan_win_weight += weight if won else 0.0
    accumulator.matches_sample += 1
    accumulator.maps_sample += maps_played


def _to_features(team: str, accumulator: _TeamAccumulator) -> TeamFeatures:
    return TeamFeatures(
        team=team,
        elo_rating=round(accumulator.elo_rating, 2),
        recent_match_win_rate=_safe_rate(accumulator.match_win_weight, accumulator.match_weight),
        recent_map_win_rate=_safe_rate(accumulator.map_win_weight, accumulator.map_weight),
        bo1_win_rate=_safe_rate(accumulator.bo1_win_weight, accumulator.bo1_weight),
        bo3_win_rate=_safe_rate(accumulator.bo3_win_weight, accumulator.bo3_weight),
        map_pool_score=None,
        lan_win_rate=_safe_rate(accumulator.lan_win_weight, accumulator.lan_weight),
        roster_stability=None,
        matches_sample=accumulator.matches_sample,
        maps_sample=accumulator.maps_sample,
        note="generated from match_history.csv" if accumulator.matches_sample else "",
    )


def _safe_rate(numerator: float, denominator: float) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 4)


def _truthy(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y"}
