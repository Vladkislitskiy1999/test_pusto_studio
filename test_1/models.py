from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.contrib.auth import get_user_model


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True


class Player(TimeStamped):
    username = models.CharField(max_length=64, unique=True)
    points = models.PositiveIntegerField(default=0)
    first_login_at = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.username


class LoginEvent(TimeStamped):
    """
    Один логин в сутки → одна запись (идемпотентность).
    """
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="login_events")
    login_date = models.DateField()

    class Meta:
        unique_together = (("player", "login_date"),)
        indexes = [models.Index(fields=["player", "login_date"])]

    def __str__(self):
        return f"{self.player_id} @ {self.login_date}"


class BoostKind(models.TextChoices):
    COINS_MULT = "coins_mult", "Множитель монет"
    XP_MULT    = "xp_mult", "Множитель опыта"
    SPEED      = "speed", "Скорость"
    SHIELD     = "shield", "Щит"


class BoostType(TimeStamped):
    """
    Справочник типов бустов. Здесь — бизнес-правила: стекуемость, дефолты.
    """
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=32, choices=BoostKind.choices)
    default_magnitude = models.DecimalField(max_digits=8, decimal_places=2, default=1)
    default_duration = models.DurationField(null=True, blank=True)
    stackable = models.BooleanField(default=False)
    max_stacks = models.PositiveIntegerField(default=1)

    def __str__(self):
        return self.name


class BoostSource(models.TextChoices):
    MANUAL = "manual", "Ручная выдача"
    LEVEL  = "level", "За уровень"


class PlayerBoost(TimeStamped):
    """
    Выданный игроку буст. Для контроля «один активный не-стекуемый буст типа X» —
    используем флаг is_active и частичный уникальный индекс.
    """
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="boosts")
    boost_type = models.ForeignKey(BoostType, on_delete=models.PROTECT, related_name="grants")

    magnitude = models.DecimalField(max_digits=8, decimal_places=2)
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    source = models.CharField(max_length=16, choices=BoostSource.choices)
    source_ref = models.CharField(max_length=64, null=True, blank=True)
    granted_by = models.ForeignKey(
        get_user_model(), null=True, blank=True, on_delete=models.SET_NULL, related_name="granted_boosts"
    )

    class Meta:
        indexes = [
            models.Index(fields=["player", "is_active"]),
            models.Index(fields=["player", "boost_type", "is_active"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["player", "boost_type", "is_active"],
                condition=Q(is_active=True),
                name="uniq_active_boost_per_type_when_active",
            )
        ]

    def deactivate(self, when=None):
        when = when or timezone.now()
        if self.is_active:
            self.is_active = False
            if not self.ends_at:
                self.ends_at = when
            self.save(update_fields=["is_active", "ends_at"])

    @property
    def is_expired(self):
        return self.ends_at is not None and self.ends_at <= timezone.now()

    def __str__(self):
        return f"{self.player_id}:{self.boost_type.slug} ({'active' if self.is_active else 'inactive'})"
