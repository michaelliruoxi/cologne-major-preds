# IEM Cologne Major 2026 Stage 1 Pick'Em Predictor

Python CLI for producing IEM Cologne Major 2026 Stage 1 Pick'Em
recommendations from opening market odds, team ranking priors, optional team
form signals, and Monte Carlo Swiss simulation.

The current generated recommendation is based on `100000` simulation runs with
seed `20260529`, market weight `0.75`, and the `pass-threshold` objective:
maximize the probability of getting at least five correct Pick'Em slots.

## Current Recommendation

- Estimated pass probability: `45.4%`
- Expected correct picks: `4.34`
- Evaluated candidate slates: `5000`
- Output files:
  - `outputs/stage1_pickems.md`
  - `outputs/stage1_probabilities.csv`
  - `outputs/stage1_simulation_summary.csv`

| Slot | Picks |
| --- | --- |
| `3-0` | GamerLegion, MIBR |
| `0-3` | THUNDER dOWNUNDER, Gaimin Gladiators |
| `3-1/3-2` | B8, BetBoom, HEROIC, M80, Lynn Vision, TYLOO |

For the 2026 Pick'Em layout, the six advance slots are treated as `3-1` or
`3-2` only. Teams that finish `3-0` score only in the two `3-0` slots.

## Team Probability Results

These values come from `outputs/stage1_probabilities.csv`.

| Team | Seed | HLTV | VRS | Opening Opponent | Opening Win | P(3-0) | P(3-1/3-2) | P(Any Advance) | P(0-3) | Expected Wins |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GamerLegion | 1 | 11 | 10 | NRG | 73.2% | 42.7% | 53.2% | 95.8% | 0.6% | 2.93 |
| B8 | 2 | 15 | 16 | TYLOO | 62.2% | 19.9% | 65.3% | 85.3% | 2.5% | 2.75 |
| BetBoom | 4 | 17 | 17 | Gaimin Gladiators | 73.9% | 27.4% | 55.5% | 82.9% | 2.3% | 2.72 |
| MIBR | 7 | 20 | 20 | THUNDER dOWNUNDER | 73.7% | 25.3% | 50.5% | 75.8% | 3.0% | 2.61 |
| HEROIC | 3 | 25 | 27 | Sharks | 65.8% | 11.5% | 50.4% | 62.0% | 6.2% | 2.35 |
| M80 | 6 | 24 | 31 | Lynn Vision | 59.4% | 12.2% | 46.2% | 58.4% | 7.5% | 2.28 |
| Lynn Vision | 14 | 31 | 23 | M80 | 40.6% | 11.1% | 43.2% | 54.3% | 7.6% | 2.24 |
| TYLOO | 10 | 29 | 30 | B8 | 37.8% | 8.6% | 42.6% | 51.2% | 10.2% | 2.14 |
| SINNERS | 8 | 32 | 32 | FlyQuest | 61.7% | 10.6% | 36.8% | 47.4% | 8.8% | 2.09 |
| Liquid | 13 | 26 | 45 | BIG | 46.4% | 9.8% | 36.9% | 46.8% | 9.4% | 2.10 |
| BIG | 5 | 38 | 28 | Liquid | 53.6% | 7.0% | 36.6% | 43.6% | 12.6% | 1.97 |
| NRG | 9 | 33 | 49 | GamerLegion | 26.8% | 4.1% | 27.8% | 31.9% | 21.0% | 1.65 |
| Sharks | 11 | 50 | 42 | HEROIC | 34.2% | 3.8% | 21.2% | 25.0% | 21.0% | 1.55 |
| Gaimin Gladiators | 12 | 60 | 54 | BetBoom | 26.1% | 2.1% | 13.1% | 15.2% | 30.8% | 1.22 |
| FlyQuest | 16 | 56 | 79 | SINNERS | 38.3% | 2.3% | 11.2% | 13.5% | 24.3% | 1.28 |
| THUNDER dOWNUNDER | 15 | 70 | 64 | MIBR | 26.3% | 1.6% | 9.4% | 10.9% | 32.1% | 1.11 |

## Opening Odds Snapshot

Opening match odds are stored in `data/manual/odds_stage1.csv` and are converted
to no-vig two-way probabilities before being blended with team priors.

| Match | American Odds | Source |
| --- | --- | --- |
| GamerLegion vs NRG | `-230` / `+175` | `legalsportsbetting-2026-05-26` |
| B8 vs TYLOO | `-155` / `+120` | `legalsportsbetting-2026-05-26` |
| HEROIC vs Sharks | `-205` / `+155` | `legalsportsbetting-2026-05-26` |
| BetBoom vs Gaimin Gladiators | `-275` / `+200` | `legalsportsbetting-2026-05-26` |
| BIG vs Liquid | `-135` / `+105` | `legalsportsbetting-2026-05-26` |
| M80 vs Lynn Vision | `-185` / `+140` | `legalsportsbetting-2026-05-26` |
| MIBR vs THUNDER dOWNUNDER | `-275` / `+200` | `legalsportsbetting-2026-05-26` |
| SINNERS vs FlyQuest | `-155` / `+120` | `legalsportsbetting-2026-05-26` |

## Signals Used

The probability model combines market and statistical signals in logit space.
With the default `market_weight=0.75`, opening odds receive 75% weight and the
rank/form model receives 25% weight. If odds are unavailable for a matchup, the
model falls back entirely to statistical priors.

| Signal | File or Code Path | How It Is Used |
| --- | --- | --- |
| HLTV rank | `data/seed/stage1_teams.csv` | Lower rank improves the team's rating prior. |
| VRS rank | `data/seed/stage1_teams.csv` | Lower VRS rank improves the team's rating prior. |
| Stage seed | `data/seed/stage1_teams.csv` | Lower seed gives a smaller additional rating boost. |
| Opening market odds | `data/manual/odds_stage1.csv` | Converted from American odds to no-vig two-way probabilities. |
| Manual overrides | `data/manual/team_overrides.csv` | Optional additive rating adjustment for roster news, stand-ins, or other analyst overrides. Currently empty. |
| Elo-style rating | `data/manual/team_features.csv` | Optional feature. Rating above/below 1500 shifts the statistical prior. |
| Recent match win rate | `data/manual/team_features.csv` | Optional feature, shrunk by match sample size up to 20 matches. |
| Recent map win rate | `data/manual/team_features.csv` | Optional feature, shrunk by map sample size up to 50 maps. |
| Bo1 or Bo3 split | `data/manual/team_features.csv` | Uses Bo1 form for non-elimination/opening matches and Bo3 form for advancement/elimination matches. |
| Map pool score | `data/manual/team_features.csv` | Optional centered signal for map pool depth. |
| LAN win rate | `data/manual/team_features.csv` | Optional recent LAN signal, shrunk by match sample size. |
| Roster stability | `data/manual/team_features.csv` | Optional centered signal for continuity or disruption. |
| Bo3 favorite multiplier | `src/cologne_pickems/probability.py` | Increases favorite confidence in Bo3 matches with default multiplier `1.12`. |

Blank optional feature values are neutral. Rate signals shrink toward neutral
when sample sizes are small, which avoids overreacting to a tiny match history.
The current production feature file keeps feature values blank, so the live
recommendation is driven by odds, ranks, VRS, seed, and Swiss simulation.

Feature rows can be generated from local match history:

```powershell
& 'C:\Users\Owner\AppData\Local\Programs\Python\Python311\python.exe' -m cologne_pickems build-features data\manual\match_history.csv
```

`match_history.csv` must include:

```csv
date,team_a,team_b,team_a_maps,team_b_maps,best_of,lan
2026-05-01,Team A,Team B,2,1,3,true
```

## Simulation and Optimization

The simulator uses a 16-team Swiss structure:

- Round 1 uses the seeded opening Bo1 matchups in
  `data/seed/stage1_opening_matches.csv`.
- Later rounds group active teams by record.
- Pairings are sorted by Buchholz-style opponent score and original seed.
- Rematches are avoided through backtracking where possible.
- Advancement and elimination matches are Bo3; all other matches are Bo1.
- Terminal record distribution is checked to ensure exactly 16 final records.

The optimizer searches candidate Pick'Em slates and scores each slate against
every simulated stage outcome. For the default objective, it chooses the slate
with the highest simulated probability of at least five correct picks, using
expected correct picks as the tie-breaker.

## Backtest Results

Backtests use historical Stage 1 snapshots in `data/backtests/` and actual
final records from each event. The latest feature-check backtest output is
`outputs/backtests_feature_check/backtest_summary.md`.

| Event | Est. Pass | Expected Correct | Actual Correct | Passed | 3-0 Hits | 0-3 Hits | 3-1/3-2 Hits |
| --- | ---: | ---: | ---: | --- | --- | --- | --- |
| BLAST.tv Austin Major 2025 Stage 1 | 43.2% | 4.27 | 5 | yes | HEROIC | Fluxo | TYLOO, Lynn Vision, BetBoom |
| StarLadder Budapest Major 2025 Stage 1 | 57.4% | 4.76 | 4 | no | none | none | FaZe, B8, fnatic, PARIVISION |

Overall backtest pass rate: `1/2`.

## Robustness and Validation

| Check | Evidence | Purpose |
| --- | --- | --- |
| Data validation | `python -m cologne_pickems validate` | Confirms 16 teams, 8 opening matches, no duplicate teams, no unmatched references, complete odds coverage, no repeated opening teams, and no duplicate feature rows. |
| Full test suite | `python -m pytest` | Covers data validation, no-vig odds conversion, rank fallback, market/stat blending, feature shrinkage, Bo1/Bo3-specific form, Swiss terminal record counts, rematch avoidance, optimizer slot uniqueness, exact Pick'Em scoring, CLI output generation, and backtest scoring. |
| Determinism check | `outputs/determinism_a/` and `outputs/determinism_b/` | Same seed and run count produced identical summary values: pass probability `0.83`, expected correct `5.418`, evaluated slates `5000`. |
| Smoke simulation | `outputs/smoke/` | Confirms the simulator can write probability and summary outputs on a smaller `250` run sample. |
| Historical backtests | `outputs/backtests_feature_check/` | Checks the model against two completed Stage 1 events with known final records. |
| Source integrity check | Manual live verification on 2026-05-29 | Confirmed the public event, teams, opening matches, odds article, and historical backtest source pages existed at verification time. |

Fresh verification from 2026-05-29:

```text
cologne_pickems validate: clean
pytest: 16 passed
```

## Source Integrity Notes

The primary public sources checked for the current and historical data were:

- IEM Cologne Major 2026 Stage 1 HLTV event page:
  `https://www.hltv.org/events/9028/iem-cologne-major-2026-stage-1`
- IEM Cologne Major roster article:
  `https://www.hltv.org/news/44438/esl-reveals-iem-cologne-major-rosters`
- IEM Cologne Major 2026 Stage 1 odds guide:
  `https://www.legalsportsbetting.com/news/iem-cologne-major-2026-pickem-guide-for-stage-1-matches-05-26-2026/`
- BLAST.tv Austin Major 2025 Stage 1 HLTV event page:
  `https://www.hltv.org/events/8436/blasttv-austin-major-2025-stage-1`
- BLAST.tv Austin Major 2025 Stage 1 BO3.gg preview:
  `https://bo3.gg/articles/preview-blasttv-austin-major-2025-stage-1`
- StarLadder Budapest Major 2025 Stage 1 HLTV event page:
  `https://www.hltv.org/events/8504/starladder-budapest-major-2025-stage-1`
- StarLadder Budapest Major 2025 betting tips:
  `https://esportbet.com/starladder-budapest-major-2025-betting-tips-monday-november-24/`

Known caveat: the LegalSportsBetting article table lists GamerLegion vs NRG as
`-230/+175`, while its prose later mentions GamerLegion as `-200`. The model
uses the table value stored in `data/manual/odds_stage1.csv`.

## Quick Start

```powershell
& 'C:\Users\Owner\AppData\Local\Programs\Python\Python311\python.exe' -m pip install -e .
& 'C:\Users\Owner\AppData\Local\Programs\Python\Python311\python.exe' -m cologne_pickems validate
& 'C:\Users\Owner\AppData\Local\Programs\Python\Python311\python.exe' -m cologne_pickems recommend --runs 100000
```

Outputs are written to `outputs/`.

## Data Inputs

- `data/seed/stage1_teams.csv`: 16 Stage 1 teams with seed/rank priors.
- `data/seed/stage1_opening_matches.csv`: opening Bo1 matchups.
- `data/manual/odds_stage1.csv`: manual American odds snapshot for opening
  matches.
- `data/manual/team_overrides.csv`: optional manual rating adjustments.
- `data/manual/team_features.csv`: optional robust signals such as Elo-style
  rating, recent form, map pool, Bo1/Bo3 split, LAN form, and roster stability.

The model is for Pick'Em forecasting, not betting advice.
