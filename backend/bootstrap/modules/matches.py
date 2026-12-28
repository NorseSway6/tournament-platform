from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from apps.audit.application.public import CorrectionWriter
from apps.discipline.application.public import DisciplineService
from apps.discipline.domain.dismissals import SecondCautionPolicy
from apps.matches.application.access import MatchAccess
from apps.matches.application.public import MatchesOperations
from apps.matches.application.use_cases.append_event import AppendMatchEvent
from apps.matches.application.use_cases.correct_event import CorrectMatchEvent
from apps.matches.application.use_cases.lifecycle import MatchLifecycle
from apps.matches.domain.corrections import ProtocolCorrectionPolicy
from apps.matches.domain.event_validation import MatchEventValidator
from apps.matches.domain.scoring import score_events
from apps.matches.infrastructure.db.queries.access import match_permissions
from apps.matches.infrastructure.db.repository.protocol import DjangoProtocolRepository
from apps.matches.infrastructure.db.repository.state import DjangoMatchStateRepository
from apps.matches.infrastructure.operations import DjangoMatchesOperations
from apps.registrations.infrastructure.db.queries.entries import event_player_eligibility

protocol_repository = DjangoProtocolRepository(
    event_player_eligibility, DisciplineService(SecondCautionPolicy())
)

append_match_event_use_case = AppendMatchEvent(
    protocol_repository, transaction.atomic, timezone.now, MatchEventValidator(), score_events
)


def build_matches_operations(writer: CorrectionWriter) -> MatchesOperations:
    return DjangoMatchesOperations(
        append_match_event_use_case,
        CorrectMatchEvent(
            protocol_repository,
            writer,
            ProtocolCorrectionPolicy(),
            MatchEventValidator(),
            transaction.atomic,
            timezone.now,
            score_events,
        ),
        MatchLifecycle(DjangoMatchStateRepository(), transaction.atomic, timezone.now, uuid4),
    )


match_access = MatchAccess(match_permissions)
