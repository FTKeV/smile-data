# SMILE Study Data Explorer and Codebook

**[Open the explorer](https://ftkev.github.io/smile-data/)** · **[Read the codebook](https://ftkev.github.io/smile-data/codebook.html)**

Explore SMILE study exports in your browser. Follow a participant through
game sessions, questionnaires, daily prompts and video diary analyses. The
codebook explains how each measure was collected, its units and the
[limits to consider when analysing it](https://ftkev.github.io/smile-data/codebook.html#caveats).

## Try the demo

1. Open the explorer and choose **Load dummy data**. The browser downloads
   the sample files from GitHub Pages and opens an overview of all four sites.
2. Select **GBR-UU**, **USA-HK** or **USA-MU** to see a synthetic cohort
   of 22 participants over eight weeks, including Companion App engagement.
3. Pick a participant. Click a mark on the timeline to jump to an event,
   then expand the event to see its meaning, units, sources and raw JSON.

The [sample data](dummy-data/) includes the three synthetic cohorts and
43 test records from the Belgian test site. It contains no real participant
data. The **Load dummy data** button is available only on GitHub Pages.

## Explore your own exports

Drop a folder onto the explorer or click to browse. The explorer finds JSON
exports in subfolders and recognises them by content. It reads the site and
country from each file. **Your files stay in your browser.** The explorer
never uploads them.

To work offline, download [`explorer.html`](explorer.html) and
[`codebook.html`](codebook.html) into the same folder and open
`explorer.html` in your browser. Both pages work without a server or an
installation. You can also open a local copy of `dummy-data/` this way.

### Navigate the data

- **Load report** lists the files, participant counts and any problems.
  It opens automatically when a file fails to load.
- **Study files** starts with all sites in view. Click files to select a
  subset and use **clear** to return to all files. If a participant appears
  in several exports, the explorer combines their timelines and game progress
  and keeps each event's source.
- **Timeline** lets you filter by event type or search for a measurement.
  Scroll over the strip to zoom, drag to pan and double-click to reset.

The explorer indexes exports before reading the full participant records.
It reads small selections automatically. For large selections, the overview
offers a button to read the files when you are ready. The explorer keeps
derived events in memory and reads the raw JSON again on demand.

It also recognises values wrapped in single-element arrays and exports
nested under `export_data` alongside `export_metadata`. The load report
identifies these formats.

## Development and publishing

See [the utilities guide](utils/) for the export schema, validator and
synthetic data generator.

The [GitHub Actions workflow](.github/workflows/pages.yml) publishes changes
to the pages, demo data or build files on `main`. You can also run it manually
from the Actions tab. The [build script](utils/build_pages.py) creates a
fresh `_site/` containing the explorer at both `/` and `explorer.html`, the
codebook and the explicitly listed demo exports compressed with gzip.

To preview the Pages build locally, start in the repository root with
no existing `_site/` directory and run

```sh
python3 utils/build_pages.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Open [the local preview](http://127.0.0.1:8000/) in a browser.
