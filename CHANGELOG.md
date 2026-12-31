# Changelog

All notable changes to Queuesome are documented here. The project follows
Semantic Versioning once releases resume.

## Unreleased

### Added

- Redraw the home page opening so tape runs smoothly off both reels into the
  artwork and the menu appears without a page reload. Tap or press a key to skip.
  Reduced-motion settings go straight to the menu.
- Keep Live music going between rounds. Picking deadlines follow the music left,
  the last song plays out, then the host's Spotify playlist fills any gap.
- Set the song length, first-round timers and gap playlist when creating a Live
  party. Reveal a Live Twosome partway through its song.
- Let the Live host page take over if the background worker stops, and avoid
  restarting a song when Spotify's response is lost.

- Choose the number of Live rounds, rotate category selection fairly and queue
  several rounds ahead. Add an opt-in staging worker for independent playback.
- Let teams choose the next Live vibe and songs during playback. Use traditional
  category cards, page phone standings, pan long titles and center the Spotify
  icon below the TV cover.
- Manage Live team codes with private host labels and member counts. Remove
  unused codes or close and reopen joining without losing team history.
- Share team-specific lobby QR invites, pick a team emoji and allow one
  category and song nomination per member per round. Captains confirm picks
  separately. Show artwork in results and let listeners undo a Like while
  its voting window is open. Automatically hand off to the next team without
  pausing Spotify between rounds.
- Show a QR code from team management. Page through vibe cards and song
  results on phones, preview a proposal and switch between picks and totals.

- Add name-only Live setup, a session-owned host page and a read-only TV
  display at `/live/`. Enable with `QUEUESOME_LIVE_ENABLED=true`.
  The feature defaults to off. Migrations create Live-only tables.
- Hosts can issue event team codes. Guests join at `/live/join/`, name their
  team on first use and see an updating roster with the captain identified.
- Show Team Name only when a code needs a name. Returning hosts can
  reopen their dashboards from Live in the same session.

- Starting Live draws a team to curate the first vibe from the traditional
  category library. Teammates propose privately and the captain chooses.
  The host, participant and TV screens update automatically.

- Live teams can search as they type and propose picks privately. Captains
  submit a pick from the same screen. Allow five minutes for the vibe and
  ten for songs, starting playback as soon as every team submits. The TV shows joined teams and anonymous progress.

- Run two timed rounds with automatic playback, Likes, duplicate picks,
  round results and cumulative fan totals. A Live host card checks the active Spotify
  device automatically. Local development also supports a synthesized rehearsal catalog.

- Add a fullscreen audience display with animated Queuesome reels, team
  rosters, timers, playback progress, rotating picks and fan standings.
  Show a large join QR in the lobby and a smaller one throughout the party
  on non-loopback hosts.

### Security

- Update Django, Pillow, certifi, and urllib3 to address published advisories.

### Changed

- Split direct dependencies into `requirements.in` and fully pinned every
  transitive production dependency in the Heroku/CI deployment lock.

## [0.1.0] - 2026-09-12

- Give the main homepage a unique route name so rejected party and game access
  cannot redirect into another app with a colliding `index` route.

- Add database-aware readiness and database-independent liveness endpoints plus
  validated stdout logging configuration.

- Align background-task primary keys with its published migrations and check all
  installed applications for migration drift in CI.

- Bound and validate Spotify artwork downloads, restrict their source hosts, and
  stop deriving temporary file paths from remote URLs.

- Restrict Spot the Fly studio data APIs to superusers and require CSRF-protected
  POST requests for gameplay mutations.

### Added

- Documented the trunk-based branching, Heroku promotion, and release strategy.
- Added a phased modernization roadmap and acceptance criteria.
- Added a Docker Compose PostgreSQL development service and documented the
  environment-based local setup.
- Added GitHub Actions checks for dependencies, Django configuration, migration
  drift, fresh migrations, static collection, and tests on Python 3.13.
- Added smoke coverage for resolving and rendering the public start page.
- Added a Heroku release phase for applying database migrations and a CI check
  for staging-grade Django deployment settings.

### Changed

- Established `stage` as the integration and staging-deployment branch, with
  production releases promoted from tested staging builds.
- Updated the GitHub Actions runtime dependencies to their Node.js 24 versions.
- Restricted party mutations to active session members, required host access
  for game administration, and converted device, like, and search mutations to
  CSRF-protected POST requests.
- Bound Spotify authorization callbacks to one-time session state, validated
  callback parameters, and deferred party creation until token exchange succeeds.
- Enforced unique active party codes and session memberships, safely retried
  code collisions, and hardened missing and inactive join-code handling.
- Serialized party starts and song picks, made repeated submissions idempotent,
  and rejected song results that do not belong to the submitting member.
- Serialized category transitions, restricted library selections to choices
  offered to the current leader, and made replayed selections harmless.
- Completed song selection atomically when all remaining members have picked,
  and claimed playback before starting a worker to prevent duplicate runners.
- Updated Pillow, Requests, and Spotipy to patched releases and added image and
  OAuth integration compatibility coverage.
- Added rotatable authenticated encryption for stored Spotify token payloads
  and one-time state validation to the studio administrator OAuth flow.
- Declared a cost-neutral, scale-zero game worker process and added a validated
  execution switch while retaining the existing web-thread default.
- Reserved an ignored local agent-harness directory and ignored common local
  secret, coverage, test, type-check, and lint artifacts.
- Reduced the production dependency manifest to direct dependencies, replaced
  the archived background-task fork with its maintained upstream package, and
  aligned infrastructure packages with Python 3.13 and Django 5.2.
- Removed an unused direct SciPy import; scikit-learn continues to install the
  compatible SciPy runtime it requires.
- Replaced runtime SVG rendering with Pillow-based recoloring of the existing
  fly mask, removing Queuesome's native Cairo system-library dependency.
- Replaced hard-coded deployment modes, production hosts, URLs, and credentials
  with validated environment-based Django settings.
- Updated static and media configuration for Django 5 and enabled secure cookie,
  HTTPS redirect, proxy SSL, and configurable HSTS settings outside development.
