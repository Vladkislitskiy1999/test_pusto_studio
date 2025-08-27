from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from .models import Player, Level, Prize, PlayerLevel, LevelPrize


@transaction.atomic
def assign_prize_for_completed_level(*, player_id: int, level_id: int, prize_id: int) -> LevelPrize:
    """
    Присвоить игроку приз за уровень. Идемпотентно: один приз на (player, level).
    Бросает ValidationError, если уровень не пройден.
    """
    pl = (PlayerLevel.objects
          .select_for_update()
          .select_related("player", "level")
          .get(player_id=player_id, level_id=level_id))

    if not pl.is_completed:
        raise ValidationError("Уровень ещё не пройден — приз нельзя выдать.")

    _ = Prize.objects.get(id=prize_id)

    lp, created = LevelPrize.objects.update_or_create(
        player_id=player_id,
        level_id=level_id,
        defaults={"prize_id": prize_id, "received": timezone.now().date()},
    )
    return lp
