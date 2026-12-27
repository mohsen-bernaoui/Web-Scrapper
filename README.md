# H-1B salary explorer

[![CI](https://github.com/mohsen-bernaoui/Web-Scrapper/actions/workflows/ci.yml/badge.svg)](https://github.com/mohsen-bernaoui/Web-Scrapper/actions/workflows/ci.yml)

**What do US employers declare they pay?** Fetch a job title and year, see the range, who files most,
where, and where your offer sits. Django 6, CockroachDB, Bootstrap 5, BeautifulSoup.

The figures are base salaries from US visa (H-1B) applications, public data of the Department of Labor,
as published at [h1bdata.info](https://h1bdata.info).

![Salary statistics](docs/salaries.png)

## Features

- **Fetch** a title and year from the page or the command line.
- **Median, quarters and top tenth**, a distribution chart, top employers and cities.
- **Check an offer** against the filings.
- **Compare** two job titles or two years side by side.
- **Filter** by employer and state, and **export** to CSV (formula-safe).

| Start | Compare |
| --- | --- |
| ![Start page](docs/home.png) | ![Comparison](docs/compare.png) |

The screenshots show invented sample data.

## Run it

```bash
docker compose up --build      # http://localhost:8096, with sample data
DEMO=0 docker compose up       # empty
docker compose exec web python manage.py fetch "data scientist" 2024 2025
```

## Fetching politely

- The site's `robots.txt` allows crawling (checked December 2026).
- One request at a time, at least five seconds apart, with a user agent that names the app.
- The same title and year is asked for at most once a day.
- Filings are keyed by case number, so fetching again adds only new ones.
- A failed or changed page is reported; earlier results are kept.

No third-party data is stored in this repository.

## How it is built

| File | Job |
| --- | --- |
| [`h1b/parser.py`](h1b/parser.py) | Reads the results table cell by cell; hourly figures and typos are left out |
| [`h1b/fetcher.py`](h1b/fetcher.py) | Caching, pacing and de-duplication |
| [`h1b/stats.py`](h1b/stats.py) | Percentiles and bands, computed by CockroachDB |
| [`h1b/views.py`](h1b/views.py) | Pages and CSV export |

## Test

```bash
docker compose up -d db
pip install -r requirements.txt
DB_PORT=26258 python manage.py test
```

Bootstrap 5.3.8 is included under its MIT licence.

## History

This began as one script copied per job title, passing data through text files. It is now one app.
