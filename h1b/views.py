import csv

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from . import stats
from .fetcher import FetchFailed, fetch
from .forms import FetchForm
from .models import Query


def home(request):
    form = FetchForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            query, new, contacted = fetch(form.cleaned_data["job"], form.cleaned_data["year"])
        except FetchFailed as failed:
            messages.error(request, f"Could not fetch: {failed}")
            return redirect("home")
        messages.success(request, f"{new} new filings." if contacted else
                         "Already fetched in the last 24 hours, so the site was not asked again.")
        return redirect("query", query.pk)
    queries = Query.objects.annotate(total=Count("filings"))
    return render(request, "h1b/home.html", {"form": form, "queries": queries})


def _filings(request, query):
    filings = query.filings.order_by("-salary", "employer")
    employer = request.GET.get("employer", "").replace("\x00", "").strip()[:100]
    if employer:
        filings = filings.filter(employer__icontains=employer)
    state = request.GET.get("state", "").replace("\x00", "").strip().upper()[:2]
    if state:
        filings = filings.filter(state=state)
    return filings


def _offer(request):
    raw = request.GET.get("offer", "").replace(",", "").strip()
    return int(raw) if raw.isdecimal() and len(raw) < 10 else None


@require_GET
def query_detail(request, pk):
    query = get_object_or_404(Query, pk=pk)
    offer = _offer(request)
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "h1b/query.html", {
        "query": query,
        "summary": stats.summary(query),
        "bands": stats.distribution(query),
        "employers": stats.top(query, "employer"),
        "cities": stats.top(query, "city"),
        "offer": offer,
        "percentile": stats.percentile_of(query, offer) if offer is not None else None,
        "page": Paginator(_filings(request, query), 25).get_page(request.GET.get("page")),
        "states": query.filings.exclude(state="").values_list("state", flat=True).distinct().order_by("state"),
        "params": params.urlencode(),
    })


@require_GET
def compare(request):
    queries = Query.objects.filter(fetched_at__isnull=False)
    chosen = []
    for name in ("a", "b"):
        value = request.GET.get(name, "")
        query = queries.filter(pk=value).first() if value.isdecimal() else None
        chosen.append(query)
    columns = [{"query": q, "summary": stats.summary(q)} for q in chosen] if all(chosen) else None
    difference = None
    if columns and columns[0]["summary"]["median"] and columns[1]["summary"]["median"]:
        first, second = (c["summary"]["median"] for c in columns)
        difference = {"percent": round(abs(second - first) / first * 100), "higher": second >= first}
    return render(request, "h1b/compare.html", {
        "queries": queries, "chosen": chosen, "columns": columns, "difference": difference,
    })


@require_GET
def export(request, pk):
    query = get_object_or_404(Query, pk=pk)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="filings-{query.pk}.csv"'
    writer = csv.writer(response)
    writer.writerow(["Employer", "Job title", "Salary", "City", "State", "Submitted", "Start"])
    for f in _filings(request, query).iterator():
        cells = [f.employer, f.job_title, f.salary, f.city, f.state, f.submitted, f.start]
        # A spreadsheet would run a cell that starts like a formula.
        writer.writerow([f"'{c}" if isinstance(c, str) and c[:1] in "=+-@" else c for c in cells])
    return response
