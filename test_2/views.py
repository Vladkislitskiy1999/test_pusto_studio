import csv
from django.db.models import OuterRef, Subquery
from django.http import StreamingHttpResponse
from .models import PlayerLevel, LevelPrize


class _Echo:
    def write(self, value):
        return value


def export_player_levels_csv(request):
    """
    Стриминг CSV: player_id, level_title, is_completed, prize_title
    """
    prize_subq = LevelPrize.objects.filter(
        player_id=OuterRef("player_id"),
        level_id=OuterRef("level_id"),
    ).values("prize__title")[:1]

    qs = (PlayerLevel.objects
          .select_related("player", "level")
          .annotate(prize_title=Subquery(prize_subq))
          .order_by("player_id", "level_id"))

    pseudo_buffer = _Echo()
    writer = csv.writer(pseudo_buffer)
    header = ["player_id", "level_title", "is_completed", "prize_title"]

    def row_iter():
        yield header
        for pl in qs.iterator(chunk_size=2000):
            yield [
                pl.player.player_id,
                pl.level.title,
                "yes" if pl.is_completed else "no",
                pl.prize_title or "",
            ]

    response = StreamingHttpResponse(
        (writer.writerow(row) for row in row_iter()),
        content_type="text/csv; charset=utf-8",
    )
    response["Content-Disposition"] = 'attachment; filename="player_levels.csv"'
    return response
