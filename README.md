# SMILE study data

Tools for reading SMILE study data exports.

| | |
|---|---|
| `explorer.html` | Browse a dataset: study file, participant, event timeline |
| `codebook.html` | What every record means, how it was measured, and its units |
| `dummy-data/` | Test datasets, none containing real participant data |
| `utils/` | Export schema, a validator, and the synthetic data generator |

## Using the explorer

Open `explorer.html` in a browser. Drop a folder of exports onto the page, or
click to browse to one. `dummy-data/` works as a starting point.

Files are found recursively and recognized by their content, so the folder
layout does not matter and nothing needs configuring. Site and country are read
from each file.

Then: pick a study file on the left, pick a participant, and read their timeline.
The strip above the timeline zooms with the scroll wheel, pans by dragging, and
resets on double click. Clicking a mark selects the matching event, and every
event expands to show its meaning, its units, the documents it is defined in,
and its raw JSON.

## Everything stays on your machine

The explorer is a single static HTML file. It fetches nothing, uploads nothing,
and needs no server, no network and no installation. Your browser reads the
files you select, parses them in memory, and that is all. Study data never
leaves your machine.
