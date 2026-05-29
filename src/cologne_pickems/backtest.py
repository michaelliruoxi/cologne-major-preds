from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .data_sources import load_stage_data, validate_stage_data
from .optimizer import optimize_pickems
from .probability import ProbabilityModel
from .schemas import PickemSlate, StageOutcome, TeamRun
from .swiss import simulate_stage


@dataclass(frozen=True)
class BacktestScore:
    correct_picks: int
    passed: bool
    slot_hits: dict[str, list[str]]


@dataclass(frozen=True)
class BacktestResult:
    event_id: str
    event_name: str
    estimated_pass_probability: float
    expected_correct: float
    actual_correct: int
    actual_passed: bool
    three_zero: list[str]
    zero_three: list[str]
    mixed_advance: list[str]
    slot_hits: dict[str, list[str]]
    evaluated_slates: int


def discover_backtest_dirs(root: Path | str = Path("data/backtests")) -> list[Path]:
    base = Path(root)
    if not base.exists():
        return []
    return sorted(path for path in base.iterdir() if path.is_dir() and (path / "actual_records.csv").exists())


def load_actual_outcome(stage_dir: Path | str) -> StageOutcome:
    path = Path(stage_dir) / "actual_records.csv"
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return StageOutcome(
        teams={
            row["team"]: TeamRun(
                team=row["team"],
                wins=int(row["wins"]),
                losses=int(row["losses"]),
                opponents=[],
            )
            for row in rows
        }
    )


def score_slate_against_actual(slate: PickemSlate, actual: StageOutcome) -> BacktestScore:
    hits = {
        "3-0": [team for team in slate.three_zero if actual.teams[team].record == "3-0"],
        "0-3": [team for team in slate.zero_three if actual.teams[team].record == "0-3"],
        "3-1/3-2": [
            team for team in slate.advance if actual.teams[team].record in {"3-1", "3-2"}
        ],
    }
    correct = sum(len(slot_hits) for slot_hits in hits.values())
    return BacktestScore(correct_picks=correct, passed=correct >= 5, slot_hits=hits)


def run_backtest_stage(
    stage_dir: Path | str,
    runs: int,
    seed: int,
    market_weight: float,
    objective: str = "pass-threshold",
) -> BacktestResult:
    root = Path(stage_dir)
    stage_data = load_stage_data(root)
    validate_stage_data(stage_data, raise_on_error=True)
    model = ProbabilityModel(
        teams=stage_data.teams,
        odds=stage_data.odds,
        overrides=stage_data.overrides,
        features=stage_data.features,
        market_weight=market_weight,
    )
    outcomes = simulate_stage(stage_data.teams, stage_data.opening_matches, model, runs, seed)
    slate = optimize_pickems(outcomes, objective=objective)
    actual = load_actual_outcome(root)
    score = score_slate_against_actual(slate, actual)
    return BacktestResult(
        event_id=root.name,
        event_name=_read_event_name(root),
        estimated_pass_probability=slate.pass_probability,
        expected_correct=slate.expected_correct,
        actual_correct=score.correct_picks,
        actual_passed=score.passed,
        three_zero=slate.three_zero,
        zero_three=slate.zero_three,
        mixed_advance=slate.advance,
        slot_hits=score.slot_hits,
        evaluated_slates=slate.evaluated_slates,
    )


def write_backtest_outputs(results: list[BacktestResult], output_dir: Path | str) -> pd.DataFrame:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "event_id": result.event_id,
            "event_name": result.event_name,
            "estimated_pass_probability": result.estimated_pass_probability,
            "expected_correct": result.expected_correct,
            "actual_correct": result.actual_correct,
            "actual_passed": result.actual_passed,
            "three_zero": ", ".join(result.three_zero),
            "zero_three": ", ".join(result.zero_three),
            "three_one_three_two": ", ".join(result.mixed_advance),
            "hits_3_0": ", ".join(result.slot_hits["3-0"]),
            "hits_0_3": ", ".join(result.slot_hits["0-3"]),
            "hits_3_1_3_2": ", ".join(result.slot_hits["3-1/3-2"]),
            "evaluated_slates": result.evaluated_slates,
        }
        for result in results
    ]
    frame = pd.DataFrame(rows)
    frame.to_csv(root / "backtest_summary.csv", index=False)
    (root / "backtest_summary.md").write_text(_format_markdown(results), encoding="utf-8")
    return frame


def _read_event_name(root: Path) -> str:
    metadata = root / "metadata.txt"
    if not metadata.exists():
        return root.name
    return metadata.read_text(encoding="utf-8").strip() or root.name


def _format_markdown(results: list[BacktestResult]) -> str:
    pass_count = sum(result.actual_passed for result in results)
    lines = [
        "# Pick'Em Backtest Summary",
        "",
        f"- Stages tested: {len(results)}",
        f"- Actual pass rate: {pass_count}/{len(results)}" if results else "- Actual pass rate: n/a",
        "",
        "| Event | Est. Pass | Actual Correct | Passed | 3-0 | 0-3 | 3-1/3-2 |",
        "| --- | ---: | ---: | --- | --- | --- | --- |",
    ]
    for result in results:
        lines.append(
            "| "
            f"{result.event_name} | "
            f"{result.estimated_pass_probability:.1%} | "
            f"{result.actual_correct} | "
            f"{'yes' if result.actual_passed else 'no'} | "
            f"{', '.join(result.three_zero)} | "
            f"{', '.join(result.zero_three)} | "
            f"{', '.join(result.mixed_advance)} |"
        )
    lines.append("")
    return "\n".join(lines)
