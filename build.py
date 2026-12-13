"""Build a Kentucky discharge monitoring database from EPA's FY2025 state export."""
import argparse
import csv
import hashlib
import io
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parent
URL = "https://echo.epa.gov/files/echodownloads/NPDES_by_state_year/KY_FY2025_NPDES_DMRS_LIMITS.zip"
FIELDS = ("EXTERNAL_PERMIT_NMBR PERM_FEATURE_NMBR MONITORING_PERIOD_END_DATE PARAMETER_CODE "
          "PARAMETER_DESC DMR_VALUE_ID DMR_VALUE_QUALIFIER_CODE DMR_VALUE_NMBR DMR_UNIT_DESC "
          "LIMIT_VALUE_ID LIMIT_VALUE_QUALIFIER_CODE LIMIT_VALUE_NMBR LIMIT_UNIT_DESC "
          "STATISTICAL_BASE_CODE EXCEEDENCE_PCT").split()


def measurements(reader):
    for row in reader:
        if not row["DMR_VALUE_ID"] or not row["DMR_VALUE_NMBR"]:
            continue
        values = [row[k] or None for k in FIELDS]
        month, day, year = values[2].split("/")
        values[2] = f"{year}-{month:0>2}-{day:0>2}"
        yield values


def build(archive, out):
    db = sqlite3.connect(out / "kentucky-water.sqlite")
    with zipfile.ZipFile(archive) as z, z.open("KY_FY2025_NPDES_DMRS.csv") as f:
        reader = csv.DictReader(io.TextIOWrapper(f, encoding="cp1252", newline=""))
        if not set(FIELDS) <= set(reader.fieldnames):
            raise ValueError("EPA export schema changed")
        db.execute("""CREATE TABLE raw(permit TEXT, outfall TEXT, period_end TEXT, parameter_code TEXT,
                   parameter TEXT, result_id TEXT, result_qualifier TEXT, result REAL, result_unit TEXT,
                   limit_id TEXT, limit_qualifier TEXT, permit_limit REAL, limit_unit TEXT,
                   statistical_base TEXT, exceedance_pct REAL)""")
        db.executemany("INSERT INTO raw VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", measurements(reader))
    db.executescript("""
        CREATE TABLE measurements AS SELECT DISTINCT * FROM raw;
        DROP TABLE raw;
        CREATE INDEX by_permit ON measurements(permit,parameter_code,period_end);
        CREATE VIEW recurring_exceedances AS
          SELECT permit, parameter_code, parameter, count(DISTINCT substr(period_end,1,7)) AS months,
                 min(period_end) AS first_period, max(period_end) AS latest_period,
                 count(DISTINCT result_id) AS results
          FROM measurements WHERE exceedance_pct > 0
          GROUP BY permit,parameter_code,parameter HAVING count(DISTINCT substr(period_end,1,7)) >= 2;
    """)
    with (out / "recurring_exceedances.csv").open("w", encoding="utf8", newline="") as f:
        cursor = db.execute("SELECT * FROM recurring_exceedances ORDER BY months DESC,permit,parameter_code,parameter")
        w = csv.writer(f)
        w.writerow([c[0] for c in cursor.description])
        w.writerows(cursor)
    with archive.open("rb") as f:
        checksum = hashlib.file_digest(f, "sha256").hexdigest()
    db.execute("CREATE TABLE source(url TEXT, sha256 TEXT)")
    db.execute("INSERT INTO source VALUES (?,?)", (URL,checksum))
    db.commit()
    db.execute("VACUUM")
    print(db.execute("SELECT count(*),count(DISTINCT result_id),count(DISTINCT permit),min(period_end),max(period_end) FROM measurements").fetchone())
    print(db.execute("SELECT count(*) FROM recurring_exceedances").fetchone(),checksum)
    assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, help="Existing EPA ZIP, otherwise downloaded from EPA")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        temp = Path(tmp)
        archive = args.archive or temp / "source.zip"
        if not args.archive:
            urlretrieve(URL, archive)
        build(archive, temp)
        for name in ("kentucky-water.sqlite", "recurring_exceedances.csv"):
            (temp / name).replace(ROOT / name)
