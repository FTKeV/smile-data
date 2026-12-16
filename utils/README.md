# utils

| File | Purpose |
|---|---|
| `BEL_ST-Study-Data.schema.json` | JSON Schema for the export format, with the semantics of each field in its descriptions |
| `validate_study_data.py` | Validates an export against the schema |
| `generate_synthetic_study.py` | Produces synthetic study exports with matching engagement exports for development and demonstration |
| `build_pages.py` | Builds the [GitHub Pages site](../README.md#development-and-publishing) from the two HTML files and selected demo exports |

All scripts use Python 3. Only the validator needs an additional package.

```
pip install jsonschema
```

## Validating an export

```
python3 utils/validate_study_data.py dummy-data/USA_MU-Study-Data-synthetic.json utils/BEL_ST-Study-Data.schema.json
```

The schema path is optional and defaults to the schema next to the export.
Pass it explicitly when the two are in different folders:

```
python3 utils/validate_study_data.py <export.json> utils/BEL_ST-Study-Data.schema.json
```

Beyond plain schema validation the script also parses each embedded game
measurement and checks it against the envelope definition, confirms the MRAST
payloads parse, and cross checks every resource count against the actual
number of records. It exits non zero when anything fails.

## Generating a synthetic study

```
python3 utils/generate_synthetic_study.py --profile miskatonic --out dummy-data/USA_MU-Study-Data-synthetic.json --fps 10
```

### Options

| Option | Meaning |
|---|---|
| `--profile NAME` | Which cohort to generate. One of `miskatonic`, `hawkins`, `unseen`. Defaults to `miskatonic`. |
| `--out PATH` | Where to write the export. Defaults to `<SITE>-Study-Data-synthetic.json` in the current folder. |
| `--fps N` | Frame rate of the per frame facial action unit series. Defaults to 30. |
| `--list-profiles` | Print the available profiles with their site, country and investigator, then exit. |
| `--no-engagement` | Write only the study export. By default the three engagement exports are written next to it. |
| `--help` | Full description, including the study calendar the generator follows. |

Next to the study export the generator writes the engagement exports of the
same cohort, named the way the platform names them: a Companion App task
status and the module status under both of its names. Their scheduled and
completed counts come from the same decisions that produced the questionnaire
responses, so the two agree exactly. Game play includes the five shop
purchases of the real game at their real prices, with a running credit
balance.

`--fps` is the main size control, because the action unit series dominate the
output. At 30 frames per second a cohort runs to roughly 60 MB, at 10 frames
per second to roughly 30 MB. Lowering it does not remove the series, it only
samples the face less often.

Each profile is seeded, so the same command always produces the same file. The
three datasets in `dummy-data/` were made with:

```
python3 utils/generate_synthetic_study.py --profile miskatonic --out dummy-data/USA_MU-Study-Data-synthetic.json --fps 10
python3 utils/generate_synthetic_study.py --profile hawkins    --out dummy-data/USA_HK-Study-Data-synthetic.json --fps 10
python3 utils/generate_synthetic_study.py --profile unseen     --out dummy-data/GBR_UU-Study-Data-synthetic.json --fps 10
```

See `dummy-data/README.md` for what those cohorts contain.

## Adding a cohort

Add an entry to `PROFILES` in the generator. A profile needs a site code and
country, an investigator, a participant roster of name, birth year, gender and
a risk marker flag, a start date, a seed, and a `phenotype` block. The
phenotype controls the cohort's character: its overall symptom level, whether
anxiety runs high or low relative to the other sites, how much the risk marker
raises entry severity, and how strongly sleep, isolation, irritability and
stress reporting respond to symptom level. It also sets what fraction of
participants respond to the intervention and how large that effect can be.

An optional `incidents` block names participants who deteriorate sharply
partway through, giving a study day and a magnitude for each.

Everything else, including the study calendar, the instruments and their
schedules, and the game content, is shared across profiles and does not need
touching.
