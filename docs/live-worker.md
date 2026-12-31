# Live worker rehearsal

Live uses PostgreSQL to store one due time per party. The dedicated `liveclock` process checks for due parties once per second. It locks one party at a time, skips busy rows, and runs the same transitions as the dashboard. The traditional game queue and its execution setting are independent.

The clock is disabled by default and blocked in production. Newly started parties on an enabled deployment get a schedule. Existing parties stay on dashboard timing. The host still starts and ends the party. When the queue empties, the last track plays to its end, then the host's playlist takes over if one is set. A failed Spotify call is retried after a delay. Before retrying, the clock checks whether the song is already playing. If the clock falls more than 15 seconds behind, an open host page takes over.

## Staging only

1. Verify the staging app uses Eco, has sufficient shared hours, and has no running Live worker. Leave production alone. Deploy the reviewed changes, including the additive migration.
2. Enable `LIVE_WORKER_ENABLED=true` alongside `QUEUESOME_LIVE_ENABLED=true` on staging and run one Eco `liveclock` process. Check its startup before starting a new party. Leave the traditional `worker` at its previous scale.
3. Start a four-round Spotify party. Keep the TV open and close the host tab. Pick through round three while round one plays. Verify playback order, Likes, a missed submission, and return to the dashboard. Confirm that early ending cancels the schedule.
4. In a supervised test, restart only the Live worker between tracks. Verify completed plays stay completed and the next unheard pick plays. Check remaining Eco hours after testing.

Each awake Eco process consumes shared hours. Eco can sleep when the web app receives no requests for 30 minutes. The TV or participant pages supply traffic during normal use. If everyone leaves, timing can be delayed until the next request. Sample audio runs in the host browser and still needs that tab.

To roll back, scale only `liveclock` to zero, turn off `LIVE_WORKER_ENABLED`, and reopen the host dashboard. Finish existing sessions before reenabling the worker so abandoned schedules stay inactive. No database rollback is needed.

## Local verification

Run `python manage.py live_clock --once` with both flags enabled to process currently due parties once. To reproduce CI coverage, install the test-only dependency from requirements-test.txt. Run `python -m coverage run manage.py test` and `python -m coverage report`. The measured service modules are listed in .coveragerc. Real Spotify, casting and browser behavior still require rehearsal.
