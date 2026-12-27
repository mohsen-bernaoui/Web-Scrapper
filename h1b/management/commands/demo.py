import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from h1b.models import Filing, Query

EMPLOYERS = ["Harbor Analytics", "Cedar Systems", "Northwind Data", "Juniper Health", "Atlas Robotics",
             "Meridian Bank", "Quartz Labs", "Bluefin Software", "Summit Retail", "Orchard Media"]
PLACES = [("San Francisco", "CA", 35), ("Seattle", "WA", 25), ("New York", "NY", 30),
          ("Austin", "TX", 5), ("Chicago", "IL", 0), ("Boston", "MA", 12)]
TITLES = {"data scientist": 130, "software engineer": 142}


class Command(BaseCommand):
    help = "Load invented filings so the app can be tried without contacting any site."

    def handle(self, **options):
        if Query.objects.exists():
            return
        random.seed(7)
        for job, base in TITLES.items():
            query = Query.objects.create(job=f"{job} (sample)", year=2025, fetched_at=timezone.now())
            filings = []
            for number in range(420):
                city, state, extra = random.choice(PLACES)
                pay = max(62, random.gauss(base + extra, 28))
                submitted = date(2025, 1, 6) + timedelta(days=random.randrange(340))
                filings.append(Filing(
                    case_number=f"SAMPLE-{job[:2]}-{number}", employer=random.choice(EMPLOYERS),
                    job_title=job.upper(), salary=round(pay) * 1000, city=city.upper(), state=state,
                    submitted=submitted, start=submitted + timedelta(days=120)))
            Filing.objects.bulk_create(filings)
            query.filings.set(filings)
