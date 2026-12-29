from dataclasses import fields

from apps.tournaments.application.dto import (
    CaptainSummary,
    GroupEntryView,
    OrganizationSummary,
    OrganizerEntryView,
    PublicTournament,
    StageItem,
    StageSummary,
    TeamSummary,
    TournamentRecord,
)


def tournament_record(row) -> TournamentRecord:
    return TournamentRecord(
        **{field.name: getattr(row, field.name) for field in fields(TournamentRecord)}
    )


def stage_item(row) -> StageItem:
    return StageItem(row.id, row.stage_id, row.ord, row.name)


def stage_summary(row, *, nested=False) -> StageSummary:
    return StageSummary(
        row.id,
        row.tournament_id,
        row.name,
        row.kind,
        row.ord,
        [stage_item(group) for group in row.groups.all()] if nested else [],
        [stage_item(round_) for round_ in row.rounds.all()] if nested else [],
    )


def public_tournament(row) -> PublicTournament:
    org = row.organization
    return PublicTournament(
        **{field.name: getattr(row, field.name) for field in fields(TournamentRecord)},
        organization=OrganizationSummary(org.id, org.name, org.slug, org.timezone),
        stages=[stage_summary(stage, nested=True) for stage in row.stages.all()],
    )


def group_entry(row) -> GroupEntryView:
    return GroupEntryView(row.entry_id, row.entry.team_id, row.entry.team.name, row.entry.status)


def organizer_entry(row) -> OrganizerEntryView:
    team = row.team
    captain = team.captain
    return OrganizerEntryView(
        row.id,
        row.tournament_id,
        row.team_id,
        TeamSummary(team.id, team.name, team.city),
        CaptainSummary(
            captain.id, captain.display_name or captain.get_full_name() or captain.username
        )
        if captain
        else None,
        row.submitted_at,
        row.player_count,
        row.decision_comment,
        row.status,
    )
