from __future__ import annotations

from pathlib import Path

import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from .data_sources import load_stage_data, validate_stage_data
from .backtest import discover_backtest_dirs, run_backtest_stage, write_backtest_outputs
from .features import build_team_features_from_history, write_team_features
from .optimizer import optimize_pickems
from .probability import ProbabilityModel
from .swiss import simulate_stage, summarize_outcomes

app = typer.Typer(help="Predict IEM Cologne Major 2026 Stage 1 Pick'Ems.")
console = Console()


@app.command()
def validate(
    data_dir: Path = typer.Option(Path("data"), help="Directory containing seed/ and manual/ CSVs."),
) -> None:
    stage_data = load_stage_data(data_dir)
    result = validate_stage_data(stage_data, raise_on_error=True)
    table = Table(title="Stage 1 Data Validation")
    table.add_column("Check")
    table.add_column("Value")
    table.add_row("teams", str(result.team_count))
    table.add_row("opening_matches", str(result.opening_match_count))
    table.add_row("duplicate_teams", str(result.has_duplicate_teams))
    table.add_row("unmatched_references", ", ".join(result.unmatched_references) or "none")
    table.add_row("missing_opening_odds", ", ".join(result.missing_opening_odds) or "none")
    table.add_row("opening_teams_missing", ", ".join(result.opening_teams_missing) or "none")
    table.add_row("opening_teams_repeated", ", ".join(result.opening_teams_repeated) or "none")
    table.add_row("duplicate_odds_pairs", ", ".join(result.duplicate_odds_pairs) or "none")
    table.add_row("duplicate_feature_rows", ", ".join(result.duplicate_feature_rows) or "none")
    console.print(table)


@app.command()
def simulate(
    runs: int = typer.Option(100_000, help="Monte Carlo simulation count."),
    seed: int = typer.Option(20260529, help="Random seed for deterministic reruns."),
    data_dir: Path = typer.Option(Path("data"), help="Directory containing seed/ and manual/ CSVs."),
    output_dir: Path = typer.Option(Path("outputs"), help="Directory for generated CSV files."),
    market_weight: float = typer.Option(0.75, min=0.0, max=1.0, help="Market odds blend weight."),
) -> None:
    stage_data, outcomes, model = _run_simulation(data_dir, runs, seed, market_weight)
    _write_probability_outputs(stage_data, outcomes, model, output_dir)
    _write_simulation_summary(output_dir, runs, seed, market_weight)
    console.print(f"Wrote simulation outputs to {output_dir}")


@app.command()
def recommend(
    objective: str = typer.Option("pass-threshold", help="pass-threshold or expected-points."),
    runs: int = typer.Option(100_000, help="Monte Carlo simulation count."),
    seed: int = typer.Option(20260529, help="Random seed for deterministic reruns."),
    data_dir: Path = typer.Option(Path("data"), help="Directory containing seed/ and manual/ CSVs."),
    output_dir: Path = typer.Option(Path("outputs"), help="Directory for generated files."),
    market_weight: float = typer.Option(0.75, min=0.0, max=1.0, help="Market odds blend weight."),
) -> None:
    stage_data, outcomes, model = _run_simulation(data_dir, runs, seed, market_weight)
    slate = optimize_pickems(outcomes, objective=objective)
    probabilities = _write_probability_outputs(stage_data, outcomes, model, output_dir)
    _write_simulation_summary(output_dir, runs, seed, market_weight, slate)
    _write_pickem_report(output_dir, slate, probabilities, runs, seed, market_weight)

    console.print("[bold]Recommended Stage 1 Pick'Ems[/bold]")
    console.print(f"3-0: {', '.join(slate.three_zero)}")
    console.print(f"0-3: {', '.join(slate.zero_three)}")
    console.print(f"3-1/3-2: {', '.join(slate.advance)}")
    console.print(f"Pass probability: {slate.pass_probability:.1%}")
    console.print(f"Wrote report to {output_dir / 'stage1_pickems.md'}")


@app.command()
def backtest(
    runs: int = typer.Option(100_000, help="Monte Carlo simulation count per historical stage."),
    seed: int = typer.Option(20260529, help="Random seed for deterministic reruns."),
    backtest_dir: Path = typer.Option(Path("data/backtests"), help="Directory of historical stage snapshots."),
    output_dir: Path = typer.Option(Path("outputs/backtests"), help="Directory for backtest outputs."),
    market_weight: float = typer.Option(0.75, min=0.0, max=1.0, help="Market odds blend weight."),
) -> None:
    stage_dirs = discover_backtest_dirs(backtest_dir)
    if not stage_dirs:
        raise typer.BadParameter(f"No backtest stages found in {backtest_dir}")
    results = [
        run_backtest_stage(
            stage_dir=stage_dir,
            runs=runs,
            seed=seed + index,
            market_weight=market_weight,
        )
        for index, stage_dir in enumerate(stage_dirs)
    ]
    write_backtest_outputs(results, output_dir)
    passed = sum(result.actual_passed for result in results)
    console.print(f"Backtested {len(results)} stages. Actual pass rate: {passed}/{len(results)}")
    console.print(f"Wrote backtest outputs to {output_dir}")


@app.command("build-features")
def build_features(
    match_history: Path = typer.Argument(..., help="CSV with date, teams, map score, best_of, and lan fields."),
    data_dir: Path = typer.Option(Path("data"), help="Directory containing seed/ and manual/ CSVs."),
    output: Path = typer.Option(Path("data/manual/team_features.csv"), help="Output team_features.csv path."),
    half_life_days: float = typer.Option(45.0, help="Recent-form half-life in days."),
) -> None:
    stage_data = load_stage_data(data_dir)
    validate_stage_data(stage_data, raise_on_error=True)
    features = build_team_features_from_history(
        match_history_path=match_history,
        teams=stage_data.teams,
        half_life_days=half_life_days,
    )
    write_team_features(features, output)
    console.print(f"Wrote {len(features)} feature rows to {output}")


def _run_simulation(
    data_dir: Path,
    runs: int,
    seed: int,
    market_weight: float,
):
    stage_data = load_stage_data(data_dir)
    validate_stage_data(stage_data, raise_on_error=True)
    model = ProbabilityModel(
        teams=stage_data.teams,
        odds=stage_data.odds,
        overrides=stage_data.overrides,
        features=stage_data.features,
        market_weight=market_weight,
    )
    outcomes = simulate_stage(stage_data.teams, stage_data.opening_matches, model, runs, seed)
    return stage_data, outcomes, model


def _write_probability_outputs(stage_data, outcomes, model: ProbabilityModel, output_dir: Path) -> pd.DataFrame:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = summarize_outcomes(outcomes)
    team_metadata = pd.DataFrame(
        [
            {
                "team": team.name,
                "seed": team.seed,
                "hltv_rank": team.hltv_rank,
                "vrs_rank": team.vrs_rank,
                "region": team.region,
            }
            for team in stage_data.teams
        ]
    )
    opening_probabilities = pd.DataFrame(
        [
            {
                "team": match.team_a,
                "opening_opponent": match.team_b,
                "opening_win_probability": model.explain_match(
                    match.team_a, match.team_b, match.best_of
                ).probability,
            }
            for match in stage_data.opening_matches
        ]
        + [
            {
                "team": match.team_b,
                "opening_opponent": match.team_a,
                "opening_win_probability": model.explain_match(
                    match.team_b, match.team_a, match.best_of
                ).probability,
            }
            for match in stage_data.opening_matches
        ]
    )
    feature_frame = pd.DataFrame([feature.model_dump() for feature in stage_data.features])
    if feature_frame.empty:
        feature_frame = pd.DataFrame({"team": [team.name for team in stage_data.teams]})
    probabilities = (
        team_metadata.merge(summary, on="team", how="left")
        .merge(opening_probabilities, on="team", how="left")
        .merge(feature_frame, on="team", how="left")
        .sort_values(["p_advance", "p_3_0"], ascending=False)
    )
    probabilities.to_csv(output_dir / "stage1_probabilities.csv", index=False)
    return probabilities


def _write_simulation_summary(
    output_dir: Path,
    runs: int,
    seed: int,
    market_weight: float,
    slate=None,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    row = {
        "runs": runs,
        "seed": seed,
        "market_weight": market_weight,
        "objective": slate.objective if slate else "",
        "pass_probability": slate.pass_probability if slate else "",
        "expected_correct": slate.expected_correct if slate else "",
        "evaluated_slates": slate.evaluated_slates if slate else "",
    }
    pd.DataFrame([row]).to_csv(output_dir / "stage1_simulation_summary.csv", index=False)


def _write_pickem_report(
    output_dir: Path,
    slate,
    probabilities: pd.DataFrame,
    runs: int,
    seed: int,
    market_weight: float,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    lookup = probabilities.set_index("team")

    def row(team: str) -> str:
        values = lookup.loc[team]
        return (
            f"| {team} | {values['p_3_0']:.1%} | {values['p_mixed_advance']:.1%} | "
            f"{values['p_advance']:.1%} | "
            f"{values['p_0_3']:.1%} | {values['opening_win_probability']:.1%} |"
        )

    lines = [
        "# IEM Cologne Major 2026 Stage 1 Pick'Ems",
        "",
        f"- Objective: maximize probability of at least 5 correct picks.",
        f"- Runs: {runs}",
        f"- Seed: {seed}",
        f"- Market weight: {market_weight:.2f}",
        f"- Estimated pass probability: {slate.pass_probability:.1%}",
        f"- Expected correct picks: {slate.expected_correct:.2f}",
        "",
        "## Recommended Slate",
        "",
        f"- 3-0: {', '.join(slate.three_zero)}",
        f"- 0-3: {', '.join(slate.zero_three)}",
        f"- 3-1/3-2: {', '.join(slate.advance)}",
        "",
        "## Pick Diagnostics",
        "",
        "| Team | P(3-0) | P(3-1/3-2 Slot) | P(Any Advance) | P(0-3) | Opening Win |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for team in slate.three_zero + slate.zero_three + slate.advance:
        lines.append(row(team))
    lines.extend(
        [
            "",
            "## Source Notes",
            "",
            "- Odds are manual inputs in `data/manual/odds_stage1.csv` and are converted to no-vig probabilities.",
            "- Team ranks and opening matches are seeded from public IEM Cologne Major 2026 Stage 1 information.",
            "- The six advance slots are scored as 3-1 or 3-2 only; 3-0 teams only score in the 3-0 slots.",
            "- This is a Pick'Em probability model, not betting advice.",
        ]
    )
    (output_dir / "stage1_pickems.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
