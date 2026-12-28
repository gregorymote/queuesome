# Queuesome Live rehearsal

Enable `QUEUESOME_LIVE_ENABLED=true` and apply migrations. Use a database
with at least two visible, distinct, non-special categories. Keep the host
tab open throughout. Its POST requests advance server deadlines and drive
playback. A suspended browser can delay transitions. Use a laptop for hosting.

1. Open `/live/` and create a new party. In development without Spotify
   credentials the host tab plays sample music. With credentials, Spotify
   is the default. Development also offers a sample checkbox.
2. For Spotify, configure the existing client ID, client secret and registered
   `SPOTIFY_REDIRECT_URI` ending in `/party/auth/`. Authorize as the host,
   start music on the intended Spotify device and check the active device.
   Wait for the green card and check the device name before starting. Use the same browser session and hostname
   for the callback. Verify provider approval before rollout.
3. Create two codes. Open the TV display and cast only that tab. On localhost,
   use separate browser profiles for guests. Join at `/live/join/`, using one
   code twice and the other once. The first guest on each team is captain.
   On a phone-accessible host, scan the large lobby QR or the smaller one
   shown during rounds. Both open the join form without revealing a team code.
   Localhost only shows the address because phones cannot reach it.
4. Start the party. A random team gets five minutes to propose and select a
   vibe. At timeout a proposal or available category is chosen automatically.
   Teams get ten minutes to propose and submit songs. A missed submission
   uses a random team proposal or skips that team when none exists.
5. Playback starts automatically after all eligible teams submit or time expires.
   Keep the host tab open. The rehearsal plays each track for
   15 seconds. Spotify uses up to 60 seconds. Matching picks share one play
   capped by their combined allocation and 180 seconds. Each listener can
   Like every eligible track once while it plays. Refresh and verify Likes.
6. Confirm team names appear with their songs at reveal. Start round two.
   Have both teams propose the same song and let one captain time out.
   Verify the Twosome plays once and gives no cumulative credit. Finish the
   party and compare fan totals across screens.

Reopening a sample host page during playback can require **Resume audio**.
The host browser session controls access. The traditional homepage stays
unchanged. Use the Live landing page to resume an unfinished party.
