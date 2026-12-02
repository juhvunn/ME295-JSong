# Human review prompts (fixed before any review run)

Date: 2026-12-01. Written by the reviewer (project author). Procedure: docs/human_review_protocol.md.

Pre-set rules:
- N = 3: prompts 1, 2, 3, run in this order, are the main data.
- Prompts 4 and 5 may run afterwards only if time allows; they are reported separately as extra sessions.
- Feedback cap: 2 rounds per run.
- Real LLM; no `--auto-approve`, no `--no-feedback`.

The prompts below are copied verbatim, including the titles. They are not edited after this commit; run
ids are added afterwards in a separate commit.

---

Guitar Tone Prompts
1. Warm Blues Overdrive
I want a warm, slightly dirty blues tone that cleans up when I pick softly but breaks up nicely when I dig in. I still want to hear the character of my guitar.
2. Heavy Distortion
I'm looking for a heavy, aggressive distortion tone with tight low end and enough clarity for fast palm-muted riffs. I don't want it to sound muddy or overly fizzy.
3. Vintage Fuzz
I want a thick, creamy fuzz tone with lots of sustain, something that makes single notes feel almost like they're singing. Think late '60s psychedelic rock.
4. Indie Rock Crunch
I want something a little gritty and raw, but not too heavy. It should sound good when I'm strumming open chords and have enough bite to cut through a band mix.
5. Gated Fuzz
I want a nasty, broken-sounding fuzz that almost sounds like a dying battery. I love that sputtering sound where notes suddenly cut off instead of fading out smoothly.

---

## Run ids (added after the session, 2026-12-01; prompts above unchanged)

Dashboard (real LLM, http://127.0.0.1:8502) started on commit 107e247, clean tree.

| Prompt | Run id | Session |
|---|---|---|
| 1. Warm Blues Overdrive | 20261201-223410-i-want-a-warm-f237 | main data |
| 2. Heavy Distortion | 20261201-223752-i-m-looking-for-8957 | main data |
| 3. Vintage Fuzz | 20261201-224041-i-want-a-thick-b810 | main data |
| 4. Indie Rock Crunch | not run | extra session |
| 5. Gated Fuzz | not run | extra session |
