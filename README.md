# Impact of Social Media on Life

A Marimo notebook that explores survey patterns between social-media use and outcomes such as sleep, stress, mental health, GPA, and reported overall impact. The charts describe observed group differences; they do not establish cause and effect.

## Project structure

- `CSV/` — raw and cleaned survey CSV files.
- `PY/` — Marimo notebook, preprocessing script, and notebook layout.
- `JSON/` — notebook KPI and chart output snapshots.
- `export/` — Vega-Lite specs, metadata, fixtures, manifest, preview, and export/check scripts. `export/data/` is generated locally by the exporter and is ignored by Git.
- `requirements.txt` — direct Python dependencies pinned to the versions installed in the project environment.

## Data source

[Impact of Social Media on Life — Kaggle](https://www.kaggle.com/datasets/harishyadav0506/impact-of-social-media-on-life) — **CC0: Public Domain**.

## Windows PowerShell

From the project root, create an environment and install dependencies:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The cleaned CSV is included. To regenerate it from the raw CSV, run:

```powershell
python PY/preprocessing.py
```

Open or run the notebook:

```powershell
marimo edit PY/Social_media_impact_on_life.py
```

Generate the Vega-Lite export and run its spec-field check:

```powershell
python export/run_export.py
```

Check that local export files are reachable over HTTP:

```powershell
python export/check_preview.py
```

For the browser preview, serve the export folder with `python -m http.server 8000 --directory export`, then open `http://127.0.0.1:8000/preview/`. The preview loads Vega scripts from jsDelivr and therefore needs an internet connection.

The active environment has Marimo `0.24.0`; the notebook metadata records `0.26.1` as its generator version. The requirements file reflects the installed environment.
