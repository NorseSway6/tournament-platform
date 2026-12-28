from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from apps.common.errors import DomainValidationError, ForbiddenError, NotFoundError
from apps.registrations.application.read_dto import RosterView
from apps.registrations.domain.entities import RegistrationWindow, RosterPolicy, TournamentEntry
from apps.registrations.domain.policies import validate_roster_uniqueness
from apps.teams.application.player_registry import PlayerRegistry


@dataclass(frozen=True)
class EntryRecord:
    id: int
    status: str
    captain_id: int
    tournament_id: int
    window: RegistrationWindow


@dataclass(frozen=True)
class EntryTeam:
    id: int
    name: str
    city: str


@dataclass(frozen=True)
class CreatedEntry:
    id: int
    tournament_id: int
    team: EntryTeam
    status: str


class EntryRepository(Protocol):
    def window(self, tournament_id: int) -> RegistrationWindow | None: ...
    def team_captain(self, team_id: int) -> int | None: ...
    def create(self, tournament_id: int, team_id: int) -> CreatedEntry: ...
    def entry(self, entry_id: int, *, lock: bool = False) -> EntryRecord | None: ...
    def roster(self, entry_id: int, *, player_ids: list[int] | None = None) -> RosterView: ...
    def existing_members(self, entry_id: int, player_ids: list[int]) -> set[int]: ...
    def has_other_active_entries(self, entry: EntryRecord, player_ids: list[int]) -> bool: ...
    def deactivate_roster(self, entry_id: int) -> None: ...
    def upsert_player(self, entry_id: int, player_id: int, number: int) -> None: ...


class EntryUseCases:
    def __init__(
        self,
        repository: EntryRepository,
        players: PlayerRegistry,
        policy: RosterPolicy,
        atomic: Callable[[], AbstractContextManager],
        clock: Callable[[], datetime],
    ):
        self.repository = repository
        self.players = players
        self.policy = policy
        self.atomic = atomic
        self.clock = clock

    def create(self, captain_id: int, tournament_id: int, team_id: int) -> CreatedEntry:
        window = self.repository.window(tournament_id)
        if window is None:
            raise NotFoundError("Tournament not found")
        window.require_open(self.clock())
        owner = self.repository.team_captain(team_id)
        if owner is None:
            raise NotFoundError("Team not found")
        if owner != captain_id:
            raise ForbiddenError("The authenticated captain does not own this team")
        with self.atomic():
            return self.repository.create(tournament_id, team_id)

    def _owned(self, captain_id: int, entry_id: int, *, lock: bool = False) -> EntryRecord:
        entry = self.repository.entry(entry_id, lock=lock)
        if entry is None:
            raise NotFoundError("Entry not found")
        if entry.captain_id != captain_id:
            raise ForbiddenError("The authenticated captain does not own this entry")
        return entry

    def get_roster(self, captain_id: int, entry_id: int) -> RosterView:
        self._owned(captain_id, entry_id)
        return self.repository.roster(entry_id)

    def update_roster(self, captain_id: int, entry_id: int, players: list[dict]) -> RosterView:
        with self.atomic():
            entry = self._owned(captain_id, entry_id, lock=True)
            TournamentEntry(entry.id, entry.status).require_roster_editable(
                entry.window, self.clock()
            )
            player_ids = validate_roster_uniqueness(players)
            owners = self.players.owners(player_ids)
            if len(owners) != len(player_ids):
                raise DomainValidationError("One or more player_id values do not exist")
            unowned = [
                player.id
                for player in owners.values()
                if player.user_id is None and player.created_by_id is None
            ]
            existing = self.repository.existing_members(entry_id, unowned)
            for player_id in player_ids:
                player = owners[player_id]
                self.policy.require_player_owner(
                    captain_id, player.user_id, player.created_by_id, player_id in existing
                )
            self.policy.require_available(
                self.repository.has_other_active_entries(entry, player_ids)
            )
            for item in players:
                if item.get("player_id") is None and not (
                    (item.get("first_name") or "").strip() and (item.get("last_name") or "").strip()
                ):
                    raise DomainValidationError("New players require first_name and last_name")
            self.repository.deactivate_roster(entry_id)
            updated_ids = []
            for item in players:
                player_id = item.get("player_id")
                if player_id is None:
                    player_id = self.players.create(captain_id, item)
                self.repository.upsert_player(entry_id, player_id, item["number"])
                updated_ids.append(player_id)
            return self.repository.roster(entry_id, player_ids=updated_ids)
