# Queuesome Live feedback review

This review covers the personal-party rehearsal on the Live feature branch. The traditional homepage stays unchanged. The original experience supplies the category library and draw, form styles, lobby badges, category card styling, emoji choices, search input, playback bar and Like interaction. Team proposals and captain confirmation are specific to Live.

## Current rehearsal

| Request | Behavior to check |
| --- | --- |
| Host setup and return | Name a party, resume from Live in the same browser session, open a separate TV tab and cast only that tab. The host keeps the dashboard active unless the Live worker is enabled for Spotify. |
| Spotify readiness | Authorize with the host account. The device card updates automatically, blocks start without an active device and offers reconnect when authorization fails. Sample music is a development option. |
| Team management | Create a code, add or edit a private label, view membership, open its QR from Manage, remove an unused code or close and reopen joining. Unused codes do not take turns or block playback. |
| Join and invite | First person enters Team Name then Your Name and becomes captain. Others scan the team's QR and enter their name. A team can change its random emoji. The public TV QR opens general joining without sharing a team code. |
| Vibe | The system draws a team and offers library cards. One nomination per member. The captain can choose any nomination and confirms separately. The second round goes to another eligible team when possible and excludes the previous vibe. |
| Songs | Search as you type. Preview or change a choice before proposing it. Each person gets one proposal. Only the captain submits the team pick. Live uses scoped signed Spotify results without creating legacy search rows. |
| Pacing | Five minutes for the vibe and ten for songs. Selection advances early. On timeout use a nominated or available vibe and a proposed song per team, skipping teams without one. Playback starts automatically. Late teams enter the next draw. |
| Listening | Matching picks play once, capped at the combined allowance and 180 seconds. Their shared pick adds zero to the running total. Like multiple eligible tracks, undo a Like during playback and never vote for your own team's song. Voting closes on time. The last Spotify track can continue until the next queue or its natural end. |
| TV | Animated reel pair, linked original artwork with a color glow, centered category, separated QR, current action, last round thumbnails and cumulative fan totals. The side panel changes every 12 seconds. |
| Phones | Short lists, separate nomination and confirmation steps, highlighted picks, bottom playback controls, and previous results opened separately. See the [rehearsal steps](live-rehearsal.md). |

## Still open

- Verify on a real phone and cast display with an authorized Spotify account. Check background tab timing, keyboard behavior, device changes, playback restrictions, album artwork and the multi-round handoff. The local sample and mocked device tests cannot verify these.
- This rehearsal has configurable rounds with overlapping selection and playback and event-specific codes. Later work includes reusable printable codes, registration limits and closure, captain transfer, spectators, proposal upvotes and normalized team scores alongside fan totals.
- Later hosting work includes custom pools, optional preselection, host intervention on missed turns, dynamic 30/70 selection windows, live duration estimates, moderation and saved setups.
- The interactive pre-party jukebox and independent accounts are separate follow-ups. Casting currently uses the browser's tab sharing. No native receiver, venue branding uploads or paid infrastructure are required for this rehearsal.
