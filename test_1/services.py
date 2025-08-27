from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.db.models import F
from test_1.models import Player, LoginEvent, BoostType, PlayerBoost


@transaction.atomic
def log_daily_login(player_id: int, points_per_login: int = 1, at=None) -> dict:
    """
    Идемпотентно начисляет баллы за вход раз в сутки и фиксирует первый вход.
    Возвращает: {"awarded": bool, "points_added": int}
    """
    now = at or timezone.now()
    login_date = now.date()

    player = Player.objects.select_for_update().get(id=player_id)
    created = False

    obj, created = LoginEvent.objects.get_or_create(
        player=player, login_date=login_date
    )

    if created:
        if player.first_login_at is None:
            player.first_login_at = now
        player.last_login_at = now
        Player.objects.filter(id=player.id).update(points=F("points") + points_per_login)
        player.refresh_from_db(fields=["points", "last_login_at", "first_login_at"])
        return {"awarded": True, "points_added": points_per_login}

    Player.objects.filter(id=player.id).update(last_login_at=now)
    return {"awarded": False, "points_added": 0}


@transaction.atomic
def grant_boost(
    player_id: int,
    boost_slug: str,
    *,
    source: str,
    source_ref: str | None = None,
    granted_by_id: int | None = None,
    magnitude: float | None = None,
    duration: timedelta | None = None,
    stack_behavior: str = "respect",
) -> PlayerBoost:
    """
    Выдать буст игроку с учётом правил BoostType.
    - Если тип stackable=False и уже есть активный — по умолчанию бросаем ошибку,
      либо при stack_behavior="replace" деактивируем старый и выдаём новый.
    - Если stackable=True — просто добавляем ещё один (до max_stacks).
    """
    now = timezone.now()
    player = Player.objects.select_for_update().get(id=player_id)
    btype = BoostType.objects.get(slug=boost_slug)

    mag = magnitude if magnitude is not None else btype.default_magnitude
    dur = duration if duration is not None else btype.default_duration
    ends_at = (now + dur) if dur else None

    active_qs = PlayerBoost.objects.select_for_update().filter(
        player=player, boost_type=btype, is_active=True
    )

    if not btype.stackable:
        exists = active_qs.exists()
        if exists and stack_behavior == "respect":
            raise ValueError("У игрока уже есть активный буст этого типа")
        if exists and stack_behavior == "replace":
            for pb in active_qs:
                pb.deactivate(when=now)

    else:
        cnt = active_qs.count()
        if cnt >= btype.max_stacks:
            raise ValueError(f"Превышен лимит стеков: {cnt}/{btype.max_stacks}")

    grant_kwargs = dict(
        player=player,
        boost_type=btype,
        magnitude=mag,
        starts_at=now,
        ends_at=ends_at,
        is_active=True,
        source=source,
        source_ref=source_ref,
    )
    if granted_by_id:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        grant_kwargs["granted_by"] = User.objects.get(id=granted_by_id)

    pb = PlayerBoost.objects.create(**grant_kwargs)
    return pb
