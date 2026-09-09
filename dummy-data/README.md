# Dummy data

None of the files here contain real participant data.

| File | Site | Origin |
|---|---|---|
| `BEL_ST-Study-Data-2026-02-19T10_42_15.497Z.json` | BEL-ST, Belgium | Platform export of the Belgian test site, pseudonymous |
| `USA_MU-Study-Data-synthetic.json` | USA-MU, Miskatonic University | Generated |
| `USA_HK-Study-Data-synthetic.json` | USA-HK, Hawkins | Generated |
| `GBR_UU-Study-Data-synthetic.json` | GBR-UU, Unseen University | Generated |

The three synthetic files were produced by `utils/generate_synthetic_study.py`
and are reproducible from their seeds:

```
python3 utils/generate_synthetic_study.py --profile miskatonic --out dummy-data/USA_MU-Study-Data-synthetic.json --fps 10
python3 utils/generate_synthetic_study.py --profile hawkins    --out dummy-data/USA_HK-Study-Data-synthetic.json --fps 10
python3 utils/generate_synthetic_study.py --profile unseen     --out dummy-data/GBR_UU-Study-Data-synthetic.json --fps 10
```

Each carries 22 participants through the full documented study calendar of
eight weeks: 14 days of baseline, five intervention weeks with one game module
unlocked per week, and a closing week with the acceptance instruments. All
three validate against `utils/BEL_ST-Study-Data.schema.json`.

Each synthetic cohort comes with its engagement exports, three files per site
named as the platform names them: `<SITE>-companion-task-status-<time>.json`
with the scheduled and completed Companion App tasks, and the module status as
`<SITE>-completeness-status-<time>.json` and `<SITE>-engagement-period-<time>.json`.
Their counts agree with the questionnaire responses in the study export. The
game play includes the five shop purchases of the real game.

## What the synthetic cohorts contain

The generator models a latent symptom level per participant that drives every
data stream at once: questionnaire scores, ESM answers, behaviour in the game,
and the facial, vocal and linguistic features derived from the diary videos.
Three structures are built into the data on purpose.

**A treatment dose response.** Participants who complete more of the game
improve more. Responsiveness is drawn independently of entry severity, so the
relationship survives adjustment for baseline rather than being an artefact of
who stayed. Drop outs are both sicker at entry and less improved, which
reproduces confounding by indication.

**A risk marker that is never labelled.** In each cohort a subset of
participants carries an elevated entry level. At Miskatonic these share family
names, at Hawkins they are the ones with prior exposure to the town's events.
Nothing in the data marks them as a group.

**Three participants per horror flavoured site who deteriorate mid study.**
They enter unremarkable, then something happens to them outside the study.
Their symptom scores jump within days, sleep collapses, they withdraw socially,
and the PHQ-9 self harm item stops being benign. That item reaches 2 or 3 only
for them and never for anyone else in the cohort.

## Site characteristics

| | Miskatonic | Hawkins | Unseen |
|---|---|---|---|
| Mean GAD-7 | 12.0 | 12.1 | 7.3 |
| Mean PSWQ-C | 25.3 | 23.5 | 18.1 |
| Mean ESM sleep quality | 4.41 | 4.08 | 5.14 |
| Dose response, modules against anxiety improvement | r = 0.49 | r = 0.68 | r = 0.30 |
| Participants with a raised self harm item | 3 | 3 | 0 |
| Finished all five modules | 8 of 22 | 10 of 22 | 8 of 22 |

The three phenotypes are deliberately distinct. Miskatonic is dread shaped,
with worry and isolation dominant. Hawkins is trauma shaped, with the worst
sleep of the three, hyperarousal and elevated reporting of stressful events.
Unseen is stress shaped, with irritability rather than fear, and a milder
cohort overall. The weak dose response at Unseen is a floor effect: with less
symptom burden at entry there is less room to improve.

## Attrition

Everyone starts the game. Attrition concentrates on module 3, the core beliefs
work, and on module 5, the social confidence work, which are the two
psychologically demanding chapters.

| Furthest point reached | Miskatonic | Hawkins | Unseen |
|---|---|---|---|
| Stopped during module 2 | 3 | 2 | 2 |
| Stopped during module 3 | 6 | 5 | 5 |
| Stopped during module 4 | 3 | 1 | 2 |
| Stopped during module 5 | 2 | 4 | 5 |
| Completed all five | 8 | 10 | 8 |

A participant counts as having completed the game when their measurements
reach the final instrumented checkpoints of module 5. The explorer marks these
participants with a green `COMPLETED` badge. Participants who abandon the game
keep using the Companion App for a while afterwards, so their questionnaire and
ESM records continue past their last game session, which is what real attrition
looks like.

## A note on the progress fractions

Progress is inferred from the measurement stream, because the export format
carries no explicit progress or completion records. A measurement name
identifies what was measured but not which checkpoint it came from, so where
the same target is instrumented at more than one checkpoint the records cannot
be told apart. Those checkpoints are excluded from the denominators, which is
why module 3 counts out of 9 rather than 10. All progress figures are therefore
lower bounds.
