from django.urls import path

from .views import ChangePasswordView, CustomerSignupView, MeView

app_name = "accounts"

urlpatterns = [
    path("signup/", CustomerSignupView.as_view(), name="signup"),
    path("me/", MeView.as_view(), name="me"),
    path("me/change-password/", ChangePasswordView.as_view(), name="change-password"),
]
