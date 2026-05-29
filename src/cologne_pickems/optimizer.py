from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass

import numpy as np

from .schemas import PickemSlate, StageOutcome


@dataclass(frozen=True)
class _CandidateSlate:
    expected_correct: float
    three_zero: tuple[str, str]
    zero_three: tuple[str, str]
    advance: tuple[str, ...]


def optimize_pickems(
    outcomes: list[StageOutcome],
    objective: str = "pass-threshold",
    candidate_width: int = 8,
    evaluation_limit: int = 5000,
) -> PickemSlate:
    if objective not in {"pass-threshold", "expected-points"}:
        raise ValueError("objective must be 'pass-threshold' or 'expected-points'")
    if not outcomes:
        raise ValueError("Cannot optimize without simulation outcomes")

    teams = sorted(outcomes[0].teams)
    exact_3_0, exact_0_3, mixed_advanced = _outcome_arrays(outcomes, teams)
    p_3_0 = exact_3_0.mean(axis=0)
    p_0_3 = exact_0_3.mean(axis=0)
    p_mixed_advance = mixed_advanced.mean(axis=0)
    team_index = {team: index for index, team in enumerate(teams)}

    slates = _generate_candidate_slates(
        teams=teams,
        p_3_0=p_3_0,
        p_0_3=p_0_3,
        p_mixed_advance=p_mixed_advance,
        candidate_width=candidate_width,
        evaluation_limit=evaluation_limit,
    )

    best: PickemSlate | None = None
    for slate in slates:
        three_indices = [team_index[team] for team in slate.three_zero]
        zero_indices = [team_index[team] for team in slate.zero_three]
        advance_indices = [team_index[team] for team in slate.advance]
        scores = (
            exact_3_0[:, three_indices].sum(axis=1)
            + exact_0_3[:, zero_indices].sum(axis=1)
            + mixed_advanced[:, advance_indices].sum(axis=1)
        )
        pass_probability = float((scores >= 5).mean())
        expected_correct = float(scores.mean())
        candidate = PickemSlate(
            three_zero=list(slate.three_zero),
            zero_three=list(slate.zero_three),
            advance=list(slate.advance),
            expected_correct=expected_correct,
            pass_probability=pass_probability,
            objective=objective,
            evaluated_slates=len(slates),
        )
        if _is_better(candidate, best, objective):
            best = candidate

    if best is None:
        raise ValueError("No valid Pick'Em slate generated")
    return best


def _outcome_arrays(
    outcomes: list[StageOutcome],
    teams: list[str],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    exact_3_0 = np.zeros((len(outcomes), len(teams)), dtype=np.int8)
    exact_0_3 = np.zeros((len(outcomes), len(teams)), dtype=np.int8)
    mixed_advanced = np.zeros((len(outcomes), len(teams)), dtype=np.int8)
    for row, outcome in enumerate(outcomes):
        for column, team in enumerate(teams):
            record = outcome.teams[team].record
            exact_3_0[row, column] = int(record == "3-0")
            exact_0_3[row, column] = int(record == "0-3")
            mixed_advanced[row, column] = int(record in {"3-1", "3-2"})
    return exact_3_0, exact_0_3, mixed_advanced


def _generate_candidate_slates(
    teams: list[str],
    p_3_0: np.ndarray,
    p_0_3: np.ndarray,
    p_mixed_advance: np.ndarray,
    candidate_width: int,
    evaluation_limit: int,
) -> list[_CandidateSlate]:
    top_three_zero = _top_teams(teams, p_3_0, candidate_width)
    top_zero_three = _top_teams(teams, p_0_3, candidate_width)
    top_advance = _top_teams(teams, p_mixed_advance, max(12, candidate_width))
    prob_lookup = {
        team: {
            "3-0": float(p_3_0[index]),
            "0-3": float(p_0_3[index]),
            "advance": float(p_mixed_advance[index]),
        }
        for index, team in enumerate(teams)
    }

    heap: list[tuple[float, int, _CandidateSlate]] = []
    counter = 0
    for three_zero in itertools.combinations(top_three_zero, 2):
        used_three = set(three_zero)
        for zero_three in itertools.combinations([team for team in top_zero_three if team not in used_three], 2):
            used = used_three | set(zero_three)
            advance_pool = [team for team in top_advance if team not in used]
            if len(advance_pool) < 6:
                continue
            for advance in itertools.combinations(advance_pool, 6):
                expected = (
                    sum(prob_lookup[team]["3-0"] for team in three_zero)
                    + sum(prob_lookup[team]["0-3"] for team in zero_three)
                    + sum(prob_lookup[team]["advance"] for team in advance)
                )
                candidate = _CandidateSlate(expected, three_zero, zero_three, advance)
                heapq.heappush(heap, (expected, counter, candidate))
                counter += 1
                if len(heap) > evaluation_limit:
                    heapq.heappop(heap)

    return [candidate for _, _, candidate in sorted(heap, reverse=True)]


def _top_teams(teams: list[str], probabilities: np.ndarray, width: int) -> list[str]:
    ranked = sorted(zip(teams, probabilities), key=lambda item: (-float(item[1]), item[0]))
    return [team for team, _ in ranked[: min(width, len(ranked))]]


def _is_better(candidate: PickemSlate, best: PickemSlate | None, objective: str) -> bool:
    if best is None:
        return True
    if objective == "expected-points":
        return (candidate.expected_correct, candidate.pass_probability) > (
            best.expected_correct,
            best.pass_probability,
        )
    return (candidate.pass_probability, candidate.expected_correct) > (
        best.pass_probability,
        best.expected_correct,
    )
