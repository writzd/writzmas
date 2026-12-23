from django.urls import path

from . import views

urlpatterns = [
    path("", views.game_page, name="game"),
    path("bank/", views.bank_page, name="bank"),
    path("submit/<str:token>/", views.submit_page, name="submit"),
    path("api/game/", views.api_game, name="api_game"),
    path("api/game/new/", views.api_new_game, name="api_new_game"),
    path("api/game/save/", views.api_save, name="api_save"),
    path("api/game/open/", views.api_open, name="api_open"),
    path("api/questions/<int:pk>/toggle/", views.api_toggle, name="api_toggle"),
    path("api/questions/reset-used/", views.api_reset_used, name="api_reset_used"),
    path("api/submissions/<int:pk>/<str:action>/", views.api_submission, name="api_submission"),
]
