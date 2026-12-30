# Calisthenics workout system: plan

Status: proposal, nothing built yet. Research done 2026-12-30.

## 1. What we are building

A phone-first web app that you install to the home screen. It has four parts:

1. **Library**: calisthenics drills with muscles, level, equipment, explanation, pictures and video.
2. **Builder**: assemble drills into a workout and see live which body parts it hits.
3. **Player**: runs the workout. Holds and rests get a timer; rep drills show the target for your stage.
   Every set is logged as done, partial or skipped.
4. **Sharing**: any workout has a link that opens without an account and can be copied.

Spotify is controlled from inside the player, so you never leave the timer to change music.

**Not in v1:** social feed, coaching/AI-generated plans, wearables, app-store release, payments.

## 2. What the research changed

| Finding | Effect on the plan |
|---|---|
| The best open dataset, [free-exercise-db](https://github.com/yuhonas/free-exercise-db), has 897 exercises. 191 are "body only", and 79 of those are stretches. It has no planche, front/back lever, L-sit, or bodyweight pistol squat. | Use it as seed text for the basics. We curate the skills and progressions ourselves. |
| Its text is public domain, but its README says **not** to assume that for the images. | Do not ship its images. Use our own clips, clearly licensed media, or links. |
| Spotify limits a non-commercial ("development mode") app to **5 allow-listed users**, and the app owner needs Premium. Lifting the cap reportedly requires a registered business with 250,000 monthly users. | Sharing workouts must never depend on Spotify. Spotify is an optional add-on for you and up to 4 others. |
| Spotify's developer policy forbids overlapping its audio with other audio, and synchronising it with visual media. | Beeps on top of connected Spotify music are a policy problem, not just a technical one. See section 6. |
| On iPhone, web apps have had bugs with sound and with keeping the screen on (screen fix reported in iOS 18.4, sound fix reported but disputed in 26.2). A web page may also silence music from another app when it makes a sound. | This is the largest technical risk, so it gets tested on your real phone **before** we build the app. |

Not verified: Spotify's docs site is blocked from the build environment, so these Spotify facts come from
search extracts and news coverage. In particular, I have not confirmed that play/pause/skip still work for
development-mode apps. Milestone 0 tests that directly.

## 3. Data model

The key decision is separating **what a drill is**, **what you planned**, and **what you did**.
Editing a drill or workout later must never rewrite your history.

**Drill**
- Identity: name, aliases, owner, visibility (private / link / public), source and licence
- Classification: movement pattern (push, pull, squat, hinge, core, skill, mobility), level 1–10, equipment, tags
- Measurement: `reps` or `hold` (seconds); one-sided or two-sided; optional added weight or band
- Muscles: list of muscle + role (primary / secondary)
- Explanation: setup, steps, cues, common mistakes, safety notes (all formatted text)
- Media: ordered list of image / short clip / external video, each with caption, credit and licence

**Progression**: an ordered ladder of drills, for example
tuck front lever → advanced tuck → one-leg → straddle → full.
Each step has a starting target and a "ready to move on" target, such as 3 × 5 s → 3 × 15 s.

**My stage**: which step of each ladder you are on. This is what tells the player how many reps to ask for.

**Workout**: ordered blocks. A block is straight sets, a superset, or a circuit. Each item has a drill,
sets, a target, and rest. The target is either fixed ("8 reps") or "from my stage", so a shared workout
adapts to whoever opens it. Each save creates a version.

**Session**: a frozen copy of the workout version, plus one row per set: planned amount, actual amount,
status (done / partial / skipped), effort 1–10, note, timestamp.

**Share link**: random unguessable token pointing at a workout, which can be revoked. Any private drill used
in the workout, media included, becomes visible through that link; the app says so before sharing.

## 4. Body-part view

Score = **effective sets per muscle**: each set counts 1 for primary muscles and 0.5 for secondary.
This compares reps and holds on one scale without pretending to be more precise than it is.

Example:

| Item | Sets | Primary | Secondary |
|---|---|---|---|
| Pull-up, 6 reps | 4 | lats | biceps, middle back |
| Push-up, 12 reps | 3 | chest | triceps, shoulders |
| Hollow hold, 30 s | 3 | abs | none |

Result: lats 4, chest 3, abs 3, biceps 2, middle back 2, triceps 1.5, shoulders 1.5, **legs 0**.

Shown as a front/back body map plus a list, updating as you build. It also points out gaps ("no legs").
The same calculation over logged sets gives your weekly totals, using what you did rather than what you planned.

## 5. Workout player

One screen, large type, usable with sweaty hands at arm's length.

- **Hold:** 5 s get-ready → countdown → tap if you dropped early; the actual time is logged.
- **Reps:** shows "8 reps" and the cue. **Done** logs the target; +/− corrects it.
- **Rest:** starts automatically, shows what is next, with +15 s and skip.
- **Always available:** pause, undo last set, skip drill, swap for an easier or harder step, view demo.
- **Finish:** planned vs. done, skipped items, effort, notes. If you met the target on every set in
  two sessions in a row, it *suggests* moving up a stage. You decide.

Rules that make it dependable:
- Timers are calculated from clock time, not by counting ticks, so a locked screen cannot make them drift.
- Each set is saved on the phone immediately. A crash, refresh or lost signal resumes at the same set.
- The whole session works offline and syncs later.
- The screen is kept on. If the app goes to the background, sound cannot be guaranteed, so on return it
  shows the correct state, including "rest ended 0:20 ago".

## 6. Spotify

**Approach:** your normal Spotify app plays the music and our player is a remote control: current track,
play/pause, next, choose playlist. A workout can remember a playlist. Login uses Spotify's browser flow (PKCE),
which needs no secret on a server.

**Cues and music:** because of the overlap rule, the default when Spotify is connected is
*pause → cue → resume*, plus a full-screen colour change. Milestone 0 measures whether this is quick enough to
feel right. If it is not, connected mode uses visual cues only.

**Without connecting:** start any music app yourself and use the timer alongside it. This also serves everyone
beyond the 5-user cap, provided the phone lets both sounds play (also tested in milestone 0).

**Demo video** is muted and never tied to the music. External video lives on the drill page, not in the running
timer, since playing it would take over the phone's audio.

## 7. Technology

| Part | Choice | Why |
|---|---|---|
| App | TypeScript, React, Vite, installable web app | One codebase for iPhone, Android and desktop; a share link just opens |
| On-device data | IndexedDB with a sync queue | Works offline; no lost sets |
| Backend | Supabase (Postgres, login, file storage) | Relational data fits; per-row access rules cover private/shared; can be self-hosted |
| Drill content | Files in the repo, validated and loaded into the database | Reviewable, versioned, importable from Excel/CSV |
| Tests | Unit tests for timer and muscle maths; browser tests for whole workouts | These are the parts that must not break |

**Fallback:** if milestone 0 fails on your phone, wrap the same code as a native app with Capacitor. That fixes
background alerts, but on iPhone it needs a paid Apple developer account and a Mac or cloud build.

This should be its own repository, since it has nothing in common with the memory project.

## 8. Milestones

Each one ends with something you can use on your phone.

| # | Deliverable | Done when |
|---|---|---|
| 0 | **Phone test page**: timer, cue sound, screen-on, Spotify login and controls | On your phone: a 10-minute timer is accurate, cues are noticeable, music resumes, play/pause/skip work. Decides web vs. native. |
| 1 | **Library + builder**: 40 curated drills, search and filters, body map | You build your real workout and the muscle totals match a hand calculation |
| 2 | **Player + logging** | You finish a full workout in flight mode; killing the app mid-set loses nothing |
| 3 | **Accounts + sharing** | A friend opens your link with no account, then signs in and saves a copy; another user cannot read your private data |
| 4 | **Spotify in the player** | A full workout without leaving the app; everything still works with Spotify disconnected |
| 5 | **Progressions + history**: stages, weekly muscle totals, about 100 drills, Excel/CSV import, media upload | Your stage sets the targets; your spreadsheet imports with an error report for bad rows |

The full data model exists from milestone 1, so stages, media and sharing do not force a rewrite later.

## 9. Main risks

| Risk | Response |
|---|---|
| Phone sound/background limits | Milestone 0 first; native wrapper as fallback |
| Spotify changes its rules again | Isolated add-on; nothing else depends on it |
| Drill content is the slowest part, and wrong advice can injure | Start with 40, mark each as draft or reviewed; you check the ones you train |
| Media copyright | Licence and credit are required fields; nothing publishes without them |

## 10. Decisions needed

1. **Phone:** iPhone or Android? Sets how hard milestone 0 is.
2. **Audience:** a few friends, or the public? Public means moderation, and most users without Spotify.
3. **Your Excel:** not found in the connected Drive or this repo. Send it if its drills or columns should shape the library.
4. **Repository:** OK to create a new private one for this?

## Sources

- [free-exercise-db](https://github.com/yuhonas/free-exercise-db) (counts computed from its data file)
- [TechCrunch: Spotify developer mode changes](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/)
- [Spotify February 2026 migration guide](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide), [Developer Policy](https://developer.spotify.com/policy)
- [Spotify API access in 2026](https://vorplabs.com/agent-tools/spotify-cli) (extended-quota requirements, secondary)
- WebKit bugs: [screen wake lock](https://bugs.webkit.org/show_bug.cgi?id=254545), [web app sound](https://bugs.webkit.org/show_bug.cgi?id=291892), [mixing with other apps](https://bugs.webkit.org/show_bug.cgi?id=264473)
