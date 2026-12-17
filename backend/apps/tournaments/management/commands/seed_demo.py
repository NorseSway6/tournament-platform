"""Заполняет БД небольшим набором демо-данных для фронтенда.

Запуск:  python manage.py seed_demo
Повторный запуск ничего не дублирует: если демо-лига уже есть, команда просто сообщит об этом.
Полный сброс: удалите базу (docker compose down -v) и запустите миграции заново.
"""

from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.identity_access.models import User
from apps.matches.models import (
    Match,
    MatchEvent,
    MatchLineup,
    MatchLineupPlayer,
    MatchOfficial,
    ProtocolCorrectionAudit,
    Venue,
)
from apps.matches.schemas.events import MatchEventCreate
from apps.matches.services.protocol import (
    acquire_match_lease,
    append_match_event,
    confirm_match,
    release_match_lease,
)
from apps.organizations.models import Organization, OrganizationMember
from apps.teams.models import EntryPlayer, Player, Team, TournamentEntry
from apps.tournaments.models import Round, Stage, Tournament

PASSWORD = "demo12345"
ORG_SLUG = "demo-liga"

# (username, имя на экране, признак администратора платформы)
USERS = [
    ("demo_admin", "Админ Платформы", True),
    ("demo_org", "Олег Организатор", False),
    ("demo_ref", "Роман Судья", False),
    ("demo_cap1", "Капитан Спартака", False),
    ("demo_cap2", "Капитан Динамо", False),
    ("demo_cap3", "Капитан Торпедо", False),
    ("demo_cap4", "Капитан Локомотива", False),
    ("demo_fan", "Зритель Без Ролей", False),
]

# (название команды, username капитана)
TEAMS = [
    ("Спартак Демо", "demo_cap1"),
    ("Динамо Демо", "demo_cap2"),
    ("Торпедо Демо", "demo_cap3"),
    ("Локомотив Демо", "demo_cap4"),
]

FIRST_NAMES = ["Иван", "Пётр", "Сергей", "Андрей", "Дмитрий", "Максим", "Артём"]
LAST_NAMES = ["Иванов", "Петров", "Сидоров", "Смирнов", "Кузнецов", "Попов", "Волков"]


class Command(BaseCommand):
    help = "Создаёт демо-организацию, турнир, команды, матчи и пользователей для фронтенда."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Разрешить запуск при DEBUG=false (по умолчанию команда работает только в DEBUG).",
        )
        parser.add_argument(
            "--reset-protocol",
            action="store_true",
            help="Очистить только протоколы существующего демо-турнира и записать их заново.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("seed_demo работает только при DJANGO_DEBUG=true (или с --force).")
        if Organization.objects.filter(slug=ORG_SLUG).exists():
            if options["reset_protocol"]:
                self._reset_demo_protocol()
                return
            self.stdout.write("Демо-данные уже есть, ничего не делаю.")
            return

        with transaction.atomic():
            users = self._create_users()
            org = self._create_organization(users)
            tournament, entries, players = self._create_tournament(org, users)
            matches = self._create_matches(org, tournament, entries, users)
            self._play_matches(matches, entries, players, users["demo_ref"])

        self._print_summary(org, tournament, matches)

    def _reset_demo_protocol(self):
        """Перезаписывает протоколы демо-матчей, не затрагивая данные турнира."""
        tournament = Tournament.objects.filter(organization__slug=ORG_SLUG, slug="demo-cup").first()
        if tournament is None:
            raise CommandError("Демо-турнир не найден; выполните seed_demo без --reset-protocol.")
        matches = list(Match.objects.filter(tournament=tournament).order_by("id"))
        referee = User.objects.filter(username="demo_ref").first()
        entries = list(TournamentEntry.objects.filter(tournament=tournament).order_by("id"))
        if referee is None or len(entries) != 4 or len(matches) < 4:
            raise CommandError("Демо-данные неполные; выполните полный сброс демо-данных.")
        players = [
            list(EntryPlayer.objects.filter(entry=entry).order_by("number", "id"))
            for entry in entries
        ]
        with transaction.atomic():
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
            self._play_matches(matches, entries, players, referee)
        self.stdout.write(self.style.SUCCESS("Протоколы демо-матчей обновлены."))

    # ---------- пользователи и организация ----------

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

    # ---------- розыгрыш матчей через те же сервисы, что и API ----------

    def _play_matches(self, matches, entries, players, referee):
        a, b, c, d = entries
        pa, pb, pc, pd = players
        m1, m2, m3, m4 = matches[:4]

        # матч 1: Спартак 2:1 Динамо (подтверждён)
        self._play(
            m1,
            referee,
            [
                ("restart", a, None, 0, {"restart_kind": "kickoff"}),
                (
                    "shot",
                    a,
                    pa[5],
                    12,
                    {"shot_outcome": "goal", "goal_kind": "open_play", "assistant": pa[3]},
                ),
                ("yellow", b, pb[3], 25, "dissent"),
                ("penalty_awarded", b, pb[1], 28, {"reference": "m1_penalty"}),
                (
                    "shot",
                    b,
                    pb[6],
                    30,
                    {
                        "shot_outcome": "goal",
                        "goal_kind": "penalty",
                        "linked_reference": "m1_penalty",
                    },
                ),
                ("yellow", b, pb[3], 55, "persistent_infringements"),
                (
                    "shot",
                    a,
                    pa[5],
                    65,
                    {"shot_outcome": "goal", "goal_kind": "other_set_piece", "assistant": pa[4]},
                ),
            ],
        )
        # матч 2: Торпедо 0:0 Локомотив, статистические эпизоды без голов.
        self._play(
            m2,
            referee,
            [
                ("shot", c, pc[2], 8, {"shot_outcome": "saved", "goalkeeper": pd[0]}),
                ("foul", d, pd[2], 17),
                ("restart", c, None, 18, {"restart_kind": "direct_free_kick"}),
                ("offside", c, pc[4], 29),
                ("restart", d, None, 30, {"restart_kind": "goal_kick"}),
                ("shot", c, pc[5], 40, {"shot_outcome": "blocked"}),
                ("yellow", c, pc[2], 45, "unsporting_behavior"),
                ("restart", c, None, 60, {"restart_kind": "corner"}),
                ("injury", d, pd[5], 72),
            ],
        )
        # матч 3: Спартак 3:1 Торпедо (подтверждён), прямая красная Торпедо
        self._play(
            m3,
            referee,
            [
                ("shot", a, pa[5], 10, {"shot_outcome": "goal", "goal_kind": "open_play"}),
                ("shot", c, pc[6], 33, {"shot_outcome": "goal", "goal_kind": "open_play"}),
                ("own_goal", c, pc[4], 58),
                ("red", c, pc[1], 70, "serious_foul_play"),
                (
                    "shot",
                    a,
                    pa[4],
                    80,
                    {"shot_outcome": "goal", "goal_kind": "direct_free_kick"},
                ),
            ],
        )
        # матч 4: Динамо — Локомотив идёт прямо сейчас (счёт 1:0, не завершён)
        self._play(
            m4,
            referee,
            [("shot", b, pb[6], 15, {"shot_outcome": "goal", "goal_kind": "open_play"})],
            finish=False,
        )

        # состав на матч 4 уже принят, чтобы судья видел заявки
        for entry, team_players in ((b, pb), (d, pd)):
            lineup = MatchLineup.objects.create(
                match=m4, entry=entry, status=MatchLineup.Status.ACCEPTED
            )
            for index, entry_player in enumerate(team_players[:5]):
                MatchLineupPlayer.objects.create(
                    lineup=lineup,
                    entry_player=entry_player,
                    number_snapshot=entry_player.number,
                    is_starter=True,
                    role=MatchLineupPlayer.Role.CAPTAIN
                    if index == 0
                    else MatchLineupPlayer.Role.PLAYER,
                )

    def _play(self, match, referee, events, finish=True):
        """Берёт аренду, добавляет события и (если нужно) завершает и подтверждает матч."""
        lease = acquire_match_lease(match.id, referee.id)
        token = lease["lease_token"]
        device_id = uuid4()
        seq = 0
        event_references = {}

        def add(event_type, period, clock_min, entry=None, entry_player=None, **data):
            nonlocal seq
            seq += 1
            reference = data.pop("reference", None)
            linked_reference = data.pop("linked_reference", None)
            assistant = data.pop("assistant", None)
            goalkeeper = data.pop("goalkeeper", None)
            payload = MatchEventCreate(
                lease_token=token,
                id=uuid4(),
                device_id=device_id,
                client_seq=seq,
                type=event_type,
                entry_id=entry.id if entry else None,
                entry_player_id=entry_player.id if entry_player else None,
                assistant_entry_player_id=assistant.id if assistant else None,
                goalkeeper_entry_player_id=goalkeeper.id if goalkeeper else None,
                linked_event_id=event_references.get(linked_reference)
                if linked_reference
                else None,
                shot_outcome=data.pop("shot_outcome", None),
                goal_kind=data.pop("goal_kind", None),
                restart_kind=data.pop("restart_kind", None),
                reason_code=data.pop("reason_code", None),
                period=period,
                clock_ms=clock_min * 60_000,
                **data,
            ).model_dump()
            result, _ = append_match_event(match.id, referee.id, payload)
            if reference:
                event_references[reference] = result["event"].id
            return result["event"]

        add("period_start", "first_half", 0)
        for event in events:
            event_type, entry, entry_player, minute, *extra = event
            event_data = extra[0] if extra else {}
            if isinstance(event_data, str):
                event_data = {"reason_code": event_data}
            period = "first_half" if minute <= 45 else "second_half"
            add(event_type, period, minute, entry, entry_player, **event_data)
        if finish:
            add("finish", "second_half", 90)
            confirm_match(match.id, referee.id, token)
        release_match_lease(match.id, referee.id, token)

    # ---------- вывод ----------

    def _print_summary(self, org, tournament, matches):
        self.stdout.write(self.style.SUCCESS("Демо-данные созданы."))
        self.stdout.write(f"Пароль у всех пользователей: {PASSWORD}")
        for username, display_name, _ in USERS:
            self.stdout.write(f"  {username:<11} {display_name}")
        self.stdout.write(f"Организация id={org.id} slug={org.slug}")
        self.stdout.write(f"Турнир id={tournament.id} slug={tournament.slug}")
        labels = ["подтверждён", "подтверждён", "подтверждён", "идёт сейчас", "скоро", "скоро"]
        for match, label in zip(matches, labels, strict=True):
            self.stdout.write(f"  матч id={match.id} ({label})")
