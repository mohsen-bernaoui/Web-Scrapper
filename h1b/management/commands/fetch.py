from django.core.management.base import BaseCommand

from h1b.fetcher import FetchFailed, fetch


class Command(BaseCommand):
    help = 'Fetch filings for a job title, for one or more years: fetch "data scientist" 2024 2025'

    def add_arguments(self, parser):
        parser.add_argument("job")
        parser.add_argument("years", type=int, nargs="+")
        parser.add_argument("--force", action="store_true", help="ask the site even if fetched today")

    def handle(self, job, years, force, **options):
        for year in years:
            try:
                query, new, contacted = fetch(job, year, force)
            except FetchFailed as failed:
                self.stderr.write(f"{job} {year}: {failed}")
                continue
            note = f"{new} new" if contacted else "cached"
            self.stdout.write(f"{query}: {query.filings.count()} filings ({note})")
