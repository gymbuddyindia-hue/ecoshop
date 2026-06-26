from django.urls import path

from .views import CustomerSignupView, MeView

app_name = "accounts"

urlpatterns = [
    path("signup/", CustomerSignupView.as_view(), name="signup"),
    path("me/", MeView.as_view(), name="me"),
]
