from apps.common.errors import NotFoundError
from apps.matches.application.dto import OrganizerMatchView
from apps.matches.domain.entities import Match
from apps.matches.infrastructure.db.mappers import match_to_domain, save_match_state
from apps.matches.infrastructure.db.models import Match as MatchRow
from apps.matches.infrastructure.db.projections.read import organizer_match_view


class DjangoMatchStateRepository:
    def lock(self, match_id: int) -> Match:
        row = MatchRow.objects.select_for_update().filter(pk=match_id).first()
        if row is None:
            raise NotFoundError("Match not found")
        return match_to_domain(row)

    def save(self, match: Match) -> OrganizerMatchView:
        row = MatchRow.objects.get(pk=match.id)
        save_match_state(row, match)
        return organizer_match_view(row)
