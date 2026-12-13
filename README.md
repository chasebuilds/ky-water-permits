# Kentucky water permits

Explore 403,120 numeric discharge-monitoring results across 2,999 Kentucky permits for federal fiscal year 2025 (October 2024 through September 2025). The [recurring exceedances CSV](recurring_exceedances.csv) lists 730 permit and parameter combinations across 378 permits where EPA recorded a positive exceedance percentage in at least two monitoring months.

For example, permit KY0002658 had a positive exceedance percentage for total recoverable zinc in all 12 months. Look up a permit in [EPA's monitoring data tool](https://echo.epa.gov/trends/loading-tool/get-data/monitoring-data-download) for facility details.

## Query the measurements

Download [the zipped SQLite database](kentucky-water.sqlite.zip), extract it and open it with a SQLite client. This query shows the underlying results for the zinc example.

```sql
SELECT period_end, outfall, result_qualifier, result, result_unit,
       limit_qualifier, permit_limit, limit_unit, exceedance_pct
FROM measurements
WHERE permit = 'KY0002658' AND parameter_code = '01094'
  AND exceedance_pct > 0
ORDER BY period_end, outfall, result_id;
```

The `recurring_exceedances` view groups by permit and parameter across outfalls. Each calendar month counts once. Qualifiers and units remain attached to reported and limit values. The view uses EPA's published `EXCEEDENCE_PCT` field. A missing percentage means the source supplied no percentage. Some permits report several statistics for one pollutant.

## Source and reproducibility

The source is EPA ECHO's ICIS-NPDES Kentucky FY2025 discharge-monitoring and permit-limit export. This edition includes numeric DMR results with a value ID. It omits missing reports and does not cover all forms of noncompliance. The schema contains permit, outfall, parameter, date, measurement, unit, qualifier and limit fields. The public files omit source comments, addresses and contact information.

[EPA download selector](https://echo.epa.gov/tools/data-downloads/icis-npdes-dmr-and-limit-data-set) · [Original ZIP](https://echo.epa.gov/files/echodownloads/NPDES_by_state_year/KY_FY2025_NPDES_DMRS_LIMITS.zip) · [EPA field definitions](https://echo.epa.gov/tools/data-downloads/icis-npdes-dmr-summary)

Run `python build.py` with Python 3.11 or newer to fetch the export and rebuild the uncompressed SQLite database and CSV. To use a saved download, run `python build.py --archive path/to/source.zip`. The database's `source` table records the archive URL and SHA-256. EPA may revise historical results.
