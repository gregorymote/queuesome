"""How long queued music lasts, and the selection deadlines that follow from it."""
from collections import Counter
from datetime import timedelta

from utils.util_party import playback_seconds

VIBE_SHARE = .3
FINAL_WINDOW = timedelta(seconds=15)
LATE_SONG_WINDOW = timedelta(seconds=60)


def queue_plan(turn):
    """Each unique pick with the number of teams sharing it and its seconds."""
    picks = list(turn.songs.filter(selected=True).order_by('pk'))
    counts = Counter(song.track_id for song in picks)
    seconds = turn.event.song_seconds
    plan = []
    for song in {song.track_id: song for song in picks}.values():
        count = counts[song.track_id]
        plan.append((song, count, playback_seconds(
            song.duration_ms or None, seconds, count > 1, budget=seconds * count)))
    return plan


def music_end(event, now):
    """When all locked rounds finish playing, or None once nothing is queued."""
    end = now
    for turn in event.rounds.filter(phase__in=('playing', 'ready')):
        if turn.phase == 'playing':
            end = max(end, turn.deadline)
        else:
            end += timedelta(seconds=sum(seconds for _, _, seconds in queue_plan(turn)))
    return end if end > now else None


def vibe_deadline(event, now):
    """The deadline and whether queued music, rather than the host, sets the pace."""
    end = music_end(event, now)
    if end:
        return now + (end - now) * VIBE_SHARE, True
    return now + timedelta(minutes=event.opening_vibe_minutes), False


def song_deadline(turn, now):
    end = music_end(turn.event, now)
    if end:
        return end
    if turn.paced:
        # The music ran out while this team was still choosing the vibe.
        return now + LATE_SONG_WINDOW
    return now + timedelta(minutes=turn.event.opening_song_minutes)
