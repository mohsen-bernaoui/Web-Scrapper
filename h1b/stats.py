"""Numbers for one query, worked out by the database."""
from django.db import connection

FROM = "h1b_filing f JOIN h1b_query_filings qf ON qf.filing_id = f.id WHERE qf.query_id = %s"


def _rows(sql, params):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]


def summary(query):
    return _rows(
        f"""SELECT count(*) AS filings,
                   percentile_cont(0.25) WITHIN GROUP (ORDER BY f.salary::FLOAT) AS p25,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY f.salary::FLOAT) AS median,
                   percentile_cont(0.75) WITHIN GROUP (ORDER BY f.salary::FLOAT) AS p75,
                   percentile_cont(0.9) WITHIN GROUP (ORDER BY f.salary::FLOAT) AS p90
            FROM {FROM}""", [query.pk])[0]


def distribution(query, width=20_000, top=300_000):
    """Filings per salary band; everything from `top` upward is one band."""
    rows = _rows(
        f"""SELECT least(floor(f.salary / %s)::INT * %s, %s) AS floor, count(*) AS filings
            FROM {FROM} GROUP BY 1 ORDER BY 1""", [width, width, top, query.pk])
    if not rows:
        return []
    counts = {r["floor"]: r["filings"] for r in rows}
    bands = range(int(min(counts)), int(max(counts)) + 1, width)
    tallest = max(counts.values())
    return [{"floor": b, "filings": counts.get(b, 0), "open": b >= top,
             "height": round(100 * counts.get(b, 0) / tallest)} for b in bands]


def top(query, column, limit=10):
    assert column in ("employer", "city")  # never from user input
    label = "f.employer" if column == "employer" else "concat(f.city, ', ', f.state)"
    return _rows(
        f"""SELECT {label} AS label, count(*) AS filings,
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY f.salary::FLOAT) AS median
            FROM {FROM} GROUP BY 1 ORDER BY filings DESC, median DESC LIMIT %s""", [query.pk, limit])


def percentile_of(query, offer):
    row = _rows(f"SELECT count(*) AS total, count(*) FILTER (WHERE f.salary <= %s) AS below FROM {FROM}",
                [offer, query.pk])[0]
    return round(100 * row["below"] / row["total"]) if row["total"] else None
