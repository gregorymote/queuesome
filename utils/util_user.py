from party.models import Party, Users, Songs
import logging


logger = logging.getLogger(__name__)

def get_user(request, party):
    ''' Returns the User object of the current user based on the Request
        and the Party. Will redirect user to homepage if user does not exist
        or if they are not a member of the party.

    Parameters:

        - request - web request
        - party - party object

    '''
    session_key = request.session.session_key
    try:
        current_user = Users.objects.get(
            sessionID=session_key, party=party, active=True
        )
    except Exception:
        return -1

    return current_user


def check_permission(pid, request):
    ''' Determines if user should have access to the page based on the isHost
        Permission

    Parameters:

        - request - web request
        - pid - pk of party object

    '''
    try:
        party = Party.objects.get(pk=pid, active=True)
    except Exception:
        return False
    session_key = request.session.session_key
    try:
        user = Users.objects.get(
            sessionID=session_key, party=party, active=True
        )
    except Exception:
        return False
    if not user.isHost:
        return False
    else:
        return True


def draw_leader(eligible, *, picked=(), last=None):
    """Draw once per cycle and avoid a repeat across the cycle boundary."""
    remaining = eligible.exclude(pk__in=picked)
    if last is not None:
        other = remaining.exclude(pk=last).order_by('?').first()
        if other:
            return other
    return remaining.order_by('?').first()


def assign_leader(party):
    ''' Selects a random user from the party to be the leader to select the next
        category. Prevents a user from having to pick in back to back rounds.

    Parameters:

        - party - party object

    '''
    debug = []
    leader = draw_leader(Users.objects.filter(
        turn='not_picked',
        party=party,
        active=True
    ))
    if not leader:
        picked_last = -1
        users = Users.objects.filter(party=party, active=True).all()
        for user in users:
            if user.turn == 'has_picked_last':
                picked_last = user.id
            user.turn = 'not_picked'
            user.save()
            debug.append((user.name, user.turn))
        logger.info('Reset member turns party=%s members=%s', party.pk, debug)
            
        leader = draw_leader(Users.objects.filter(
            party=party, active=True
        ), last=picked_last)
    leader.turn = 'picking'
    leader.save()
    logger.info('Assigned round leader party=%s user=%s', party.pk, leader.pk)


def reset_users(party):
    ''' Sets the hasPicked [song] field of all active users in a party to false 

    Parameters:

        - party - party object

    '''
    debug = []
    users = Users.objects.filter(party=party, active=True).all()
    for user in users:
        user.hasPicked = False
        user.save()
        debug.append((user.name, user.hasPicked))
    logger.info('Reset member picks party=%s members=%s', party.pk, debug)


def pick_points(duplicate, likes, dislikes=0):
    return 0 if duplicate else likes - dislikes


def get_like_total(song):
    ''' Gets the amount of likes given to the song

    Parameters:

        - party - party object of song that just finished playing

    '''
    party = song.category.party
    likes=Users.objects.filter(party=party, active=True, hasLiked=True
        ).exclude(pk=song.user.id).all()
    dislikes=Users.objects.filter(party=party, active=True, hasSkip=True
        ).exclude(pk=song.user.id).all()

    return pick_points(song.duplicate, len(likes), len(dislikes))


def set_user_points(party, round_number):
    ''' Adds Each Songs Likes to the User's Total Likes 

    Parameters:

        - party - party object
        - round_number - the number of the current round

    '''
    songs = Songs.objects.filter(
        category__party=party, category__roundNum=round_number
    )
    for song in songs:
        user = song.user
        user.points = user.points + song.likes
        user.save()
    logger.info('Updated member points party=%s round=%s', party.pk, round_number)


def reset_user_likes(party):
    ''' Resets each Active User to not having liked

    Parameters:

        - party - party object

    '''
    users = Users.objects.filter(party=party, active=True)
    for user in users:
        user.hasLiked = False
        user.hasSkip = False
        user.save()
    logger.info('Reset member votes party=%s', party.pk)


def get_like_threshold(party):
    ''' Returns an integer of the number of down votes needed to skip a song

    Parameters:

        - party - party object

    '''
    users = Users.objects.filter(party=party, active=True).all()
    threshold = len(list(users)) * (-1) + 1
    if threshold == 0:
        threshold = -1
    
    return threshold
