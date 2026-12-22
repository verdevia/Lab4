"""Run a small synthetic dataset through all eight tasks."""
import csv
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = {
    "title.akas.tsv.gz": [
        ["titleId", "ordering", "title", "region", "language", "types", "attributes", "isOriginalTitle"],
        ["tt1", "1", "Long Film", "US", "en", r"\N", r"\N", "1"],
        ["tt1", "2", "Довгий фільм", "UA", "uk", r"\N", r"\N", "0"],
        ["tt2", "1", "Series", "UA", "uk", r"\N", r"\N", "1"],
        ["tt2", "2", "Series alias", "UA", "en", r"\N", r"\N", "0"],
    ],
    "name.basics.tsv.gz": [
        ["nconst", "primaryName", "birthYear", "deathYear", "primaryProfession", "knownForTitles"],
        ["nm1", "Test Actor", "1850", r"\N", "actor", "tt1"],
        ["nm2", "Test Writer", "1901", r"\N", "writer", "tt2"],
    ],
    "title.basics.tsv.gz": [
        ["tconst", "titleType", "primaryTitle", "originalTitle", "isAdult", "startYear", "endYear", "runtimeMinutes", "genres"],
        ["tt1", "movie", "Long Film", "Long Film", "0", "1985", r"\N", "121", "Drama,Comedy"],
        ["tt2", "tvSeries", "Series", "Series", "1", "1991", r"\N", "45", "Drama"],
    ],
    "title.principals.tsv.gz": [
        ["tconst", "ordering", "nconst", "category", "job", "characters"],
        ["tt1", "1", "nm1", "actor", r"\N", '["Hero"]'],
    ],
    "title.episode.tsv.gz": [
        ["tconst", "parentTconst", "seasonNumber", "episodeNumber"],
        ["tt3", "tt2", "1", "1"],
        ["tt4", "tt2", "1", "2"],
    ],
    "title.ratings.tsv.gz": [
        ["tconst", "averageRating", "numVotes"],
        ["tt1", "8.5", "100"],
        ["tt2", "7.5", "50"],
    ],
}


def read_rows(folder):
    rows = []
    for part in folder.glob("part-*.tsv"):
        with part.open(encoding="utf-8", newline="") as handle:
            rows.extend(csv.DictReader(handle, delimiter="\t"))
    return rows


def main():
    with tempfile.TemporaryDirectory() as temporary:
        base = Path(temporary)
        data = base / "data"
        data.mkdir()
        for filename, rows in FIXTURES.items():
            with gzip.open(data / filename, "wt", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle, delimiter="\t", quotechar=None, quoting=csv.QUOTE_NONE, lineterminator="\n")
                writer.writerows(rows)
        output = base / "results"
        subprocess.run([sys.executable, str(ROOT / "main.py"), "--input", str(data),
                        "--output", str(output), "--master", "local[2]"], check=True)
        run = next(output.glob("run_*"))
        results = [read_rows(run / f"task_{i:02d}") for i in range(1, 9)]
        assert len(results[0]) == 3
        assert [r["nconst"] for r in results[1]] == ["nm1"]
        assert results[2][0]["runtimeMinutes"] == "121"
        assert results[3][0]["primaryName"] == "Test Actor"
        assert results[4][0]["region"] == "UA" and results[4][0]["titleCount"] == "1"
        assert results[5][0]["episodeCount"] == "2"
        assert {r["decade"] for r in results[6]} == {"1980", "1990"}
        assert {r["genre"] for r in results[7]} == {"Drama", "Comedy"}
        assert (run / "report.docx").is_file() and (run / "report.md").is_file()
        print("All eight smoke tests passed.")


if __name__ == "__main__":
    main()
