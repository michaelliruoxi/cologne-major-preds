from __future__ import annotations

import csv
from pathlib import Path

from .schemas import (
    MatchOdds,
    OpeningMatch,
    StageData,
    Team,
    TeamFeatures,
    TeamOverride,
    ValidationResult,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "data"


def load_stage_data(data_dir: Path | str | None = None) -> StageData:
    root = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    seed_dir = root / "seed"
    manual_dir = root / "manual"
    return StageData(
        teams=_read_models(seed_dir / "stage1_teams.csv", Team),
        opening_matches=_read_models(seed_dir / "stage1_opening_matches.csv", OpeningMatch),
        odds=_read_models(manual_dir / "odds_stage1.csv", MatchOdds, required=False),
        overrides=_read_models(manual_dir / "team_overrides.csv", TeamOverride, required=False),
        features=_read_models(manual_dir / "team_features.csv", TeamFeatures, required=False),
    )


def validate_stage_data(stage_data: StageData, raise_on_error: bool = False) -> ValidationResult:
    team_names = [team.name for team in stage_data.teams]
    team_set = set(team_names)
    duplicates = sorted({team for team in team_names if team_names.count(team) > 1})
    seeds = [team.seed for team in stage_data.teams]
    duplicate_seeds = sorted({seed for seed in seeds if seeds.count(seed) > 1})

    references: list[tuple[str, str]] = []
    for match in stage_data.opening_matches:
        references.extend([("opening_match", match.team_a), ("opening_match", match.team_b)])
    for odds in stage_data.odds:
        references.extend([("odds", odds.team_a), ("odds", odds.team_b)])
    for override in stage_data.overrides:
        references.append(("override", override.team))
    for feature in stage_data.features:
        references.append(("features", feature.team))

    unmatched = sorted({f"{kind}:{team}" for kind, team in references if team not in team_set})

    opening_team_refs = [team for match in stage_data.opening_matches for team in (match.team_a, match.team_b)]
    opening_teams_missing = sorted(team_set - set(opening_team_refs))
    opening_teams_repeated = sorted(
        {team for team in opening_team_refs if opening_team_refs.count(team) > 1}
    )

    odds_pair_list = [_pair_key(odds.team_a, odds.team_b) for odds in stage_data.odds]
    duplicate_odds_pairs = sorted(
        _format_pair(pair) for pair in set(odds_pair_list) if odds_pair_list.count(pair) > 1
    )
    odds_pairs = set(odds_pair_list)
    feature_teams = [feature.team for feature in stage_data.features]
    duplicate_feature_rows = sorted(
        {team for team in feature_teams if feature_teams.count(team) > 1}
    )
    missing_opening_odds = sorted(
        f"{match.team_a} vs {match.team_b}"
        for match in stage_data.opening_matches
        if _pair_key(match.team_a, match.team_b) not in odds_pairs
    )

    result = ValidationResult(
        team_count=len(stage_data.teams),
        opening_match_count=len(stage_data.opening_matches),
        has_duplicate_teams=bool(duplicates),
        unmatched_references=unmatched,
        missing_opening_odds=missing_opening_odds,
        opening_teams_missing=opening_teams_missing,
        opening_teams_repeated=opening_teams_repeated,
        duplicate_odds_pairs=duplicate_odds_pairs,
        duplicate_feature_rows=duplicate_feature_rows,
    )

    if raise_on_error:
        errors: list[str] = []
        if result.team_count != 16:
            errors.append(f"Expected 16 teams, found {result.team_count}")
        if result.opening_match_count != 8:
            errors.append(f"Expected 8 opening matches, found {result.opening_match_count}")
        if duplicates:
            errors.append(f"Duplicate teams: {', '.join(duplicates)}")
        if duplicate_seeds:
            errors.append(f"Duplicate seeds: {', '.join(str(seed) for seed in duplicate_seeds)}")
        if sorted(seeds) != list(range(1, 17)):
            errors.append("Seeds must be exactly 1 through 16")
        if opening_teams_missing or opening_teams_repeated:
            errors.append(
                "Opening match team coverage error: "
                f"missing={', '.join(opening_teams_missing) or 'none'}; "
                f"repeated={', '.join(opening_teams_repeated) or 'none'}"
            )
        if unmatched:
            errors.append(f"Unmatched references: {', '.join(unmatched)}")
        if duplicate_odds_pairs:
            errors.append(f"Duplicate odds pairs: {', '.join(duplicate_odds_pairs)}")
        if duplicate_feature_rows:
            errors.append(f"Duplicate feature rows: {', '.join(duplicate_feature_rows)}")
        if errors:
            raise ValueError("; ".join(errors))

    return result


def _read_models(path: Path, model: type, required: bool = True) -> list:
    if not path.exists():
        if required:
            raise FileNotFoundError(path)
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [model(**_coerce_empty_values(row)) for row in rows]


def _coerce_empty_values(row: dict[str, str]) -> dict[str, str | None]:
    return {key: (value if value != "" else None) for key, value in row.items()}


def _pair_key(team_a: str, team_b: str) -> tuple[str, str]:
    return tuple(sorted((team_a, team_b)))


def _format_pair(pair: tuple[str, str]) -> str:
    return f"{pair[0]} vs {pair[1]}"
