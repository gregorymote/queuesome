# Queuesome Live completion plan

Goal: a group can play Live on staging with phones, a TV and one host. Phones
look and flow like regular Queuesome, and music keeps playing between rounds.

The [Live rules](https://github.com/gregorymote/queuesome/blob/codex/queuesome-live-spec/docs/features/queuesome-live.md)
stay as written. This plan covers what is left to build and how to test it.

## Confirmed decisions

| Topic | Decision |
| --- | --- |
| Live rules | Keep them, including host-issued team codes, captains, planned round count and Likes only |
| TV | Keep the current style. Add only what the rules still need |
| Phones | Match regular Queuesome's screens, plus a slim team header |
| Music gaps | Let the last song finish, then play the host's playlist. The host can skip the last song to reach the playlist sooner |
| Captain picks | A captain's song joins the proposals first, then they submit the final pick |
| First-round timers | The host sets them during setup and can adjust them live |
| First staging test | Includes host controls, team vote scores, spectators and limits, and teammate upvotes |
| After the first test | Saved venues, reusable table codes, approvals, templates and history |
| Late picks | When a round's songs finish, remaining picking time is capped at 15 seconds, as the rules say |
| Late vibe | If the vibe is chosen under that cap, teams then get about 60 seconds for songs |
| Missed vibe with no suggestions | The host gets 30 seconds to choose, randomize or pass, then a random vibe is used |
| Next round's start | Starts as soon as picks lock, replacing the last song or playlist |
| Skipped songs | Voting closes at the skip. Likes and team score so far still count |
| Matching picks | Reveal the Twosome partway through, when the extra time begins, as in regular Queuesome |
| Final round | The last song finishes, then the playlist plays under the final standings until the host ends the party |
| Custom vibes | After the first test. Use the existing library until then |
| Staging | Use the shared app during an agreed window, then restore the other engineer's version |

## Branch

Work happens on `feature/live-regular-flow`, in its own folder. It starts from
`feature/live-01-house-party` at `f56e335`. It never pushes to that branch.
Check for new commits there before each phase and bring them over deliberately.

## What exists and what is missing

Working in code: team codes, joining, captains, overlapping rounds, song search,
Likes, Twosomes, fan totals, Spotify connection, the TV page and an optional
background process, `liveclock`, that advances rounds without the host's tab.

| Gap | Today |
| --- | --- |
| Picking deadlines | Always 5 minutes for a vibe and 10 for songs, even when little music is left |
| Gap music | The last song ends, then silence |
| Host controls | Only team codes and ending the party. A `next` command is accepted but does nothing |
| Song length | Fixed at 60 seconds |
| Scores | Fan Likes only |
| Guests | No spectators, team limits, member limits or event-wide registration closing |
| Proposals | No upvotes. A missed deadline picks at random |
| Phones | A different layout from regular Queuesome |

## Phase 1. Continuous music

**Status (December 30, 2026):** built on `feature/live-regular-flow`, not yet
tried with real Spotify. Spotify's documentation says playlists can be started
with the permission hosts already grant. It doesn't say whether private
playlists work, so test with a public one. Picking deadlines already move when
Spotify starts late. Moving them for skips, removals and pauses is part of
Phase 2, where those controls are added, along with changing timers mid-party.

1. Add setup fields for song length, first-round timers and a playlist link.
2. Apply the 30/70 deadlines from the Live rules, including the 15-second caps.
   After a late vibe, allow about 60 seconds for songs.
   Recalculate when a song is skipped, removed or paused.
3. When no round is ready, let the last song reach its natural end, then start
   the playlist. Show "Between rounds" on phones and the TV, without Likes.
4. When the next round is ready, start it right away and replace the gap music.
   After the final round, keep the playlist going until the host ends the party.
5. Hide the Twosome label until its extra time begins, on phones and the TV.
6. Run Live from `liveclock` so the host's tab can close. After a lost Spotify
   response, check what is playing before sending the song again.

Check early that Spotify can start the chosen playlist with the current
permissions. If it needs another permission, hosts must reconnect once.

**Try it:** a simulated multi-round party with a slow team, an empty round and
a process restart. No unplanned silence, skipped picks or repeated songs.

## Phase 2. Host controls

1. **Playback:** pause, resume and skip. Pause freezes music and timers together.
   Skipping the last song goes to the playlist if the next round is not ready.
   A skipped song keeps its Likes and score.
2. **Selection:** add or remove time, choose or replace a vibe, and handle a
   missed vibe turn with the 30-second host window.
3. **People and songs:** remove a song, member or team, and reassign a captain.
4. **Overview:** what is playing, who is still picking, music left and estimated
   finish. Keep ending the party away from the playback buttons.
5. Let the host reopen the dashboard on another device by signing in with the
   same Spotify account.

**Try it:** run a party from a phone and recover from an idle team, an unwanted
song and a disconnected speaker.

## Phase 3. Phones that match regular Queuesome

Build these from the regular templates and share the common pieces. Regular
Queuesome's own screens must not change.

| Screen | Result |
| --- | --- |
| Lobby | Regular name badges and QR button, with the slim team header |
| Now playing | Large artwork with blur, song-colored text, vibe and Like in the play bar, action button attached, then people, code and Results along the bottom |
| Vibe | Regular colored cards and popup. The button nominates, and the captain confirms separately |
| Song | Regular search rows, artwork preview and Add to Queue, which adds a proposal for everyone |
| Team proposals | Regular song rows with upvotes. Only the captain sees Submit |
| Results | Regular Results and Total popup, showing fan and team scores |
| People | Regular Users table, grouped by team with captains marked |

**Try it:** compare each screen side by side at 390 x 844 and 320 x 568, with
long titles and the keyboard open.

## Phase 4. Remaining Live rules for the first test

1. Teammate upvotes, with the rules' tie-breaks at each deadline.
2. Spectators who join from the public QR and can Like songs.
3. Team and member limits, and closing registration for the event.
4. Team vote scores beside fan Likes on phones, host and TV. Rank by team score
   where the rules say so.
5. TV additions in its current style: team scores, gap music and pause.

**Try it:** compare scores with hand-worked examples for unequal teams,
spectators, inactive members and Twosomes.

## Phase 5. Staging test

**Before the window**

1. Pass all regular and Live tests, migration checks and CI.
2. Measure load with about 40 phones. Each now requests its screen every 0.75
   to 1.6 seconds, so this may need slowing down.
3. Confirm the new database changes work with the other engineer's version.
   Staging's database is shared, and restoring their code does not undo them.
4. Sign in to Heroku. Record the running version, settings and processes, and
   check the cost of running `liveclock`.

**During the window**

1. Pause other staging deployments. A push may replace the test version.
2. Deploy the new branch, turn on the Live and worker flags, and run one
   `liveclock`. Leave production alone.
3. Check the health pages and one regular Queuesome round.
4. Run the rehearsal.
5. End test parties and restore the recorded version, settings and processes.

**Rehearsal:** one host, a TV, three teams, a spectator and real Spotify.

1. Join by team code and QR. Reach a team limit, then close registration.
2. Play six rounds without refreshing any screen.
3. Miss a vibe turn and a song deadline.
4. Let a vibe run late. Check the 15-second cap and the 60-second song window.
   Skip the last song, hear the playlist, then hear the next round cut in.
5. Pick the same song on two teams and check both scores.
6. Pause, add time, remove a song and reassign a captain from the host's phone.
7. Close the host page for a round, then reopen it on another device.
8. Restart `liveclock` during a song, then disconnect and reconnect the speaker.
9. Finish the final round, hear the playlist under the standings, then end the
   party and compare totals on every screen.

The test passes when all nine steps work in one sitting without developer help.

## Still to settle

- **No vibes left:** the current build limits rounds to the vibes available.
  Keep that for the first test.
- **Real bar use:** the Live rules cover private parties and say Spotify cannot
  be played publicly by a business. A bar night needs a licensed music source.
