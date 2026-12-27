from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("queries/<int:pk>/", views.query_detail, name="query"),
    path("queries/<int:pk>/export.csv", views.export, name="export"),
    path("compare/", views.compare, name="compare"),
]
