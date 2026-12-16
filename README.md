# Subject Occupancy in Regions

![Home Range Map: made-up collars over the Mara census blocks of the MEP-DEV test instance](resources/thumbnail.png)

Estimates each subject's home range from its EarthRanger GPS tracks, then measures how much of each region (for example a conservancy, park or census block) that home range covers. The results are shown as a map of the home ranges over the regions, plus a table of each subject's occupancy per region.

Documentation: [docs/index.html](docs/index.html) (User Guide, Technical Guide and Troubleshooting).

## What it produces

- **Home Range Map**: each subject's elliptical time-density home range, coloured by percentile (50% to 99.9%), drawn over the outlines of the chosen regions. Hover a home range to see whose it is and its percentile; hover a region to see its name.
- **Occupancy table**: for each subject and each region its home range reaches:

  | Column | Meaning |
  |---|---|
  | Subject Name | The subject |
  | Region | The region's name |
  | Region Area (km²) | The whole region's area |
  | Area Covered (km²) | The part of the region inside the subject's home range |
  | Occupancy (%) | Area Covered ÷ Region Area × 100: the share of the **region** the home range covers |
  | Share of Home Range (%) | Area Covered ÷ home range area × 100: the share of the **home range** that lies inside the region |

- **Files** attached to each dashboard view: the occupancy table as a CSV, with the same column names as the table, and the map as a stand-alone HTML file.

### How occupancy is measured

- The home range is the subject's **99.9th percentile** elliptical time-density area.
- Areas are measured in metres in the local UTM zone of the home range, so they stay accurate at any latitude.
- Regions with the same name are merged into one region first.
- Only regions with an area are measured. Lines and points, such as roads and outposts, are drawn on the map but left out of the table.
- Regions the home range doesn't reach are left out of the table.
- Regions may overlap, so one subject can cover parts of several regions at once, and its Share of Home Range values can add up to more than 100.

## Requirements

- An **EarthRanger** connection set up in the workflow runner.
- A **subject group** in EarthRanger whose subjects have GPS fixes in the time range.
- **Regions** saved in EarthRanger as polygon features and collected in a **feature group**, for example a group of conservancies or census blocks.

---

## 1. Load the Workflow

In the workflow runner, add a new template using this repository's URL. Once added, select **subject-occupancy-roi** from the templates list to load it.

---

## 2. Configure the Workflow

The sections are listed in the order they appear on the form.

### Workflow Details

| Field | Description | Default |
|---|---|---|
| Workflow Name *(required)* | A short name to identify this run | — |
| Workflow Description | Optional notes about the run | empty |

### Data Source

| Field | Description | Default |
|---|---|---|
| Data Source *(required)* | The EarthRanger connection to use. It provides both the subjects' GPS fixes and the regions. | — |

### Time Range

| Field | Description | Default |
|---|---|---|
| Since *(required)* | Start of the period to analyse | — |
| Until *(required)* | End of the period to analyse | — |
| Timezone | Optional timezone for Since/Until | — |

### Subject Group

| Field | Description | Default |
|---|---|---|
| Subject Group Name *(required)* | The subject group whose home ranges are measured, picked from a drop-down of the data source's subject groups. ⚠️ A group with mixed subtypes could lead to unexpected results. | — |

### Regions

| Field | Description | Default |
|---|---|---|
| Feature Group *(required)* | The EarthRanger feature group whose polygons are the regions to measure occupancy in, picked from a drop-down of the data source's feature groups. Every feature in the group becomes a region, and the regions are outlined on the map. Only polygons are measured; lines and points are drawn but left out of the table. | — |

To use a different set of regions, make a feature group for them in EarthRanger (or ask your EarthRanger administrator to); it then appears in the drop-down.

### Group Data

How the dashboard is split into views.

| Field | Description | Default |
|---|---|---|
| Group by | Add **Category → Subject Name** to give each subject its own view of the map and table. Leave the list empty to show every subject together in one view. | empty (one view) |

### Map Base Layers *(advanced)*

The map imagery under the home ranges and regions. The defaults can be left as they are.

### Trajectory Segment Filter *(advanced)*

Limits on the length, duration and speed of the track segments used for the home ranges. The defaults drop only implausible segments and can be left as they are.

---

## 3. Run the Workflow and find the results

Click **Submit**. The workflow fetches the subjects' observations and the regions, builds trajectories, estimates home ranges, measures occupancy and draws the dashboard.

Files are written to the workflow's results folder (`ECOSCOPE_WORKFLOWS_RESULTS`):

| File | Description |
|---|---|
| `subject_occupancy_*.csv` | The occupancy table, one file per dashboard view |
| `*_home_range_map.html` | The map, one file per dashboard view |
| other `*.html` | The table as the dashboard shows it |

---

## Developing

```bash
# recompile spec.yaml (first time: --install; after that: --update, which bumps VERSION.yaml)
./dev/recompile.sh --update

# run the offline test cases (fixtures in dev/mock-io, no connection needed)
./dev/pytest-cli.sh subject-occupancy-roi --case mock --skip-setup
./dev/pytest-cli.sh subject-occupancy-roi --case mock-by-subject --skip-setup

# rebuild the made-up subjects (seeded: the same data every time)
pixi run --manifest-path ecoscope-workflows-subject-occupancy-roi-workflow/pixi.toml python dev/fixtures/build_mock_fixtures.py
```

The offline cases replay two files from `dev/mock-io/`: five made-up collars (written by `dev/fixtures/build_mock_fixtures.py`) and the "Mara Census Blocks" feature group of the MEP-DEV test EarthRanger (recorded by `dev/fixtures/record_mep_dev_regions.py`, which needs that connection). The thumbnail is the map of the `mock` case.

The workflow needs two packages: `ecoscope-platform`, which includes the per-subject home ranges (`call_home_range_from_args`), and `ecoscope-workflows-ext-custom` for the occupancy and map helper tasks (`compute_region_occupancy`, `combine_map_layers_pydeck`, `view_state_from_gdf_pydeck`); see the [Technical Guide](docs/technical-guide.html).
