from apps.teams.application.player_registry import PlayerOwner
from apps.teams.models import Player


class DjangoPlayerRegistry:
    def owners(self, player_ids):
        return {
            key: PlayerOwner(key, user_id, creator_id)
            for key, user_id, creator_id in Player.objects.filter(pk__in=player_ids).values_list(
                "id", "user_id", "created_by_id"
            )
        }

    def create(self, captain_id, data):
        return Player.objects.create(
            first_name=(data.get("first_name") or "").strip(),
            last_name=(data.get("last_name") or "").strip(),
            middle_name=(data.get("middle_name") or "").strip(),
            birth_date=data.get("birth_date"),
            created_by_id=captain_id,
        ).id
