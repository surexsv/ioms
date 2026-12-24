from django.urls import path

from ofc_network import views

urlpatterns = [
    path('', views.ofc_dashboard, name='ofc_dashboard'),
    path('enclosures/', views.enclosure_list, name='ofc_enclosure_list'),
    path('enclosures/add/', views.enclosure_create, name='ofc_enclosure_create'),
    path('enclosures/<int:pk>/', views.enclosure_detail, name='ofc_enclosure_detail'),
    path('enclosures/<int:pk>/edit/', views.enclosure_edit, name='ofc_enclosure_edit'),
    path('poles/', views.pole_list, name='ofc_pole_list'),
    path('poles/add/', views.pole_create, name='ofc_pole_create'),
    path('cables/', views.cable_list, name='ofc_cable_list'),
    path('cables/add/', views.cable_create, name='ofc_cable_create'),
]
