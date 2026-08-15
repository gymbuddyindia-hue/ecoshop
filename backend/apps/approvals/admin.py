from django.contrib import admin

from .models import ApprovalRequest


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "action", "target_label", "status", "requested_by", "requested_at")
    list_filter = ("status", "action")
    search_fields = ("target_label", "summary", "reason")
    # Read-only in the admin: allowing or refusing goes through the dashboard,
    # where the change is carried out with the decision.
    readonly_fields = [f.name for f in ApprovalRequest._meta.fields]

    def has_add_permission(self, request) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
