from django.db import transaction

from apps.audit.application.public import CorrectionWriter
from apps.matches.application.public import MatchesOperations
from apps.matches.application.use_cases.append_event import AppendMatchEvent
from apps.matches.infrastructure.db.workflows.protocol import DjangoProtocolRepository
from apps.matches.infrastructure.operations import DjangoMatchesOperations

append_match_event_use_case = AppendMatchEvent(DjangoProtocolRepository(), transaction.atomic)


def build_matches_operations(writer: CorrectionWriter) -> MatchesOperations:
    return DjangoMatchesOperations(append_match_event_use_case, writer)
