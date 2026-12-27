"""Reads the results table. No network and no database here."""
import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup, SoupStrainer


@dataclass(frozen=True)
class Row:
    case_number: str
    employer: str
    job_title: str
    salary: int
    city: str
    state: str
    submitted: date | None
    start: date | None


class LayoutChanged(Exception):
    pass


def _day(text):
    try:
        return datetime.strptime(text, "%m/%d/%Y").date()
    except ValueError:
        return None


def parse(html):
    table = BeautifulSoup(html.replace("\x00", ""), "html.parser", parse_only=SoupStrainer("table", id="myTable")).find("table")
    if table is None or table.find("tbody") is None:
        raise LayoutChanged("The page has no results table. The site may have changed.")
    rows = []
    for tr in table.find("tbody").find_all("tr"):
        cells = tr.find_all("td")
        if len(cells) < 6:
            continue
        employer, title, pay, place, submitted, start = (c.get_text(" ", strip=True) for c in cells[:6])
        digits = pay.replace(",", "").split(".")[0]
        # Hourly figures and typing mistakes would distort yearly statistics.
        if not digits.isdecimal() or not 10_000 <= int(digits) <= 5_000_000:
            continue
        city, _, state = place.rpartition(",")
        link = cells[2].find("a", href=True)
        case = parse_qs(urlparse(link["href"]).query).get("id", [""])[0] if link else ""
        if not case:
            case = hashlib.sha256("|".join((employer, title, pay, place, submitted)).encode()).hexdigest()
        rows.append(Row(
            case[:64], employer[:200], title[:200], int(digits),
            (city or place).strip()[:100], state.strip()[:2], _day(submitted), _day(start),
        ))
    return rows
