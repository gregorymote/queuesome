from django.db import IntegrityError, transaction

from .util_rand import get_code

MAX_JOIN_CODE_ATTEMPTS = 10


def save_with_join_code(instance, field):
    """Let the database arbitrate concurrent allocations of a four-character code."""
    for attempt in range(MAX_JOIN_CODE_ATTEMPTS):
        code = get_code(4)
        setattr(instance, field, code)
        try:
            with transaction.atomic():
                instance.save()
            return
        except IntegrityError:
            if attempt == MAX_JOIN_CODE_ATTEMPTS - 1:
                raise
            if not type(instance).objects.filter(**{field: code}).exists():
                raise
