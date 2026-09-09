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

Dropping a folder indexes every export in it but reads no participant data yet.
A load report under the header lists each file with the number of participants
it holds, and names any file that could not be read, with the reason. The report
stays visible after loading and can be hidden.

Then: pick a study file on the left, pick a participant, and read their timeline.
Selecting a study reads its participants from the file at that moment. Only the
selected study is held in memory, so a folder of any size can be opened at once,
and single files far beyond what a browser can hold as one string work too.
The strip above the timeline zooms with the scroll wheel, pans by dragging, and
resets on double click. Clicking a mark selects the matching event, and every
event expands to show its meaning, its units, the documents it is defined in,
and its raw JSON.

Exports in which every value is wrapped in a one element array, as some
processing pipelines produce, are recognized and normalized on load. The load
report says when this happened. Exports in the documented format are read as
they are.

## Everything stays on your machine

The explorer is a single static HTML file. It fetches nothing, uploads nothing,
and needs no server, no network and no installation. Your browser reads the
files you select and parses the study you pick, and that is all. Study data
never leaves your machine.
