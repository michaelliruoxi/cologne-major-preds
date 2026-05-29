from pathlib import Path

from cologne_pickems.features import build_team_features_from_history
from cologne_pickems.schemas import Team


def test_build_team_features_from_history_computes_elo_and_recent_form(tmp_path: Path) -> None:
    history = tmp_path / "match_history.csv"
    history.write_text(
        "\n".join(
            [
                "date,team_a,team_b,team_a_maps,team_b_maps,best_of,lan",
                "2026-05-01,Alpha,Bravo,2,0,3,true",
                "2026-05-10,Alpha,Bravo,1,0,1,true",
                "2026-05-15,Bravo,Alpha,2,1,3,false",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    teams = [
        Team(name="Alpha", seed=1, hltv_rank=10, vrs_rank=10, region="Europe"),
        Team(name="Bravo", seed=2, hltv_rank=20, vrs_rank=20, region="Europe"),
    ]

    features = {feature.team: feature for feature in build_team_features_from_history(history, teams)}

    assert features["Alpha"].elo_rating > features["Bravo"].elo_rating
    assert features["Alpha"].recent_match_win_rate > features["Bravo"].recent_match_win_rate
    assert features["Alpha"].bo1_win_rate == 1.0
    assert features["Bravo"].bo1_win_rate == 0.0
    assert features["Alpha"].matches_sample == 3
    assert features["Alpha"].maps_sample == 6
