from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.index, name='index'),
    path('geografico/', views.analise_geografica, name='geografico'),
    path('fatores/', views.analise_fatores, name='fatores'),
    path('mapa-pb/', views.mapa_paraiba, name='mapa_pb'),
    path('operacional/', views.planejamento_operacional, name='operacional'),
    path('municipio-pb/', views.raio_x_municipio, name='municipio_pb'),
]
