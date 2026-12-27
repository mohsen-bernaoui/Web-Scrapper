from datetime import date, timedelta
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from h1b import stats
from h1b.fetcher import FetchFailed, fetch
from h1b.models import Filing, Query
from h1b.parser import LayoutChanged, parse

from .pages import page, row

THREE = page(row("A-1", "ALPHA", "100,000"), row("A-2", "BETA", "120,000", "SEATTLE, WA"), row("A-3", "ALPHA", "200,000"))


class ParserTests(SimpleTestCase):
    def test_reads_each_cell(self):
        [filing] = parse(page(row("I-200-1", "ALPHA INC", "95,500", "NEW YORK, NY")))
        self.assertEqual((filing.case_number, filing.employer, filing.salary), ("I-200-1", "ALPHA INC", 95500))
        self.assertEqual((filing.city, filing.state, filing.submitted), ("NEW YORK", "NY", date(2024, 5, 31)))

    def test_hourly_figures_and_nonsense_are_left_out(self):
        rows = parse(page(row("1", "A", "45"), row("2", "B", "n/a"), row("3", "C", "999,000,000"), row("4", "D", "70,000")))
        self.assertEqual([r.employer for r in rows], ["D"])

    def test_a_page_without_the_table_is_reported_not_read_as_empty(self):
        with self.assertRaises(LayoutChanged):
            parse("<html><body>Access denied</body></html>")


class Response:
    def __init__(self, text):
        self.text, self.content = text, text.encode()

    def raise_for_status(self):
        pass


@patch("h1b.fetcher.SECONDS_BETWEEN_REQUESTS", 0)
class FetchTests(TestCase):
    def test_fetching_again_never_duplicates_and_respects_the_cache(self):
        with patch("h1b.fetcher.requests.get", return_value=Response(THREE)) as get:
            query, new, contacted = fetch("  Data   Scientist ", 2024)
            self.assertEqual((query.job, new, contacted), ("data scientist", 3, True))
            self.assertEqual(fetch("data scientist", 2024)[2], False)
            self.assertEqual(fetch("data scientist", 2024, force=True)[1], 0)
            self.assertEqual(get.call_count, 2)
        self.assertEqual(Filing.objects.count(), 3)
        self.assertNotIn("@", get.call_args.kwargs["headers"]["User-Agent"])

    def test_a_cached_query_is_asked_again_after_a_day(self):
        with patch("h1b.fetcher.requests.get", return_value=Response(THREE)) as get:
            query = fetch("data scientist", 2024)[0]
            Query.objects.filter(pk=query.pk).update(fetched_at=timezone.now() - timedelta(days=2))
            fetch("data scientist", 2024)
        self.assertEqual(get.call_count, 2)

    def test_one_filing_can_belong_to_two_titles(self):
        with patch("h1b.fetcher.requests.get", return_value=Response(THREE)):
            fetch("data scientist", 2024)
            query, new, _ = fetch("scientist", 2024)
        self.assertEqual((new, query.filings.count(), Filing.objects.count()), (0, 3, 3))

    def test_a_failure_is_recorded_and_keeps_earlier_results(self):
        with patch("h1b.fetcher.requests.get", return_value=Response(THREE)):
            fetch("data scientist", 2024)
        with patch("h1b.fetcher.requests.get", side_effect=requests.ConnectionError("down")):
            with self.assertRaises(FetchFailed):
                fetch("data scientist", 2024, force=True)
        query = Query.objects.get()
        self.assertEqual((query.error, query.filings.count()), ("down", 3))

    def test_statistics(self):
        with patch("h1b.fetcher.requests.get", return_value=Response(THREE)):
            query = fetch("data scientist", 2024)[0]
        summary = stats.summary(query)
        self.assertEqual((summary["filings"], summary["median"], summary["p25"]), (3, 120000, 110000))
        self.assertEqual(stats.percentile_of(query, 120000), 67)
        self.assertEqual(stats.top(query, "employer")[0]["label"], "ALPHA")
        self.assertEqual([(b["floor"], b["filings"]) for b in stats.distribution(query) if b["filings"]],
                         [(100000, 1), (120000, 1), (200000, 1)])


@patch("h1b.fetcher.SECONDS_BETWEEN_REQUESTS", 0)
class PageTests(TestCase):
    def fetched(self, job="data scientist", html=THREE):
        with patch("h1b.fetcher.requests.get", return_value=Response(html)):
            return self.client.post("/", {"job": job, "year": 2024}, follow=True)

    def test_fetching_from_the_page_shows_the_numbers(self):
        response = self.fetched()
        self.assertContains(response, "3 new filings")
        self.assertContains(response, "$120,000")
        url = response.redirect_chain[-1][0]
        self.assertContains(self.client.get(url, {"offer": "150000"}), "<strong>67%</strong>")
        self.assertNotContains(self.client.get(url, {"state": "WA"}), "<td>ALPHA</td>")

    def test_a_job_title_cannot_carry_markup(self):
        with patch("h1b.fetcher.requests.get") as get:
            response = self.client.post("/", {"job": "<script>", "year": 2024})
        self.assertContains(response, "Use 3 to 60")
        get.assert_not_called()

    def test_compare_and_export(self):
        self.fetched()
        self.fetched("analyst", page(row("B-1", '=CMD("x")', "60,000")))
        first, second = Query.objects.get(job="data scientist"), Query.objects.get(job="analyst")
        self.assertContains(self.client.get("/compare/", {"a": first.pk, "b": second.pk}), "50% lower")
        self.assertIn("'=CMD", self.client.get(f"/queries/{second.pk}/export.csv").content.decode())
        self.assertEqual(self.client.get("/compare/", {"a": "x", "b": ""}).status_code, 200)


class HostileRequestTests(TestCase):
    def test_odd_query_strings_are_not_server_errors(self):
        query = Query.objects.create(job="data scientist", year=2025)
        query.filings.create(case_number="A-1", employer="ALPHA", job_title="Dev",
                              salary=100000, city="SEATTLE", state="WA")
        base = f"/queries/{query.pk}/"
        for url in (
            base + "?employer=%00", base + "?state=%00", base + "?offer=%C2%B2", base + "?page=%C2%B2",
            base + "?offer=" + "9" * 400, base + "export.csv?employer=a%00b",
            "/compare/?a=%C2%B2&b=%00", f"/compare/?a={query.pk}&b=99999999999999999999",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_a_salary_cell_with_odd_digits_is_skipped(self):
        self.assertEqual(len(parse(page(row("A-1", "ALPHA", "100,000"), row("A-2", "BETA", "²²²²²")))), 1)


class FormErrorTests(TestCase):
    def test_a_refused_field_is_tied_to_its_message(self):
        page = self.client.post("/", {"job": "", "year": "2025"}).content.decode()
        self.assertIn('aria-describedby="id_job_error"', page)
        self.assertIn('id="id_job_error"', page)
        self.assertIn("autofocus", page)
