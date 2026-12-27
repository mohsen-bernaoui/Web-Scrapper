"""Fetches one job title and year, politely: cached, one request at a time, honest user agent."""
import time
from datetime import timedelta

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Filing, Query
from .parser import LayoutChanged, parse

USER_AGENT = "h1b-salary-explorer/1.0"
FRESH_FOR = timedelta(hours=24)
SECONDS_BETWEEN_REQUESTS = 5
MAX_BYTES = 20 * 1024 * 1024
_last_request = 0.0


class FetchFailed(Exception):
    pass


def _download(job, year):
    global _last_request
    wait = _last_request + SECONDS_BETWEEN_REQUESTS - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_request = time.monotonic()
    response = requests.get(settings.H1B_URL, params={"em": "", "job": job, "city": "", "year": year},
                            headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    if len(response.content) > MAX_BYTES:
        raise FetchFailed("The answer was too large. Use a narrower job title.")
    return response.text


def normalise(job):
    return " ".join(job.lower().split())


def fetch(job, year, force=False):
    """Returns (query, new filings, whether the site was contacted)."""
    query, _ = Query.objects.get_or_create(job=normalise(job), year=year)
    if not force and query.fetched_at and timezone.now() - query.fetched_at < FRESH_FOR:
        return query, 0, False
    try:
        rows = parse(_download(query.job, year))
    except (requests.RequestException, LayoutChanged, FetchFailed) as error:
        query.error = str(error)[:200]
        query.save(update_fields=["error"])
        raise FetchFailed(query.error) from None

    unique = {row.case_number: row for row in rows}
    with transaction.atomic():
        known = set(Filing.objects.filter(case_number__in=unique).values_list("case_number", flat=True))
        Filing.objects.bulk_create(
            [Filing(**vars(row)) for case, row in unique.items() if case not in known],
            batch_size=500, ignore_conflicts=True,
        )
        query.filings.set(Filing.objects.filter(case_number__in=unique))
        query.fetched_at, query.error = timezone.now(), ""
        query.save(update_fields=["fetched_at", "error"])
    return query, len(unique) - len(known), True
