# Queuesome UI audit

The comparison gallery captures the baseline before this pass. Live now uses centered category cards, pans long titles, and shows the next selection alongside current playback. The TV places Spotify directly below the cover.

## What to carry forward

Traditional Queuesome gives the listener a clear next action and keeps settings, people and scores one tap away. Live already shares the form controls, badges, category card styling and playback bar. The largest remaining difference is how many jobs the host dashboard does at once.

**Recommended order**

1. **Host navigation.** Keep the dashboard mounted for Spotify and timing. Show Now, Teams and Settings as separate views. Make Open TV a secondary action. Show casting help when opening the display. Surface device problems in any view. Keep Finish party on the results screen and early ending behind confirmation.
2. **Participant actions.** Give each role one clear next action. Preserve a draft while browsing and surface the captain’s final decision separately. Show an explicit waiting state after submission.
3. **Consistency and accessibility.** Unify action order, button states, focus and errors. Keep motion optional. Recheck on physical phones with real keyboards, larger text, and a cast TV.

## Screen-by-screen comparison

| Screen | Traditional Queuesome | Live finding and recommendation |
| --- | --- | --- |
| Loading | The tape deck and two spinning reels identify the app. | Keep the deck on TV. Direct team links should open immediately. |
| Home | Start Sesh and Join Sesh are the main choices. | Live starts with a host form. Make the two roles clear on the Live entry page. Leave the existing homepage alone. |
| Tutorial and help | The index has an explainer and the tutorial walks through sample screens. | Use one short role-specific hint when someone first becomes captain. Avoid a blocking tour. |
| Host name and return | Sesh Name and Name are prominent. | Keep party name only and the same-session resume list. Use the same label sizing as Join. |
| Spotify and device | Set device explains the next action. The lobby shrinks device status to an icon. | Keep automatic detection, device name and the gray, red and green states. Collapse healthy status during play. Show reconnect only when required. |
| Team code | Room code and name share a form with inline validation. | The code determines whether a team needs a name. Keep lookup, autofocus the next field and show an invalid-code message adjacent to the code. |
| First join | The name field leads directly to joining. | Keep Team Name above Your Name. Show captain responsibilities before typing. The compact keyboard layout now keeps Join team visible in the short fixture. |
| QR join | A valid scan shows the destination and asks only for a name. | Keep the name-only flow and a quiet link for changing code. Use a consistent label style. |
| Participant lobby | The party title, member badges and code carry the screen. | Keep the badges, emoji picker and local QR. Avoid repeating a captain’s name in both the header and roster. Shorten the wrapping invite label to Invite plus code. |
| Host lobby | One start button and a secondary code button. | Open TV, Let’s Go and Create team code compete. Prioritize Connect, Create code or Start according to readiness. |
| Team management | Users has its own compact list. | Keep labeled codes, member counts and status. Use a dedicated Teams view with compact paged rows and the current Manage dialog. Show which teams have submitted without exposing their songs. |
| Settings and ending | Settings separates device, time and destructive actions. | Keep hosting alive while settings are open. Make early ending easy to find there. Keep the separate confirmation and preserve the music until an explicit stop or replacement. |
| Waiting for a vibe | The play screen displays one current action. | Naming the choosing team is clearer. Tell waiting teams what happens next. No fake action or extra timer for someone who cannot act. |
| Vibe selection | Colored cards, search and a description on selection. An older dropdown route also exists. | Keep paged cards and description. The 12-card traditional fixture measured 1,008 px high. Use search only if the available library grows. |
| Nomination and captain | A traditional pick is final. | Keep the distinct nomination and team confirmation. Before selection, several gray buttons still accept a tap. Disable them for real or reveal confirmation only after selection. |
| Song prompt | Pick a Song leads into search. | Keep Find a song for participants. Give a member who has yet to propose the primary button even when teammates have proposed. Keep final submission captain-only. |
| Song search | Category stays visible. Compact rows show art, title and muted artist. | Keep debounced Spotify search and the existing field. Adopt the lighter rows and hide redundant helper text during typing. Use Previous for paging so Back to team has one meaning. |
| Song preview | Artwork, selected song, primary Add to Queue, then Back. | Keep artwork and separate approval. Put Propose song above Change song and use the same order on vibe confirmation. Keep the query when changing. |
| Team proposals | No team approval step. | Preserve the highlighted choice, Your proposal and a separate Submit team pick. Long titles now pan. Page changes currently clear the checked option, so explicitly preserve drafts or signal the reset. |
| Pick submitted and late join | The play view removes obsolete actions. | Keep the submitted card. Say what happens next. On the last round avoid promising a next turn that cannot occur. |
| Listening and Like | Artwork, title, artist, bottom category and thumb. Long titles pan. | Keep the shared bar, reversible Like and progress. The new Live animation measures overflow and pauses at both ends. Prefer one quiet team identity line while listening. |
| Own pick and Twosome | Special artwork and an unavailable self-vote. | Keep the explicit own-pick message and original art. Explain shared credit once in results. |
| Previous results | Results and Total are available through a separate overlay. | Live exposes previous results during selection, then removes them during playback. Restore a small Results action during listening without interrupting the current track or vote. |
| Round results | Small artwork and a separate totals table. | Keep thumbnails and the two tabs. Reset to picks when a new round completes. Preserve the active tab through unrelated updates. |
| Final standings | Running totals stay separate from individual picks. | The local standings change opens on Fan totals with paged tabs per completed round for host and participant. Keep the TV rotation limited to the latest round. |
| TV lobby, prompts, playback and reveal | The original deck, display font and album treatment provide the visual reference. | Keep the public QR separate from private team invites. Keep the centered footer and slower results rotation. Long titles now pan at display size. Recheck real-world readability from across a room. |

## Measurements and boundaries

Chrome rendered 21 traditional states and 41 Live phone states at 320 × 568 and 390 × 844, plus five TV states at 1280 × 720. Synthetic contexts used the local templates, sample music, a placeholder reel image and an eight-team host fixture. Dialog screenshots include the underlying page. Some stress cases use repeated long titles. Keyboard space was simulated by reducing viewport height. Separate motion checks covered 1024, 1280 and 1920 pixel TV widths.

| Check | Before | Local follow-up |
| --- | --- | --- |
| Captain with long titles, 320 × 568 | Submit ended at y=648 | y=505 |
| Member with long titles, 320 × 568 | Find a song ended at y=665 | y=554 |
| First join, 320 × 330 | Join team ended at y=387 | y=251 |
| Host playing with eight teams | End party early ended at y=1,976 | Open |
| Host round results at 390 × 844 | Finish party ended at y=864 | Open |

The comparison includes the pending final standings work. The app’s current host and participant screens differ from the staging release. The audit covers the music experience, including its secondary settings and help routes. Spot, blog, admin, archived templates and provider-owned authorization screens are outside this comparison. Both About and Tutorial currently render the tutorial. The older auth and search-results templates have no direct active render in the reviewed routes.

External scripts, real playback, remote QR generation and guided-tour dependencies were isolated for the captures. Some traditional icons and tour overlays are absent. The traditional results modal was opened directly for layout inspection. The main phone captures used Chrome at phone dimensions, with separate mobile emulation for keyboard and long-title cases. These screens establish layout behavior, not live Spotify, iOS or Chromecast compatibility.
