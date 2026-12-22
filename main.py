"""IMDb ETL laboratory. Run from any directory with Python 3.11 and Java 17."""
import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys

from pyspark.sql import SparkSession
from queries import TASKS
from reporting import write_report

ROOT = Path(__file__).resolve().parent
FILES = {
    "akas": ("title.akas.tsv.gz", "titleId ordering title region language types attributes isOriginalTitle"),
    "names": ("name.basics.tsv.gz", "nconst primaryName birthYear deathYear primaryProfession knownForTitles"),
    "basics": ("title.basics.tsv.gz", "tconst titleType primaryTitle originalTitle isAdult startYear endYear runtimeMinutes genres"),
    "principals": ("title.principals.tsv.gz", "tconst ordering nconst category job characters"),
    "episodes": ("title.episode.tsv.gz", "tconst parentTconst seasonNumber episodeNumber"),
    "ratings": ("title.ratings.tsv.gz", "tconst averageRating numVotes"),
}


def validate_inputs(directory):
    problems = []
    for filename, _ in FILES.values():
        path = directory / filename
        if not path.is_file():
            problems.append(f"{filename} — відсутній")
        elif path.stat().st_size < 18:
            problems.append(f"{filename} — порожній або неповний")
        else:
            with path.open("rb") as handle:
                if handle.read(2) != b"\x1f\x8b":
                    problems.append(f"{filename} — це не gzip")
    if problems:
        raise ValueError("Перевірте вхідні файли:\n" + "\n".join(problems))


def register_views(spark, directory):
    for view, (filename, columns) in FILES.items():
        schema = ", ".join(f"`{column}` STRING" for column in columns.split())
        frame = (spark.read.schema(schema).option("header", "true")
                 .option("sep", "\t").option("quote", "\u0000")
                 .option("nullValue", r"\N").option("mode", "FAILFAST")
                 .csv((directory / filename).resolve().as_uri()))
        frame.createOrReplaceTempView(view)
    spark.sql("""
        SELECT titleId, MIN(title) AS title
        FROM akas WHERE isOriginalTitle = '1' AND title IS NOT NULL
        GROUP BY titleId
    """).createOrReplaceTempView("original_titles")


def save_local_result(result, destination):
    """Stream Spark rows to a local TSV without Hadoop's Windows file writer."""
    destination.mkdir(parents=True, exist_ok=False)
    columns = result.columns
    sample = []
    count = 0
    with (destination / "part-00000.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        for row in result.toLocalIterator(prefetchPartitions=False):
            writer.writerow(tuple(row))
            if count < 10:
                sample.append(row.asDict())
            count += 1
    return count, columns, sample


def main():
    parser = argparse.ArgumentParser(description="Виконання лабораторної роботи IMDb")
    parser.add_argument("--input", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--name", default="________________")
    parser.add_argument("--group", default="________________")
    parser.add_argument("--master", default="local[4]", help="Режим виконання Spark")
    parser.add_argument("--tasks", type=int, nargs="+", choices=range(1, 9), default=list(range(1, 9)))
    args = parser.parse_args()
    validate_inputs(args.input)
    run_dir = args.output.resolve() / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    run_dir.mkdir(parents=True, exist_ok=False)
    spark = (SparkSession.builder.appName("IMDb ETL Laboratory")
             .master(args.master).config("spark.sql.shuffle.partitions", "64")
             .config("spark.sql.ansi.enabled", "false").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    summaries = []
    try:
        register_views(spark, args.input.resolve())
        for number in sorted(set(args.tasks)):
            title, sql = TASKS[number]
            print(f"\nЗавдання {number}. {title}", flush=True)
            result = spark.sql(sql)
            destination = run_dir / f"task_{number:02d}"
            count, columns, sample = save_local_result(result, destination)
            summaries.append((number, title, sql, count, columns, sample))
            print(f"Збережено рядків: {count}. Каталог: {destination}", flush=True)
        write_report(run_dir, summaries, args.name, args.group)
        print(f"\nГотово. Звіт і результати: {run_dir}")
    finally:
        spark.stop()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileNotFoundError) as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
