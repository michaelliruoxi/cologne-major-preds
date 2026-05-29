from cologne_pickems.optimizer import optimize_pickems
from cologne_pickems.schemas import StageOutcome, TeamRun


def _outcome(records: dict[str, tuple[int, int]]) -> StageOutcome:
    return StageOutcome(
        teams={
            team: TeamRun(team=team, wins=wins, losses=losses, opponents=[])
            for team, (wins, losses) in records.items()
        }
    )


def test_optimizer_returns_unique_required_pickem_slots() -> None:
    teams = [f"Team{i}" for i in range(1, 17)]
    base = {team: (1, 3) for team in teams}
    outcomes = []
    for _ in range(20):
        records = base.copy()
        records.update(
            {
                "Team1": (3, 0),
                "Team2": (3, 0),
                "Team3": (3, 1),
                "Team4": (3, 1),
                "Team5": (3, 1),
                "Team6": (3, 2),
                "Team7": (3, 2),
                "Team8": (3, 2),
                "Team15": (0, 3),
                "Team16": (0, 3),
            }
        )
        outcomes.append(_outcome(records))

    slate = optimize_pickems(outcomes, objective="pass-threshold")
    all_picks = slate.three_zero + slate.zero_three + slate.advance

    assert len(slate.three_zero) == 2
    assert len(slate.zero_three) == 2
    assert len(slate.advance) == 6
    assert len(all_picks) == len(set(all_picks)) == 10
    assert slate.pass_probability == 1.0


def test_optimizer_does_not_count_3_0_team_as_mixed_advance_pick() -> None:
    teams = [f"Team{i}" for i in range(1, 17)]
    records = {
        team: (1, 3)
        for team in teams
    }
    records.update(
        {
            "Team1": (3, 0),
            "Team2": (3, 0),
            "Team3": (3, 1),
            "Team4": (3, 1),
            "Team5": (3, 1),
            "Team6": (3, 2),
            "Team7": (3, 2),
            "Team8": (3, 2),
            "Team15": (0, 3),
            "Team16": (0, 3),
        }
    )
    outcome = _outcome(records)

    assert outcome.correct_pick_count(
        three_zero=["Team3", "Team4"],
        zero_three=["Team15", "Team16"],
        mixed_advance=["Team1", "Team9", "Team10", "Team11", "Team12", "Team13"],
    ) == 2
