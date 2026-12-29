# Guard lifecycle callback isolation — 2026-12-29

Base main 7e50a222e51c79875baae14528a2bfa221d56593; original initializer #1502 confirmed original dieact=0 avoids coordinate validation; actual time field 60, default 120. The same pinned PC executable contains the original Dying and Loop functions. This candidate measures their observable writes under explicitly synthetic NPC index/character/work and notification stubs, using the original initialization return state. It supplies a victory callback input without creating or winning a battle. It compares clock offsets 0, timer-1, timer, timer+1 for original timer 60 and missing timer 120, starting each revival from exactly the same measured hidden state. No transport or battle helper allowed; no live NPC, production admission, original files or saves changed. Unmeasured external/CPU/contract boundaries remain unmeasured. Strict revival is reported only on the complete observed state sequence. CI pending.

## First candidate observation and correction

Joint run 52484587594 passed its regression gates, but both supplied callback cases stopped at ___chkstk before observing any NPC writes or clock reads. This is not lifecycle acceptance. Reduce the low synthetic character region, qualify larger frames by the pinned native immediate and ensure they cannot overlap that region; preserve the frame lengths and re-run on exact combined #1501 main. No expansion of live behavior or external effects.

## Second measured boundary

[52485308154](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52485308154): both original and absent-timer controls request 67948-byte original Dying frame; no NPC or clock effect yet. Permit this exact observed size only at the instruction after a direct ___chkstk call in the pinned Dying instruction body, still enforcing scratch separation. No broad stack exception.
