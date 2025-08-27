from django.db import models
from django.utils import timezone


class Player(models.Model):
    player_id = models.CharField(max_length=100, unique=True)


class Level(models.Model):
    title = models.CharField(max_length=100)
    order = models.IntegerField(default=0)


class Prize(models.Model):
    title = models.CharField(max_length=100)


class PlayerLevel(models.Model):
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    level = models.ForeignKey(Level, on_delete=models.CASCADE)
    completed = models.DateField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)
    score = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = (("player", "level"),)
        indexes = [
            models.Index(fields=["player", "level"]),
            models.Index(fields=["is_completed"]),
        ]


class LevelPrize(models.Model):
    """
    Приз, полученный КОНКРЕТНЫМ игроком за КОНКРЕТНЫЙ уровень.
    (Добавили ссылку на player; иначе нельзя «присвоить приз игроку».)
    """
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    level = models.ForeignKey(Level, on_delete=models.CASCADE)
    prize = models.ForeignKey(Prize, on_delete=models.CASCADE)
    received = models.DateField(default=timezone.now)

    class Meta:
        unique_together = (("player", "level"),)
        indexes = [
            models.Index(fields=["player", "level"]),
        ]
