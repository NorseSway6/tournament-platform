import pytest

from apps.audit.infrastructure.db.repository.corrections import DjangoCorrectionWriter


@pytest.mark.parametrize("replace", [False, True])
def test_writer_preserves_audit_links_and_actor(correction_record, mocker, replace):
    record = correction_record(replace=replace)
    create = mocker.patch(
        "apps.audit.infrastructure.db.repository.corrections.ProtocolCorrectionAudit.objects.create"
    )

    DjangoCorrectionWriter().record(record)

    create.assert_called_once_with(
        match_id=record.match_id,
        target_event_id=record.target_event_id,
        void_event_id=record.void_event_id,
        replacement_event_id=record.replacement_event_id,
        organization_id=record.organization_id,
        actor_reference=f"user:{record.actor_user_id}",
        reason=record.reason,
    )
