# molgen/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),        # home page
    path('generate/', views.generate, name='generate'),  # AJAX endpoint
]
