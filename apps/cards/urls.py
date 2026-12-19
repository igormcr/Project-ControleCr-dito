from django.urls import path

from . import views

app_name = "cards"

urlpatterns = [
    # Cartões
    path("cards/", views.CardListView.as_view(), name="card_list"),
    path("cards/new/", views.CardCreateView.as_view(), name="card_create"),
    path("cards/<int:pk>/edit/", views.CardUpdateView.as_view(), name="card_update"),
    path("cards/<int:pk>/delete/", views.CardDeleteView.as_view(), name="card_delete"),
    # Compras
    path("purchases/", views.PurchaseListView.as_view(), name="purchase_list"),
    path("purchases/new/", views.PurchaseCreateView.as_view(), name="purchase_create"),
    path("purchases/<int:pk>/", views.PurchaseDetailView.as_view(), name="purchase_detail"),
    path("purchases/<int:pk>/edit/", views.PurchaseUpdateView.as_view(), name="purchase_update"),
    path("purchases/<int:pk>/delete/", views.PurchaseDeleteView.as_view(), name="purchase_delete"),
]
