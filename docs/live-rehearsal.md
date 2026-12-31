# Queuesome Live rehearsal

Enable `QUEUESOME_LIVE_ENABLED=true` and apply migrations. Use a database
with at least two visible, distinct, non-special categories. For [worker testing](live-worker.md), use the dedicated staging checklist. Otherwise keep the host
tab open throughout. Its POST requests advance server deadlines and drive
playback. A suspended browser can delay transitions. Use a laptop for hosting.

1. Open `/live/` and create a new party with two rounds for this rehearsal. In development without Spotify
   credentials the host tab plays sample music. With credentials, Spotify
   is the default. Development also offers a sample checkbox.
2. For Spotify, configure the existing client ID, client secret and registered
   `SPOTIFY_REDIRECT_URI` ending in `/party/auth/`. Authorize as the host,
   start music on the intended Spotify device and check the active device.
   Wait for the green card and check the device name before starting. Use the same browser session and hostname
   for the callback. Verify provider approval before rollout.
3. Create two codes with host labels such as Table 1 and Table 2. Leave a
   third unused and confirm the round proceeds without it. Open the TV display and cast only that tab. On localhost,
   use separate browser profiles for guests. Join at `/live/join/`, using one
   code twice and the other once. The first guest on each team is captain.
   On a phone-accessible host, scan the large lobby QR or the smaller one
   shown during rounds. Both open the join form without revealing a team code.
   Localhost only shows the address because phones cannot reach it.
   Use **Manage** then **Show team QR code** for a specific team, including
   one that has no members yet. In a team lobby, use **Invite** to join from a second device with only a
   name. Tap the emoji to change it and check the TV. Close and reopen joining
   from **Manage** on the host page. Confirm the team stays intact.
4. Start the party. A random team gets five minutes to propose and select a
   vibe. Each person gets one nomination. At timeout a proposal or available category is chosen automatically.
   Teams get ten minutes. Each member can propose one song. Select a
   card to preview the song. Try **Change song** before proposing.
   Confirm a highlighted proposal separately as captain. A missed submission
   uses a random team proposal or skips that team when none exists.
5. Playback starts automatically after all eligible teams submit or time expires.
   For [worker testing](live-worker.md), use the dedicated staging checklist. Otherwise keep the host tab open. The rehearsal plays each track for
   15 seconds. Spotify uses up to 60 seconds. Matching picks share one play
   capped by their combined allocation and 180 seconds. Each listener can
   Like each eligible track and tap again to remove the Like during its window.
   The last Spotify track can continue after voting closes until the new
   queue starts or the track ends naturally.
6. Check the TV for the next team and the previous picks with thumbnails.
   When the last team locks its first pick or the timer closes picks, the
   next team can choose an unused vibe immediately. Open the round two
   prompt, return to Now Playing to Like the current song, then submit the
   vibe. Both teams can pick ahead. The next queue waits for the current
   playback window to end. Selection still allows five minutes for the vibe
   and ten for songs during testing.
   Have both teams propose the same song and let one captain time out.
   Verify the Twosome plays once and gives no cumulative credit. Finish the
   party and compare fan totals across screens.

Reopening a sample host page during playback can require **Resume audio**.
The host browser session controls access. The traditional homepage stays
unchanged. Use the Live landing page to resume an unfinished party.
