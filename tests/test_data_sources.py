import pytest

from cologne_pickems.data_sources import load_stage_data, validate_stage_data


def test_stage_data_validation_accepts_seed_files() -> None:
    stage_data = load_stage_data()

    validation = validate_stage_data(stage_data)

    assert validation.team_count == 16
    assert validation.opening_match_count == 8
    assert validation.has_duplicate_teams is False
    assert validation.unmatched_references == []


def test_stage_data_validation_catches_duplicate_teams() -> None:
    stage_data = load_stage_data()
    stage_data.teams.append(stage_data.teams[0])

    with pytest.raises(ValueError, match="Duplicate teams"):
        validate_stage_data(stage_data, raise_on_error=True)


def test_stage_data_validation_catches_opening_match_coverage_errors() -> None:
    stage_data = load_stage_data()
    stage_data.opening_matches[0].team_a = stage_data.opening_matches[1].team_a

    with pytest.raises(ValueError, match="Opening match team coverage"):
        validate_stage_data(stage_data, raise_on_error=True)


def test_stage_data_validation_catches_duplicate_odds_pairs() -> None:
    stage_data = load_stage_data()
    stage_data.odds.append(stage_data.odds[0])

    with pytest.raises(ValueError, match="Duplicate odds pairs"):
        validate_stage_data(stage_data, raise_on_error=True)


def test_stage_data_validation_catches_unmatched_feature_team() -> None:
    stage_data = load_stage_data()
    stage_data.features[0].team = "Not A Team"

    with pytest.raises(ValueError, match="Unmatched references"):
        validate_stage_data(stage_data, raise_on_error=True)
