from cologne_pickems.schemas import OpeningMatch, Team
from cologne_pickems.swiss import simulate_one_stage


class SeedProbabilityModel:
    def match_probability(self, team_a: str, team_b: str, best_of: int) -> float:
        a_seed = int(team_a.replace("Team", ""))
        b_seed = int(team_b.replace("Team", ""))
        favorite_probability = 0.75 if best_of == 1 else 0.85
        return favorite_probability if a_seed < b_seed else 1 - favorite_probability


def test_swiss_simulation_produces_valid_terminal_record_distribution() -> None:
    teams = [
        Team(name=f"Team{i}", seed=i, hltv_rank=i, vrs_rank=i, region="Test")
        for i in range(1, 17)
    ]
    opening_matches = [
        OpeningMatch(team_a=f"Team{i}", team_b=f"Team{i + 8}", best_of=1)
        for i in range(1, 9)
    ]

    outcome = simulate_one_stage(
        teams=teams,
        opening_matches=opening_matches,
        probability_model=SeedProbabilityModel(),
        seed=7,
    )

    assert outcome.record_bucket_counts() == {
        "3-0": 2,
        "3-1": 3,
        "3-2": 3,
        "2-3": 3,
        "1-3": 3,
        "0-3": 2,
    }
    assert all(len(team_run.opponents) == len(set(team_run.opponents)) for team_run in outcome.teams.values())
