TASKS = {
    1: ("Назви для регіону UA", """
        SELECT DISTINCT titleId, title
        FROM akas
        WHERE region = 'UA' AND title IS NOT NULL
        ORDER BY titleId, title
    """),
    2: ("Люди, народжені у XIX столітті", """
        SELECT nconst, primaryName, CAST(birthYear AS INT) AS birthYear
        FROM names
        WHERE CAST(birthYear AS INT) BETWEEN 1801 AND 1900
        ORDER BY birthYear, primaryName, nconst
    """),
    3: ("Фільми тривалістю понад 120 хвилин", """
        SELECT b.tconst, COALESCE(o.title, b.originalTitle) AS title,
               CAST(b.runtimeMinutes AS INT) AS runtimeMinutes
        FROM basics b LEFT JOIN original_titles o ON b.tconst = o.titleId
        WHERE b.titleType = 'movie' AND CAST(b.runtimeMinutes AS INT) > 120
        ORDER BY runtimeMinutes DESC, b.tconst
    """),
    4: ("Актори, назви та персонажі", """
        SELECT DISTINCT p.tconst, COALESCE(o.title, p.tconst) AS title,
               p.nconst, n.primaryName, p.characters
        FROM principals p
        JOIN names n ON p.nconst = n.nconst
        LEFT JOIN original_titles o ON p.tconst = o.titleId
        WHERE p.category IN ('actor', 'actress')
    """),
    5: ("Топ-100 регіонів за кількістю adult-назв", """
        SELECT a.region, COUNT(DISTINCT b.tconst) AS titleCount
        FROM basics b JOIN akas a ON b.tconst = a.titleId
        WHERE b.isAdult = '1' AND b.titleType IN ('movie', 'tvSeries', 'tvMiniSeries')
          AND a.region IS NOT NULL AND a.region <> ''
        GROUP BY a.region
        ORDER BY titleCount DESC, a.region
        LIMIT 100
    """),
    6: ("Топ-50 серіалів за кількістю епізодів", """
        WITH counts AS (
            SELECT parentTconst, COUNT(DISTINCT tconst) AS episodeCount
            FROM episodes WHERE parentTconst IS NOT NULL
            GROUP BY parentTconst
        )
        SELECT c.parentTconst AS tconst, COALESCE(o.title, c.parentTconst) AS title,
               c.episodeCount
        FROM counts c LEFT JOIN original_titles o ON c.parentTconst = o.titleId
        ORDER BY c.episodeCount DESC, c.parentTconst
        LIMIT 50
    """),
    7: ("Топ-10 назв за десятиліттями", """
        WITH ranked AS (
            SELECT b.tconst, b.primaryTitle AS title,
                   CAST(FLOOR(CAST(b.startYear AS INT) / 10) * 10 AS INT) AS decade,
                   CAST(r.averageRating AS DOUBLE) AS averageRating,
                   CAST(r.numVotes AS BIGINT) AS numVotes
            FROM basics b JOIN ratings r ON b.tconst = r.tconst
            WHERE b.titleType IN ('movie', 'tvSeries', 'tvMiniSeries', 'tvMovie')
              AND CAST(b.startYear AS INT) IS NOT NULL
              AND CAST(r.averageRating AS DOUBLE) IS NOT NULL
        ), numbered AS (
            SELECT *, ROW_NUMBER() OVER (
                PARTITION BY decade ORDER BY averageRating DESC, numVotes DESC, tconst
            ) AS position
            FROM ranked
        )
        SELECT decade, position, tconst, title, averageRating, numVotes
        FROM numbered WHERE position <= 10
        ORDER BY decade, position
    """),
    8: ("Топ-10 назв за жанрами", """
        WITH expanded AS (
            SELECT b.tconst, b.primaryTitle AS title,
                   EXPLODE(SPLIT(b.genres, ',')) AS genre,
                   CAST(r.averageRating AS DOUBLE) AS averageRating,
                   CAST(r.numVotes AS BIGINT) AS numVotes
            FROM basics b JOIN ratings r ON b.tconst = r.tconst
            WHERE b.titleType IN ('movie', 'tvSeries', 'tvMiniSeries', 'tvMovie')
              AND b.genres IS NOT NULL AND CAST(r.averageRating AS DOUBLE) IS NOT NULL
        ), numbered AS (
            SELECT *, ROW_NUMBER() OVER (
                PARTITION BY genre ORDER BY averageRating DESC, numVotes DESC, tconst
            ) AS position
            FROM expanded WHERE genre <> ''
        )
        SELECT genre, position, tconst, title, averageRating, numVotes
        FROM numbered WHERE position <= 10
        ORDER BY genre, position
    """),
}
