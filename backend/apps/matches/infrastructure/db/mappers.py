from apps.matches.domain.entities import Match, MatchLease, MatchResult
from apps.matches.infrastructure.db.models import Match as MatchRow


def match_to_domain(row: MatchRow) -> Match:
    return Match(
        id=row.id,
        status=row.status,
        home_entry_id=row.home_entry_id,
        away_entry_id=row.away_entry_id,
        result=MatchResult(row.home_score, row.away_score, row.result_type),
        lease=MatchLease(row.lease_token, row.lease_judge_id, row.lease_expires_at),
        started_at=row.started_at,
        finished_at=row.finished_at,
        confirmed_at=row.confirmed_at,
    )


def save_match_state(row: MatchRow, match: Match) -> None:
    values = {
        "status": match.status,
        "home_score": match.result.home_score,
        "away_score": match.result.away_score,
        "result_type": match.result.type,
        "lease_token": match.lease.token,
        "lease_judge_id": match.lease.judge_id,
        "lease_expires_at": match.lease.expires_at,
        "started_at": match.started_at,
        "finished_at": match.finished_at,
        "confirmed_at": match.confirmed_at,
    }
    fields = []
    for name, value in values.items():
        if getattr(row, name) != value:
            setattr(row, name, value)
            fields.append(name)
    if fields:
        row.save(update_fields=fields)
