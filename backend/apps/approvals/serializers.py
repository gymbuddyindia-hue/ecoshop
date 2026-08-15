"""How an approval request is shown to the dashboard."""

from __future__ import annotations

from rest_framework import serializers

from .models import ApprovalRequest


class ApprovalRequestSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    requested_by_name = serializers.SerializerMethodField()
    decided_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalRequest
        fields = [
            "id",
            "action",
            "action_display",
            "target_id",
            "target_label",
            "summary",
            "reason",
            "payload",
            "requested_by",
            "requested_by_name",
            "requested_at",
            "status",
            "status_display",
            "decided_by",
            "decided_by_name",
            "decided_at",
            "decision_note",
            "apply_error",
        ]
        read_only_fields = fields

    @staticmethod
    def _who(user) -> str:
        if user is None:
            return ""
        return user.name or user.phone

    def get_requested_by_name(self, obj: ApprovalRequest) -> str:
        return self._who(obj.requested_by)

    def get_decided_by_name(self, obj: ApprovalRequest) -> str:
        return self._who(obj.decided_by)


class DecisionSerializer(serializers.Serializer):
    """The Primary Controller's note when allowing or refusing a request."""

    note = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )
