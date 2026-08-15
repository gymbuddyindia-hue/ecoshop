from rest_framework.routers import DefaultRouter

from .views import ApprovalRequestViewSet

app_name = "approvals"

router = DefaultRouter()
router.register("", ApprovalRequestViewSet, basename="approvalrequest")

urlpatterns = router.urls
