def judge_matches(user_id: int, is_admin: bool) -> list[dict]:
    from apps.matches.infrastructure.db.repository.protocol import judge_match_ids
    from apps.matches.models import Match

    assigned_match_ids = Match.objects.filter(
        official_assignments__official_id=user_id
    ).values_list("pk", flat=True)
    match_ids = set(assigned_match_ids) | set(judge_match_ids(user_id))
    matches_queryset = Match.objects.filter(pk__in=match_ids)
    if is_admin:
        matches_queryset = Match.objects.all()
    matches = [
        {
            "id": match.id,
            "tournament_id": match.tournament_id,
            "tournament_name": match.tournament.name,
            "status": match.status,
            "scheduled_at": match.scheduled_at,
        }
        for match in matches_queryset.select_related("tournament").order_by("scheduled_at", "id")
    ]

    return matches
