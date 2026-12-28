from apps.common.errors import (
    NotFoundError,
)
from apps.matches.infrastructure.db.models import (
    Match,
)


def _owned_match(match_id: int, *, lock: bool = False) -> Match:
    """Загружает матч по идентификатору; определение области действия запроса отложено до прохождения аутентификации."""
    queryset = Match.objects.select_related("tournament", "stage", "round", "venue")
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    match = queryset.filter(pk=match_id).first()
    if match is None:
        raise NotFoundError("Match not found")
    return match
