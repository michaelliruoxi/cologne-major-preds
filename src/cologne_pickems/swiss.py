from __future__ import annotations

import random
from collections import defaultdict
from typing import Protocol

import pandas as pd

from .schemas import OpeningMatch, StageOutcome, Team, TeamRun


class MatchProbabilityModel(Protocol):
    def match_probability(self, team_a: str, team_b: str, best_of: int) -> float:
        ...


def simulate_one_stage(
    teams: list[Team],
    opening_matches: list[OpeningMatch],
    probability_model: MatchProbabilityModel,
    seed: int | None = None,
) -> StageOutcome:
    rng = random.Random(seed)
    team_runs = {team.name: TeamRun(team=team.name) for team in teams}

    for match in opening_matches:
        _play_match(team_runs, match.team_a, match.team_b, match.best_of, probability_model, rng)

    round_number = 2
    while any(not run.advanced and not run.eliminated for run in team_runs.values()):
        active = [run.team for run in team_runs.values() if not run.advanced and not run.eliminated]
        if not active:
            break
        for team_a, team_b in _pair_active_teams(active, team_runs, teams):
            best_of = _best_of_for_record(team_runs[team_a], team_runs[team_b])
            _play_match(team_runs, team_a, team_b, best_of, probability_model, rng)
        round_number += 1
        if round_number > 5:
            break

    outcome = StageOutcome(teams=team_runs)
    counts = outcome.record_bucket_counts()
    if sum(counts.values()) != 16:
        raise ValueError(f"Swiss simulation ended with invalid count distribution: {counts}")
    return outcome


def simulate_stage(
    teams: list[Team],
    opening_matches: list[OpeningMatch],
    probability_model: MatchProbabilityModel,
    runs: int,
    seed: int,
) -> list[StageOutcome]:
    if runs <= 0:
        raise ValueError("runs must be positive")
    rng = random.Random(seed)
    return [
        simulate_one_stage(teams, opening_matches, probability_model, seed=rng.randrange(1, 2**31))
        for _ in range(runs)
    ]


def summarize_outcomes(outcomes: list[StageOutcome]) -> pd.DataFrame:
    if not outcomes:
        raise ValueError("Cannot summarize zero outcomes")
    teams = sorted(outcomes[0].teams)
    rows = []
    runs = len(outcomes)
    for team in teams:
        records = [outcome.teams[team].record for outcome in outcomes]
        wins = [outcome.teams[team].wins for outcome in outcomes]
        rows.append(
            {
                "team": team,
                "p_3_0": records.count("3-0") / runs,
                "p_3_1": records.count("3-1") / runs,
                "p_3_2": records.count("3-2") / runs,
                "p_mixed_advance": (records.count("3-1") + records.count("3-2")) / runs,
                "p_advance": sum(record.startswith("3-") for record in records) / runs,
                "p_2_3": records.count("2-3") / runs,
                "p_1_3": records.count("1-3") / runs,
                "p_0_3": records.count("0-3") / runs,
                "expected_wins": sum(wins) / runs,
            }
        )
    return pd.DataFrame(rows).sort_values(["p_advance", "p_3_0"], ascending=False)


def _play_match(
    team_runs: dict[str, TeamRun],
    team_a: str,
    team_b: str,
    best_of: int,
    probability_model: MatchProbabilityModel,
    rng: random.Random,
) -> None:
    probability_a = probability_model.match_probability(team_a, team_b, best_of)
    winner, loser = (team_a, team_b) if rng.random() < probability_a else (team_b, team_a)

    team_runs[team_a].opponents.append(team_b)
    team_runs[team_b].opponents.append(team_a)
    team_runs[winner].wins += 1
    team_runs[loser].losses += 1


def _best_of_for_record(run_a: TeamRun, run_b: TeamRun) -> int:
    if run_a.wins == 2 or run_b.wins == 2 or run_a.losses == 2 or run_b.losses == 2:
        return 3
    return 1


def _pair_active_teams(
    active: list[str],
    team_runs: dict[str, TeamRun],
    teams: list[Team],
) -> list[tuple[str, str]]:
    seed_lookup = {team.name: team.seed for team in teams}
    groups: dict[tuple[int, int], list[str]] = defaultdict(list)
    for team in active:
        run = team_runs[team]
        groups[(run.wins, run.losses)].append(team)

    pairings: list[tuple[str, str]] = []
    for record in sorted(groups.keys(), key=lambda item: (-item[0], item[1])):
        group = sorted(
            groups[record],
            key=lambda team: (-_buchholz(team, team_runs), seed_lookup[team]),
        )
        if len(group) % 2 != 0:
            raise ValueError(f"Odd Swiss record group {record}: {group}")
        pairings.extend(_pair_group_without_rematches(group, team_runs))
    return pairings


def _pair_group_without_rematches(
    group: list[str],
    team_runs: dict[str, TeamRun],
) -> list[tuple[str, str]]:
    paired = _backtrack_pairs(group, team_runs)
    if paired is not None:
        return paired

    remaining = list(group)
    pairs: list[tuple[str, str]] = []
    while remaining:
        team_a = remaining.pop(0)
        candidate_index = next(
            (
                index
                for index, candidate in enumerate(remaining)
                if candidate not in team_runs[team_a].opponents
            ),
            None,
        )
        if candidate_index is None:
            candidate_index = 0
        team_b = remaining.pop(candidate_index)
        pairs.append((team_a, team_b))
    return pairs


def _backtrack_pairs(
    remaining: list[str],
    team_runs: dict[str, TeamRun],
) -> list[tuple[str, str]] | None:
    if not remaining:
        return []

    team_a = remaining[0]
    rest = remaining[1:]
    for index, team_b in enumerate(rest):
        if team_b in team_runs[team_a].opponents:
            continue
        next_remaining = rest[:index] + rest[index + 1 :]
        suffix = _backtrack_pairs(next_remaining, team_runs)
        if suffix is not None:
            return [(team_a, team_b)] + suffix
    return None


def _buchholz(team: str, team_runs: dict[str, TeamRun]) -> int:
    return sum(team_runs[opponent].wins - team_runs[opponent].losses for opponent in team_runs[team].opponents)
