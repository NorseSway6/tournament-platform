from datetime import timedelta

from django.utils import timezone

from apps.audit.models import ProtocolCorrectionAudit
from apps.identity_access.models import User
from apps.matches.models import Match, MatchEvent
from apps.organizations.models import Organization, OrganizationMember
from apps.registrations.models import EntryPlayer, MatchLineup, MatchLineupPlayer, TournamentEntry
from apps.schedule.models import MatchOfficial, Venue
from apps.teams.models import Player, Team
from apps.tournaments.models import Round, Stage, Tournament
from devtools.application.fixtures import FIRST_NAMES, LAST_NAMES, ORG_SLUG, PASSWORD, TEAMS, USERS
from devtools.application.ports import DemoData, DemoDataError


class DjangoDemoRepository:
    def exists(self) -> bool:
        return Organization.objects.filter(slug=ORG_SLUG).exists()

    def create(self) -> DemoData:
        users = self._create_users()
        org = self._create_organization(users)
        tournament, entries, players = self._create_tournament(org, users)
        matches = self._create_matches(org, tournament, entries, users)
        return self._snapshot(org.id, tournament, entries, players, matches, users["demo_ref"])

    @staticmethod
    def _snapshot(organization_id, tournament, entries, players, matches, referee) -> DemoData:
        return DemoData(
            organization_id=organization_id,
            tournament_id=tournament.id,
            entry_ids=tuple(entry.id for entry in entries),
            player_ids=tuple(tuple(player.id for player in team) for team in players),
            match_ids=tuple(match.id for match in matches),
            referee_id=referee.id,
        )

    def reset(self) -> DemoData:
        """Перезаписывает протоколы демо-матчей, не затрагивая данные турнира."""
        tournament = Tournament.objects.filter(organization__slug=ORG_SLUG, slug="demo-cup").first()
        if tournament is None:
            raise DemoDataError("Демо-турнир не найден; выполните seed_demo без --reset-protocol.")
        matches = list(Match.objects.filter(tournament=tournament).order_by("id"))
        referee = User.objects.filter(username="demo_ref").first()
        entries = list(TournamentEntry.objects.filter(tournament=tournament).order_by("id"))
        if referee is None or len(entries) != 4 or len(matches) < 4:
            raise DemoDataError("Демо-данные неполные; выполните полный сброс демо-данных.")
        players = [
            list(EntryPlayer.objects.filter(entry=entry).order_by("number", "id"))
            for entry in entries
        ]
        ProtocolCorrectionAudit.objects.filter(match__in=matches).delete()
        MatchLineup.objects.filter(match__in=matches).delete()
        MatchEvent.objects.filter(
            match__in=matches,
            type__in=(MatchEvent.Type.VOID, MatchEvent.Type.REVIEW_OK),
        ).delete()
        MatchEvent.objects.filter(
            match__in=matches,
            type__in=(MatchEvent.Type.RED, MatchEvent.Type.SHOT),
        ).delete()
        MatchEvent.objects.filter(match__in=matches).delete()
        for match in matches:
            match.status = Match.Status.SCHEDULED
            match.home_score = None
            match.away_score = None
            match.started_at = None
            match.finished_at = None
            match.confirmed_at = None
            match.lease_token = None
            match.lease_judge = None
            match.lease_expires_at = None
            match.save(
                update_fields=[
                    "status",
                    "home_score",
                    "away_score",
                    "started_at",
                    "finished_at",
                    "confirmed_at",
                    "lease_token",
                    "lease_judge",
                    "lease_expires_at",
                ]
            )
        return self._snapshot(
            tournament.organization_id, tournament, entries, players, matches, referee
        )

    def _create_users(self):
        users = {}
        for username, display_name, is_admin in USERS:
            user = User.objects.create_user(
                username=username,
                email=f"{username}@example.com",
                password=PASSWORD,
                display_name=display_name,
            )
            if is_admin:
                user.is_platform_admin = True
                user.is_staff = True
                user.is_superuser = True
                user.save()
            users[username] = user
        return users

    def _create_organization(self, users):
        org = Organization.objects.create(
            slug=ORG_SLUG,
            name="Демо-лига",
            city="Москва",
            timezone="Europe/Moscow",
            description="Тестовая организация для разработки фронтенда",
        )
        OrganizationMember.objects.create(
            organization=org, user=users["demo_org"], role=OrganizationMember.Role.ORGANIZER
        )
        OrganizationMember.objects.create(
            organization=org, user=users["demo_ref"], role=OrganizationMember.Role.REFEREE
        )
        return org

    # ---------- турнир, команды, составы ----------

    def _create_tournament(self, org, users):
        today = timezone.localdate()
        tournament = Tournament.objects.create(
            organization=org,
            slug="demo-cup",
            name="Кубок Демо",
            season="2026",
            status=Tournament.Status.ONGOING,
            visibility=Tournament.Visibility.PUBLIC,
            starts_on=today - timedelta(days=14),
            ends_on=today + timedelta(days=30),
            regulation={
                "standings": {
                    "points_for_win": 3,
                    "points_for_draw": 1,
                    "points_for_loss": 0,
                    "tie_breakers": ["points", "goal_difference", "goals_for", "team_id"],
                }
            },
        )
        entries = []
        players = []  # players[i] — список записей EntryPlayer команды i
        for team_index, (team_name, captain_username) in enumerate(TEAMS):
            captain = users[captain_username]
            team = Team.objects.create(name=team_name, captain=captain, city="Москва")
            entry = TournamentEntry.objects.create(
                tournament=tournament, team=team, status=TournamentEntry.Status.ACCEPTED
            )
            entries.append(entry)
            team_players = []
            for number in range(1, 8):
                player = Player.objects.create(
                    first_name=FIRST_NAMES[number - 1],
                    last_name=f"{LAST_NAMES[(number + team_index) % 7]}",
                    created_by=captain,
                )
                team_players.append(
                    EntryPlayer.objects.create(
                        entry=entry, tournament=tournament, player=player, number=number
                    )
                )
            players.append(team_players)
        return tournament, entries, players

    # ---------- расписание ----------

    def _create_matches(self, org, tournament, entries, users):
        now = timezone.now()
        venue1 = Venue.objects.create(organization=org, name="Стадион «Центральный»")
        venue2 = Venue.objects.create(organization=org, name="Поле №2")
        stage = Stage.objects.create(
            tournament=tournament, ord=1, kind=Stage.Kind.LEAGUE, name="Чемпионат"
        )
        rounds = [
            Round.objects.create(stage=stage, ord=number, name=f"Тур {number}")
            for number in (1, 2, 3)
        ]
        a, b, c, d = entries  # Спартак, Динамо, Торпедо, Локомотив

        # (тур, хозяева, гости, площадка, смещение времени, статус до розыгрыша)
        plan = [
            (rounds[0], a, b, venue1, timedelta(days=-7), Match.Status.SCHEDULED),
            (rounds[0], c, d, venue2, timedelta(days=-7), Match.Status.SCHEDULED),
            (rounds[1], a, c, venue1, timedelta(days=-2), Match.Status.SCHEDULED),
            (rounds[1], b, d, venue2, timedelta(hours=-1), Match.Status.SCHEDULED),
            (rounds[2], a, d, venue1, timedelta(days=2), Match.Status.LINEUPS_OPEN),
            (rounds[2], b, c, venue2, timedelta(days=2, hours=2), Match.Status.SCHEDULED),
        ]
        matches = []
        for round_, home, away, venue, shift, status in plan:
            match = Match.objects.create(
                tournament=tournament,
                stage=stage,
                round=round_,
                home_entry=home,
                away_entry=away,
                venue=venue,
                scheduled_at=now + shift,
                status=status,
            )
            MatchOfficial.objects.create(
                match=match,
                official=users["demo_ref"],
                role=MatchOfficial.Role.REFEREE,
            )
            matches.append(match)
        return matches

    def save_lineups(self, data: DemoData) -> None:
        # состав на матч 4 уже принят, чтобы судья видел заявки
        for entry, team_players in (
            (data.entry_ids[1], data.player_ids[1]),
            (data.entry_ids[3], data.player_ids[3]),
        ):
            lineup = MatchLineup.objects.create(
                match_id=data.match_ids[3], entry_id=entry, status=MatchLineup.Status.ACCEPTED
            )
            for index, player_id in enumerate(team_players[:5]):
                entry_player = EntryPlayer.objects.get(pk=player_id)
                MatchLineupPlayer.objects.create(
                    lineup=lineup,
                    entry_player=entry_player,
                    number_snapshot=entry_player.number,
                    is_starter=True,
                    role=MatchLineupPlayer.Role.CAPTAIN
                    if index == 0
                    else MatchLineupPlayer.Role.PLAYER,
                )
