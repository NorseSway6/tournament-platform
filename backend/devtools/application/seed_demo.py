from collections.abc import Callable
from contextlib import AbstractContextManager
from uuid import uuid4

from apps.matches.application.event_data import AppendEventData
from apps.matches.application.public import MatchesOperations
from devtools.application.ports import DemoRepository, SeedResult


class SeedDemo:
    def __init__(
        self,
        repository: DemoRepository,
        matches: MatchesOperations,
        atomic: Callable[[], AbstractContextManager],
    ):
        self.repository = repository
        self.matches = matches
        self.atomic = atomic

    def execute(self, *, reset_protocol: bool = False) -> SeedResult:
        if self.repository.exists():
            if not reset_protocol:
                return SeedResult("existing")
            with self.atomic():
                data = self.repository.reset()
                self._play_matches(data.match_ids, data.entry_ids, data.player_ids, data.referee_id)
                self.repository.save_lineups(data)
            return SeedResult("reset", data)
        with self.atomic():
            data = self.repository.create()
            self._play_matches(data.match_ids, data.entry_ids, data.player_ids, data.referee_id)
            self.repository.save_lineups(data)
        return SeedResult("created", data)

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

    def _play(self, match, referee, events, finish=True):
        """Берёт аренду, добавляет события и (если нужно) завершает и подтверждает матч."""
        lease = self.matches.acquire_match_lease(match, referee)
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
            payload = AppendEventData(
                lease_token=token,
                id=uuid4(),
                device_id=device_id,
                client_seq=seq,
                type=event_type,
                entry_id=entry,
                entry_player_id=entry_player,
                assistant_entry_player_id=assistant,
                goalkeeper_entry_player_id=goalkeeper,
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
            ).as_payload()
            result, _ = self.matches.append_match_event(match, referee, payload)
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
            self.matches.confirm_match(match, referee, token)
        self.matches.release_match_lease(match, referee, token)
