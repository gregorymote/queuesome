# Queuesome Live technical design and delivery plan

The [product spec](queuesome-live.md) describes the full experience.
Deliver it in two playable MVPs. The first tests whether people enjoy a
complete session and can follow it across devices. The second tests whether
a host can run a whole night without developer help. The scope split below
is proposed for review.

## MVP 1 — Run a two-round house party

**Branch** `feature/live-01-house-party`

A host, two teams and a shared screen can finish a short session together.
Include the TV and audible playback from the first playtest.

- The host creates a private event, chooses two categories in advance,
  issues one event-only code per team and opens a read-only TV link.
  Provide start, next round and end controls.
- Friends join by code on familiar Queuesome phone screens. The first
  member is captain. Members can propose tracks privately and the captain
  submits one. At timeout, pick a random proposal if available, otherwise
  sit out the round. No team upvotes yet.
- Play the picks sequentially on one host device with a fixed duration.
  Start with a small searchable set of cleared test tracks and a host
  browser player. Keep a simulated clock for automated tests. Test Spotify
  search and playback on a real device once the approval scope is verified.
- Show category, artwork, track and progress on the TV. Allow one Like
  per person per eligible song during playback. Hide submitters until
  reveal. Show round Likes and running fan totals. For matching picks,
  play once, block both teams' self-votes and apply the Twosome scoring rule.
- Keep selection and playback sequential for this trial. Use the results
  screen to let the host start round two. Save current state across refreshes.

**First rehearsal** — Use one host tab, a TV tab and three phones. Join two
phones to one team and the third to another. Submit different tracks and
confirm that the room hears one stream. Like the other team's pick, attempt
a self-vote and refresh a phone. Verify the reveal and totals. In round two,
let a captain time out with a proposal. Finish the event and compare the
totals across screens.

**Ready to integrate** when the group completes both rounds without manual
refreshes to advance state, duplicate audio, lost picks or developer intervention.
Record where people needed prompting and adjust the flow before expanding it.
Sample audio proves the interaction and timing only. Record provider playback
as unverified until a real device completes the same rehearsal.

## MVP 2 — Host a full night

**Branch** `feature/live-02-full-night`, created after MVP 1 merges into the epic.

Keep the first session playable as each capability lands. Preview the same
branch at each checkpoint below. These are test runs within one MVP.

| Checkpoint | Add to the working session | Rehearse on staging |
| --- | --- | --- |
| Joining a larger party | Saved locations, printable and reusable QR codes, approvals, team and member limits, registration closure, spectators and captain transfers | Scan the same code simultaneously, close registration, join an existing team and reassign a disconnected captain. |
| Keeping the music moving | Spotify host and device integration if still pending, category library, fair rotation, internal upvotes, timed fallbacks, overlapping selection, extended Twosomes and live time estimates | Run consecutive rounds with a missed turn, early category lock, duplicate pick and shortened playback. Verify the 30/70 schedule and 15-second caps. |
| Following the results | Normalized team scores alongside fan Likes, separate reveals and the rotating TV standings | Compare unequal teams and spectator Likes against hand-calculated scores. Check anonymity and cumulative Twosome exclusions. |
| Running another night | Contextual host controls, moderation, pause and recovery, templates and history | Interrupt playback, reconnect the host, resume once, then start a fresh event with the same QR signs and no inherited scores. |

**Ready for the release PR** when a host completes a full private event with
the intended playback integration, multiple teams, a spectator and a separate
TV. Repeat MVP 1, check load and recovery, and rehearse restoring staging.
Resolve the product spec's open timing and scoring cases before release.
Keep the optional interactive lobby and independent host accounts in the
future backlog as agreed.

## Branches and integration

1. The planning PR from `codex/queuesome-live-spec` targets the epic.
   Start each MVP branch from the latest integrated epic. Push tested
   increments to the same branch for preview throughout its draft PR.
2. Open a draft PR into `epic/queuesome-live`. Run CI and local checks,
   then preview the MVP before merging. Record the tested commit, steps,
   expected results and observations on the PR. Retest after changes.
3. After review and green checks, merge into the epic. Check CI on the
   merged commit and preview the combined experience. Delete the MVP
   branch after integration. Bring unrelated fixes from `stage` into the
   epic through a sync PR before further testing.
4. When Live is ready, open the release PR from the epic into `stage`.
   Test the resulting stage build again before normal pipeline promotion.
   Routine fixes continue to target `stage` throughout development.

## Shared staging preview

Keep automatic deployment tied to `stage`. Use the existing
`q-it-up-staging` app for one preview at a time. No Review App, new
database or additional dyno is required for this workflow.

1. Coordinate a test window. Check for pending deploys and record the
   current staging release and commit. Pause production promotions during
   previews. A successful automatic stage deploy can replace a preview.
2. Review migrations before deploying. The release command runs migrations
   on the shared staging database. Use additive changes compatible with
   the old code. Redeploying a branch does not undo migrations or data.
   Use disposable test events and isolate Live tasks from traditional tasks.
3. In the staging app's **Deploy** tab, use **Manual deploy** to select
   the MVP branch or `epic/queuesome-live`, then **Deploy Branch**.
   Verify the deployed commit in Activity. Once implemented, enable Live
   only in the intended test environment. Keep production disabled.
4. Check `/health/live`, `/health/ready` and traditional Queuesome, then
   run the cumulative checks below. Verify the commit again if behavior
   changes. A new MVP or epic push needs another manual deployment.
5. Stop preview playback and pending Live work. Restore any temporary
   settings and manually deploy the latest green `stage` if necessary.
   Verify the running release came from the expected `stage` commit,
   repeat health and traditional smoke checks, then resume promotions.
   If the source is uncertain, keep promotions paused.

See [Heroku GitHub integration](https://devcenter.heroku.com/articles/github-integration).

## Feedback during each MVP

Use a resettable local event with short timers for quick checks. On staging,
show the build identifier in diagnostics, repeat the working session on real
devices after each increment and log delays, stale state or duplicates on
the draft PR. Add automated regression tests for failures. Keep test helpers
out of production.

## Participant design review

Start with [the shared header](../../queue_it_up/templates/base.html),
[existing styles](../../static/css/base.css) and the traditional
[lobby](../../game/templates/game/lobby.html),
[song picker](../../game/templates/game/pick_song.html) and
[playback screen](../../game/templates/game/play.html).

Build a mobile preview with sample data before wiring up the participant
flows. Compare matching screens side by side at the same phone width.
Review the lobby, search with the keyboard open, playback during the next
selection, and results. Check long titles, large text and narrow screens.
Make sure a participant can distinguish a private team upvote from a Like
for the song playing now. Only captains see the final submit action.

Reuse existing presentation where practical. Keep new styles scoped to Live
and extract shared components only after checking both experiences. Avoid
loading traditional playback scripts or polling endpoints in the preview.

## Application boundaries

- Add a Django app under `/live/` with its own templates, routes and models.
  Default `QUEUESOME_LIVE_ENABLED` to off. Hide entry points and return 404
  for disabled routes. Leave existing parties and their URLs unchanged.
- Bind test events to the host session. For saved locations, use a stable
  Spotify account identifier for ownership. Keep credentials
  server-side. Check ownership on every host action. Guest sessions identify
  event members or spectators. Team codes grant access to the join flow only.
  Give the TV a separate read-only view that excludes private proposals,
  host controls and unrevealed submitters.
- Store reusable codes and templates with a saved location. Store approvals,
  teams, memberships, rounds, proposals, picks and Likes per event. Enforce
  one team per event and code, one pick per team and round, and one Like per
  listener and playback item. Resolve simultaneous joins in a transaction
  so only one first member becomes captain.
- Track current playback and next-round selection separately. Persist
  deadlines and paused time. Clients render countdowns from server time.
  Validate deadlines on writes and make repeated transitions harmless.
  Test skips, pauses, early playback endings and worker restarts with a
  controlled clock. Reconcile device state before retrying playback.
- Start with polling for public and private state. Measure request volume
  on staging before changing infrastructure. Confirm the deployed task
  backend before scheduling timed work. No paid capacity changes are planned.
