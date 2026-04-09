from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('buscar/', views.buscar_medicamentos, name='buscar'),
    path('medicamento/<str:mp_id>/', views.detalle_medicamento, name='detalle_medicamento'),
    path('api/buscar/', views.api_busqueda, name='api_busqueda'),
    path('api/sustancias/', views.api_autocomplete_sustancias, name='api_sustancias'),
    path('api/organizaciones/', views.api_autocomplete_organizaciones, name='api_organizaciones'),
]