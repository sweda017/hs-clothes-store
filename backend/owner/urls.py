from django.urls import path
from . import views
urlpatterns = [path("session/", views.session), path("<str:what>/", views.api)]
