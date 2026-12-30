from party.models import Party, Users, Songs, Library, Category
from datetime import datetime, timezone
import logging
from utils.util_rand import get_numbers, get_letter
from utils.util_user import get_like_threshold, get_like_total
import time

logger = logging.getLogger(__name__)


def get_party(pid):
    try:
        return Party.objects.get(pk=pid, active=True)
    except Exception:
        return -1


def get_inactivity(pid, duration):
    party = Party.objects.get(pk=pid)
    now = datetime.now(timezone.utc)
    inactivity = ((now - party.last_updated).seconds // 60) % 60
    return inactivity > duration


def clean_up_party(pid):
    party = Party.objects.get(pk=pid)
    party.active=False
    party.token = ""
    party.token_info = ""
    party.url = ""
    party.url_open = ""
    party.deviceID = ""
    party.save()
    logger.info('Cleaning up party=%s', party.pk)


def standard_vibes():
    return Library.objects.filter(visible=True, special=False)


def set_lib_repo():
    return set(standard_vibes().values_list('pk', flat=True))


def draw_vibe_indices(size):
    return get_numbers(min(12, size), size)


def get_results(party):
    results=[]
    if party.roundNum > 1:
        song_results = Songs.objects.filter(
            category__roundNum = party.roundNum - 1, category__party=party
            ).order_by('-likes').all()
        for result in song_results:
            art = result.art
            if art == "duplicate":
                duplicate = Songs.objects.filter(
                    category__roundNum = party.roundNum - 1, 
                    category__party=party, 
                    name=result.name).exclude(art="duplicate").first()
                art = duplicate.art
            results.append(
                {
                    "user_result":result.user.name,
                    "song_result":result.name,
                    "like_result":result.likes,
                    "total_result":result.user.points,
                    "art_result":art,
                    "category_result":result.category.name
                }
            )
    else:
        results.append({"category_result": "No Results Yet" })
    return results


def get_totals(party):
    totals=[]
    if party.roundNum > 1:
        users = Users.objects.filter(
            party=party, active=True).order_by('-points').all()
        for user in users:
            totals.append(
                {
                    "user_total":user.name,
                    "points_total":user.points
                }
            )
    return totals


def get_category_choices(request, party):
    if request.method != 'POST' and party.indices is None:
        party.indices = draw_vibe_indices(len(party.lib_repo))
        party.save() 
    repo = set()
    list_repo = list(party.lib_repo)
    for i in party.indices:
        repo.add(list_repo[int(i)])
    return repo


def create_category(party, user, category, artist, custom, custom_desc, sc_type):
    valid = True
    if not category:
        return not valid

    choice = category.display
    
    if choice == 'Songs by this Artist':
        if artist != '':
            name ='Songs by ' + artist
        else:
            return not valid
    elif choice == 'Create Your Own': 
        if custom != '':
            name = custom
            library = Library.objects.filter(
                name=custom, description=custom_desc
                ).all()
            if not library:
                Library(name=custom).save()
        else:
            return not valid
    elif choice == 'Scattergories':
        name =  sc_type + ' Names that Begin with the Letter ' + get_letter()
    else:
        name = choice
    
    if not category.special:
        party.lib_repo.remove(str(category.pk))
    party.indices = None  
    party.save()
    
    Category(
        name = name,
        roundNum = party.roundTotal + 1,
        party = party,
        leader = user,
        library = category
    ).save()

    return valid


def check_duplicate(party, round_number, song):
    duplicates = list(Songs.objects.filter(
                    category__party=party,
                    category__roundNum=round_number,
                    state='not_played',
                    name=song.name
            ).all())
    if len(duplicates) > 1:
        for duplicate in duplicates:
            duplicate.duplicate=True
            duplicate.save()
            user = duplicate.user
            user.hasLiked=True
            user.save()
        song.duplicate=True
        song.save()


def playback_seconds(duration_ms, seconds, duplicate, *, budget=None):
    limit = 180 if duplicate else seconds
    if duration_ms is not None and duration_ms / 1000 < max(seconds, limit):
        limit = duration_ms / 1000 - 5
    if budget is not None:
        return max(1, min(budget, limit))
    return limit


def get_song_length(song):
    return playback_seconds(song.duration, song.category.party.time, song.duplicate)


def wait_for_song(song):
    party = song.category.party
    song_length = get_song_length(song)
    threshold = get_like_threshold(party)
    flag = True
    while(time.time() - song.startTime < song_length): 
        if get_like_total(song) <= threshold:
            break
        if song.duplicate and (time.time() - song.startTime) >= party.time and flag:
            song.art= "duplicate"
            song.save()
            flag = False
