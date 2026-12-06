# T6: why the demo1_di.wav preview "did not finish" (diagnosis, code reading only)

Recorded 2026-12-06 by Claude Code. No dashboard, render or LLM was run; no existing file was changed.
Run: `20261203-205441-i-want-something-a-1f20` (P4, session 2). Reviewer report: after clicking
"Preview sound before accept" with `demo1_di.wav`, the page looked stuck for hours.

## Timeline from the files (times -08:00, 2026-12-03 unless noted)

| Time | Event | Source |
|---|---|---|
| 20:55:33 | Review #2 pause 1 (design step 3) | run file, step `at` |
| 20:56:00-20:56:14 | The only `demo1_di.wav` render (13.3 s) | runs/sims/20261203-205600-34fb23, worker log line 2 |
| 20:56:14 - 23:05 | Nothing: no render, no run step, no sim | runs/sims, run file |
| 23:05:43 | First `synthetic_plucks.wav` preview (still step 3) | runs/sims, runs/audio/.../synthetic_plucks |
| 23:07:36 | Feedback 1 | run file |

So the reviewer waited about 2 h 09 min, then switched the clip, previewed with synthetic_plucks and went on.
The synthetic preview at 23:05 was accepted by the backend, so **no lock was held by then** (a held lock makes
the Preview button disabled and the action raise `Busy`). There is no lock file now. The worker log
(`logs/worker-<run_id>.log`) has no traceback, only the scipy warning and the normal result line.

## The likely cause: the page decides "still rendering" and "refresh again" from two different looks at the lock

How the page works while a render runs (dashboard/app.py):
- Line 168: `BUSY = actions.active(STORE)` - first look at the lock, at the top of each page run.
- Lines 120-121 and 247-249: if this run holds the lock, the page draws "Rendering the demo sound ... this page
  refreshes every 2 s" and "Rendering demo sound…" instead of the player.
- Line 450 -> lines 160-165 `refresh_while_working`: calls `actions.active(STORE)` **again** (second look);
  only if the lock is still held does it wait 2 s and re-run the page.

The worker removes the lock as its last act, after the WAV files and meta.json are written
(pedal_agent/actions.py:156-163, `work_audio` -> `finally: _release`). If that removal happens **between the
first and the second look** (i.e. while the page is drawing itself: schematics, charts, two `tasklist` calls in
`_alive`, actions.py:52-57), the page has already drawn "Rendering…", and then decides not to refresh. Nothing
re-runs a Streamlit page by itself after that, so the page stays on "Rendering … refreshes every 2 s" forever,
until the user touches a widget. The files are complete and correct the whole time.

- Evidence for: render finished at 20:56:14 but nothing happened for 2 h; the stuck view is exactly what the
  reviewer describes; changing the clip selector (a widget) re-runs the page, which matches "switched to
  synthetic_plucks and it worked"; the lock was free by 23:05; no worker error.
- Why synthetic_plucks worked: the race is a matter of timing at each finish. Chance per render is roughly
  (page drawing time) / (page drawing time + 2 s sleep); it does not depend on the clip. 3 of 4 renders did
  not hit it. Nothing in demo1_di.wav makes it more likely.
- Not determined: the page's drawing time (not logged), and which dashboard tab (8501 or 8502) the reviewer
  watched. The same freeze can happen with "Agent working…" for agent runs (same code path, line 250-253).
- **Verdict: likely** (a real code defect that produces exactly the reported symptom; not proven to be what
  happened, since the page's state at 20:56 was not recorded).

## Other hypotheses

| # | Hypothesis | Code | Evidence | Verdict |
|---|---|---|---|---|
| 1 | 48 kHz vs 44.1 kHz breaks the cache check | audio.py:135-149 (`_key` has no sample rate); 95-115 accepts both rates | meta.json has fs 48000 and all key fields match | ruled out |
| 2 | scipy "Chunk not understood" warning stops the render | audio.py:97 | only a warning; log line 2 shows the finished result right after it | ruled out |
| 3 | Clip name vs stem mismatch | audio.py:131-132 (folder = stem), 138 (meta = name) | same rule for every clip; synthetic works | ruled out |
| 4 | Clip SHA-256 changed | audio.py:138 | meta clip_sha256 fb60f5c9… = file now = review_clip at creation; file last changed 20:41, before the run | ruled out |
| 5 | Cache check `rendered()` says "not current" so page shows the button again | audio.py:141-149 | any second click would re-render (log shows none) or be skipped as current; the reviewer reports waiting, not a button | ruled out as main cause |
| 6 | Lock stuck for hours (stale lock, never released) | actions.py:65-78, 99-105, 156-163 | synthetic preview at 23:05 got the lock; no traceback from `_release` in the log; no lock file now | ruled out |
| 7 | Exception in the worker after files were written | actions.py:156-163 | stderr goes to the worker log (actions.py:123); no traceback | ruled out |
| 8 | `st.cache_data(ttl=30)` serves stale state | app.py:65-69 | only the run list is cached; the run file (data.py:106) and the lock are read fresh each page run | ruled out |
| 9 | Second dashboard (8501) deletes the live lock | actions.py:72-77 with 91-96 (`write_text` is not atomic) | if 8501 read the lock during the brief rewrite in `_set_pid` it would see broken JSON, treat it as stale and delete it; the page then stops refreshing early (same frozen view, or the button). Needs 8501 to run a page at that exact moment; no record either way | possible, unlikely |
| 10 | Windows file-in-use error when deleting the lock while the other dashboard reads it | actions.py:77, 103 (only FileNotFound/JSON errors caught) | would print a traceback in the worker log (none) or a red error on the page (not reported) | unlikely |
| 11 | Reviewer clicked in one tab and watched the other dashboard's tab | app.py:160-165 (a tab only refreshes itself if it is already looping) | which port each action came from is not recorded | possible, not determined |
| 12 | Page script error after "Rendering…" is drawn (also stops the refresh) | app.py:250-450 | Streamlit output is not logged; reviewer did not report a red error box | not determined |

## Proposed fix (not applied)

1. Refresh from the same look at the lock that the page drew (removes the race; the page always re-runs once
   more after showing "Rendering…", and that run finds no lock and shows the player):

```python
def refresh_while_working() -> None:
    """Re-run the page every REFRESH_S while it shows this run as working (same lock reading as what it drew)."""
    if working:                       # set from BUSY at the top of this page run; do not read the lock again
        time.sleep(REFRESH_S)
        st.rerun()
```
   (two call sites, lines 287 and 450; `working` is defined at line 243, before both.)

2. Make the lock safer with two dashboards: write the lock atomically (write a temp file, then `os.replace`)
   in `_set_pid`, and in `active()` treat unreadable JSON as "starting" for the 60 s grace period instead of
   deleting it at once; catch `PermissionError` in `_release` and `active` (retry once).
3. Operating note: run one dashboard per `runs/` folder during sessions.

## Test that would catch it (tests/test_dashboard_app.py, not added)

Simulate a lock that is held at the top of the page and gone by the end, and check the page does not stay on
"Rendering…":

```python
def test_render_finishing_mid_page_does_not_freeze_on_rendering(monkeypatch, tmp_path):
    at, store, run, calls = live_app(monkeypatch, tmp_path, status="awaiting_feedback")  # existing helper
    looks = iter([{"run_id": run.run_id, "pid": 1, "task": "audio"}])  # 1st look: held; later looks: free
    monkeypatch.setattr(actions, "active", lambda s: next(looks, None))
    monkeypatch.setattr(time, "sleep", lambda s: None)
    at.run()
    assert not any("Rendering" in i.value for i in at.info)            # page re-ran and left the rendering view
```
With the current code this fails (the second look returns None, no re-run, "Rendering…" stays).
A second unit test for item 2: a half-written lock file is not deleted by `active()` within the grace period.

## Determined vs not determined

- Determined: the render finished at 20:56:14 with correct files; the cache check, sample rate, WAV chunks,
  clip hash and lock release were not the problem; the lock was free by 23:05; the page code has a race
  that freezes it on "Rendering…" exactly as reported.
- Not determined: that this race is what happened on 2026-12-03 (page state was not recorded), which dashboard
  tab was used, and whether the second dashboard played a part.
