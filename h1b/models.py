from django.db import models


class Filing(models.Model):
    """One salary an employer declared for a visa application."""

    case_number = models.CharField(max_length=64, unique=True)
    employer = models.CharField(max_length=200, db_index=True)
    job_title = models.CharField(max_length=200)
    salary = models.PositiveIntegerField()
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=2, blank=True)
    submitted = models.DateField(null=True)
    start = models.DateField(null=True)


class Query(models.Model):
    """A job title and year that has been fetched."""

    job = models.CharField(max_length=60)
    year = models.PositiveSmallIntegerField()
    fetched_at = models.DateTimeField(null=True)
    error = models.CharField(max_length=200, blank=True)
    filings = models.ManyToManyField(Filing, related_name="queries")

    class Meta:
        ordering = ["job", "-year"]
        constraints = [models.UniqueConstraint(fields=["job", "year"], name="one_query_per_job_and_year")]

    def __str__(self):
        return f"{self.job} ({self.year})"
