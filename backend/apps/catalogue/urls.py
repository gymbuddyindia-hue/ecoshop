from rest_framework.routers import DefaultRouter

from .views import CatalogueItemViewSet, SectionViewSet, UnitViewSet

app_name = "catalogue"

router = DefaultRouter()
router.register("sections", SectionViewSet, basename="section")
router.register("units", UnitViewSet, basename="unit")
router.register("items", CatalogueItemViewSet, basename="catalogueitem")

urlpatterns = router.urls
