from apps.audit.application.public import CorrectionRecord
from apps.audit.models import ProtocolCorrectionAudit


class DjangoCorrectionWriter:
    def record(self, correction: CorrectionRecord) -> None:
        ProtocolCorrectionAudit.objects.create(
            match_id=correction.match_id,
            target_event_id=correction.target_event_id,
            void_event_id=correction.void_event_id,
            replacement_event_id=correction.replacement_event_id,
            organization_id=correction.organization_id,
            actor_reference=f"user:{correction.actor_user_id}",
            reason=correction.reason,
        )
