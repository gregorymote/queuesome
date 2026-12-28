# Queuesome Live

Working title. This draft records the agreed event rules for review.

## Event experience

Queuesome Live is an interactive music listening experience for private
parties and personal gatherings. Friends form teams and share one song per
team for each category. A shared TV shows the current category and song,
plus the previous category’s picks and results, including likes. The host
manages the event. Public business playback is outside the scope of Live.

## Design direction

Traditional Queuesome is the visual reference for Live. Someone who already
uses Queuesome should recognize the lobby, find a song, and Like a pick in
the same places on their phone. Keep the lowercase Righteous wordmark,
rounded black and white buttons, and familiar spacing and type hierarchy.

| Participant screen | Keep from traditional Queuesome | Add for Live |
| --- | --- | --- |
| Lobby | Party name, roster and QR access | Team name, captain and registration status |
| Song selection | Category prompt, search and artwork | Propose a song, upvote a teammate's pick and see the captain's submission |
| Now playing | Centered square artwork, title, artist and bottom playback bar | A compact prompt for the next selection while Likes remain accessible |
| Results | Results and Total tabs | Fan Likes and team scores side by side |

Use the same visual style for the host and TV, with layouts suited to
managing an event and reading across a room. Modernize through reusable
components, clearer feedback and accessibility improvements. Changes to
traditional Queuesome's screens need their own review.

The [two-MVP delivery plan](queuesome-live-plan.md) starts with a short
private session and expands it into the full experience described below.

## Agreed rules

### Host identity and venue profiles

- For the MVP, the host's identity is linked to their Spotify account.
  Participants and spectators can join without accounts.
- A host can save multiple venues (party locations). Each has a name, team codes,
  event templates, an active event, and past events with results.
- Venue branding, logo uploads, and storage of custom assets are out of scope.
  Generate printable QR codes on demand from the stored join links.

### Team registration and captaincy

- The host sets the maximum number of teams for the event. At capacity,
  guests can still join an existing team with room or participate as spectators.
- Hosts generate and manage team codes on the dashboard. Each code
  automatically gets a printable QR code containing a direct join link.
  Scanning it selects the team automatically. Guests can also scan the
  public event QR code and enter the short team code manually.
- A code issued directly to a group for one event is preapproved and
  expires at the end of that event.
- Reusable team codes resolve to the venue's current event. The host can
  optionally assign a code permanently to a table and leave its printed
  QR sign in place from week to week.
- The host dashboard shows which team codes are unused, awaiting approval,
  preapproved, or in play for the current event. Approval applies only to
  that event.
- The host can preapprove reusable team codes. Otherwise, the first use requests
  participation. The host can approve or deny requests from the dashboard
  while the event is running.
- Repeated uses of the same team code share one request and one team per
  event, even when several people join from separate phones.
- A public event link alone cannot create a team.
- The first participant to join names the team and becomes captain automatically.
  The captain can transfer the role to another member of the same team.
- If the captain is unavailable, the host can reassign the role to another
  team member from the roster. A disconnect alone does not transfer captaincy.
  Category and song submission timers and automatic fallbacks continue.

### Late arrivals and registration closure

- While registration is open, new teams can join during the event.
  A team joining mid-category participates starting in the next category,
  even if the current submission timer is still running.
- The host can close team registration at any time. Once closed, registration
  stays closed for the rest of that event.
- The host can set a maximum number of members per team for the event.
  Team size is unlimited by default.
- Individuals can join an existing team with room at any time using its QR
  code or team code, even after team registration closes. Joining an existing
  team requires no captain approval.

### Event category library

- The host dashboard shows all categories available for the event.
- The host can select a subset of Queuesome's premade categories and add
  custom categories of their own.
- A separate setting lets the host enable or disable custom category
  proposals from teams. Host-added categories remain available either way.
- Each listed category, whether premade or host-added, can be played only
  once per event. Played categories are excluded from manual and random picks.
- When enabled, “Create your own” remains available across rounds so teams
  can propose a new custom category each time.

### Category selection

- In the preferred format, teams take turns choosing the next category.
  Queuesome draws randomly from eligible teams that have yet to take a turn
  in the current cycle. A turn counts even if the team lets its timer expire.
- Once every eligible team has had a turn, a new cycle begins. The last team
  in the previous cycle cannot go first if another team is eligible.
- During the countdown, everyone on the choosing team can browse categories,
  propose them to teammates, and upvote proposals within the team.
- The captain can submit any proposed category, including their own,
  regardless of votes. The captain's submission locks in the category.
- If the captain hasn't submitted by the deadline, Queuesome selects the
  proposal with the most upvotes. It breaks ties randomly among the leaders.
  If nobody voted, it selects randomly from the team's proposals.
- If the team's timer expires with no proposals, the host gets a timed
  decision window. The host can choose a category manually, have Queuesome
  select one at random, or pass the selection turn to the next team.
- If the host's window expires without a decision, Queuesome selects a
  random category and starts song selection automatically.
- Alternatively, the host can select and order all categories before the
  event. Queuesome then follows that lineup without a team selection timer.

### Song selection

- Any team member can propose a song and vote on proposals within the team.
- Before the deadline, the captain can submit any team proposal, including
  their own, regardless of its vote count.
- If the captain has submitted a pick, the timer leaves it in place.
  Otherwise, the following rules apply automatically at the deadline.

| Team proposals | Outcome |
| --- | --- |
| One clear leader | Submit the highest-voted song. |
| Tie for first place | Randomly select among the tied leaders. |
| Proposals with no votes | Randomly select among all proposals. |
| No proposals | The team sits out the category and scores zero points. Members can still vote on other teams’ songs. |

### Opening round

- The host plays their own background playlist during registration and
  initial selections. The host starts the event when ready.
- In team-led events, Queuesome draws the first team to choose a category.
  In preplanned events, it opens the first category in the host's lineup.
  Teams then submit songs using the usual countdown and fallback rules.
  Playback begins once the first round's picks are settled.

### Playback and session planning

- The host sets a fixed playback duration per song. When two or more teams
  pick the same song in a category, it plays once as a Queuesome Twosome
  with extended playback. The maximum is the number of teams that submitted
  the song multiplied by the configured song duration. With 60-second picks,
  two matching teams get up to 120 seconds and three get up to 180 seconds.
  A Twosome uses the matching teams' existing time allocation.
- During playback, the next team chooses the upcoming category, then all
  teams pick songs for it while the current category's songs continue playing.
- Both selection windows adapt to the remaining playback time. Use a 30/70
  split as the fallback schedule. The choosing team's deadline falls 30% of
  the way through the round's projected playback, leaving 70% for song picks
  if the category locks at that deadline.
- As soon as the category locks, open song submissions for all eligible
  teams. An early choice gives teams all the extra time through the end
  of playback. Show a firm countdown only as each deadline approaches.
- If playback ends while the next category selection timer is running,
  show the completed category's results and cap the remaining selection
  time at 15 seconds. Keep any shorter deadline and apply the usual
  category selection fallbacks when it expires.
- If playback ends while the next round is still accepting song picks, the
  TV shows the completed category's results and a final countdown. Cap the
  remaining submission time at 15 seconds, preserving any shorter deadline.
  Apply the usual submission fallbacks when time runs out.
- The host dashboard estimates session length as song duration × expected
  teams × planned categories. Selection timers and results add no separate
  time to the estimate. Changing any input updates the preview immediately.
- Hosts can enter a target duration to see how many whole categories fit.
  Divide the target by the estimated playback time per category and round down.
- During the event, show the host an estimated finish time based on the
  current time and remaining playback. Update it as songs play, team counts
  change, and actual playback durations become known.
- The planned category count is independent of the size of the available
  category library. Hosts can plan the length of a team-led event before
  knowing which categories teams will choose.

### Audience and team voting

- Keep submitting teams anonymous on the TV and audience-facing screens
  until the category's results reveal. Then show which team submitted each
  song, including every matching team for a Queuesome Twosome.
- During playback, each person can give one Like to each eligible song.
  They can like multiple songs in the same round, including every eligible
  song. Like is the only voting option.
- Voting closes for each song as soon as its playback window ends,
  including any extended time for a Queuesome Twosome. Likes are final
  at that point.
- People at the venue can join as spectators and vote without joining a team.
- During playback, members cannot vote on their own team's pick for either
  score. For a Queuesome Twosome, this applies to every team that submitted
  the song.
- Track two results per song. The audience tally counts individual votes
  from team members and spectators. Each vote carries equal weight.
- For each eligible team, divide the number of members who liked the song
  by all registered members of that team, including inactive members.
  Average those percentages equally across eligible teams, including teams
  with zero likes. Exclude empty teams, submitting teams, and spectators
  from this calculation.
- Keep the scores independent. At the end of each category, reveal the
  audience and team results separately.
- Show a Queuesome Twosome's audience Likes during the round reveal.
  Every matching team earns zero toward both the cumulative fan vote and
  the cumulative team vote.

### Running event totals

- After each round, update two independent totals for each team. The fan
  total adds up audience Likes. The team vote total adds up each round's
  normalized team score in percentage points.
- Show both cumulative totals at the end of the event. The event can finish
  without declaring an overall winner.

### TV display and host dashboard (MVP)

- The host opens a standalone, fullscreen-ready audience webpage on a
  laptop. They can cast just that tab to a compatible TV or put the page
  on an extended display over HDMI.
- The host manages the same event privately from a phone or another laptop
  tab. The audience page updates independently as the host switches tabs.
  Only public event information appears on the TV.
- Show the public event QR code on the TV so guests can join as spectators
  or enter a team code.
- During playback, always show the current category, song, album art, and
  playback progress. A separate area alternates between the previous
  category's results and cumulative event standings once results exist.
  Both views show fan and team scores side by side.
  Rank the previous category's songs by normalized team score and the
  cumulative standings by total team score, highest first in both views.

### Reusable event templates

- Hosts can save an event's name, category library, playback duration,
  timers, and team limits. Templates can reference the venue's reusable
  team codes so multiple templates can use the same printed signs.
- Selecting **Start New Event** from a template creates a fresh event.
  Team code approvals, participants, submissions, and scores start fresh each
  time. Previous events' results stay separate.

### Live host controls

- Keep the dashboard focused on current playback, upcoming selections,
  active timers, estimated time remaining, and projected finish time.
  Surface decisions that need attention, such as a missed category turn.
- Make pause and resume easy to reach. Pausing freezes playback and all
  event timers together.
- Show controls in context. The host can skip the current song, adjust
  an active submission timer in either direction, override a category,
  or remove an inappropriate song from the submission list.
- Keep participant and team removal with the roster. Registration controls
  let the host open registration and close it permanently for the event.
- Keep ending the event early away from routine playback controls.
  Ending the event displays the final standings.

### Audio

- The preferred host experience follows traditional Queuesome. The host
  connects their Spotify account and selects one playback device for the
  room independently of the TV display.

## Spotify integration and scope

The project owner reports that Spotify approved the existing Queuesome
experience through its developer portal. Keep Spotify as the planned MVP
integration. Before rollout, compare the Live features with the use case
Spotify reviewed, including team submissions, voting, and cumulative scores.
Spotify's developer policy restricts games. How Spotify classifies Live
has yet to be confirmed.

Spotify playback is for personal, non-commercial use. Public playback
by a business is outside those terms, even if the host uses a personal
account. See [Spotify public use](https://support.spotify.com/us/article/spotify-public-commercial-use/)
and [Spotify Developer Policy](https://developer.spotify.com/policy).

## Future feature — interactive pre-party lobby

The host can put a warm-up category on the TV during registration. Anyone
joining can use their phone to submit songs for that category and vote on
the shared queue for free. Votes determine playback order, and the TV shows
the queue changing as people participate.

## Future feature — independent host accounts

Add Google sign-in and email authentication at the end of development.
Hosts can then connect Spotify separately for playback and retain access
to their existing venues, templates, team codes, and event history.

## Open decisions

- When to start each final countdown and what timers to use for the opening
  round, when there is no current playback to measure.
- How to handle a round with no song submissions, an exhausted category
  library, or a song with no eligible teams to score it.
- Whether the existing Spotify approval covers Live's added features.
