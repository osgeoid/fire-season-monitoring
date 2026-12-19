"""Write sample-data/rainfall.csv: made-up daily rainfall for three imaginary stations, for the example chapter.

Usage: python sample-data/make_sample.py

The values are random numbers with a wet season from November to April, generated with a fixed seed so
the file is the same on every run. They are not observations and describe no real place.
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
days = pd.date_range("2023-01-01", "2023-12-31", freq="D")
wet_season = days.month.isin([11, 12, 1, 2, 3, 4])
rows = []
for station, scale in [("Station A", 1.0), ("Station B", 0.7), ("Station C", 1.3)]:
    p_rain = np.where(wet_season, 0.55, 0.12)                 # chance of a rainy day
    amount = rng.gamma(shape=0.8, scale=12.0 * scale, size=len(days))
    rain = np.where(rng.random(len(days)) < p_rain, amount, 0.0)
    rows.append(pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "station": station, "rain_mm": rain.round(1)}))
out = Path(__file__).resolve().parent / "rainfall.csv"
pd.concat(rows).to_csv(out, index=False)
print(f"wrote {out.name}: {sum(len(r) for r in rows)} rows")
