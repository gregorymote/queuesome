import logging
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from django.utils import timezone

from live.clock import tick
from live.models import Event


class Command(BaseCommand):
    help = 'Advance due Live sessions independently of host browsers.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        if not settings.LIVE_WORKER_ENABLED:
            raise CommandError('Enable the Live worker in development or staging first.')
        while True:
            if not options['once']:
                close_old_connections()
            due = Event.objects.filter(ended=False, next_tick_at__lte=timezone.now())
            for event_id in due.order_by('next_tick_at').values_list('pk', flat=True):
                try:
                    tick(event_id)
                except Exception:
                    logging.getLogger(__name__).exception('Live transition failed for %s', event_id)
                    if options['once']:
                        raise
            if options['once']:
                return
            time.sleep(1)
