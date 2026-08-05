# TODO: Fix text & voice feedback pipeline

## Steps
- [x] Fix `services/coaching/voice_pipeline.py` (remove bad imports, fix status mismatches, pass exercise/reps to LLM, wrap TTS in try/except, fix `time` shadowing bug)
- [x] Fix `services/tracking/metrics.py` (typo `voice_pipline` → `voice_pipeline`; guard LLM/voice calls in try/except so set-tracking always advances; preserve reps/sets state when pose is lost)
- [x] Fix `main.py` (env key typo `GROQ_APLI_KEY`, add `load_dotenv()`, wire `workout_started` event, clear `audio_to_play` after playback)
- [x] Fix `.env` (rename `GROQ_APLI_KEY` → `GROQ_API_KEY`)
- [x] Fix `services/vision/exercise_video_processor.py` (emit `pose_detected` metric)
- [x] Fix `services/coaching/LLM.py` (accept & pass exercise/reps into prompt)
- [x] Fix `services/coaching/TTS.py` (graceful fallback on gTTS failure)
- [x] Verify all files compile (`py_compile`)
- [x] Verify pipeline logic with mock LLM/TTS
- [x] Verify live LLM + TTS integration (Groq API + gTTS produce text + audio)
- [x] Verify all 10 form-issue detection scenarios across all 5 exercises
- [x] Add offline fallback when Groq is unreachable (APIConnectionError no longer crashes)

## Out-of-bound set fix
- [x] Clamp reps/sets to workout target (never exceed selected sets)
- [x] Final set shows "10/10" and triggers `workout_completed`, not "take a rest"
- [x] DB writes capped to actual target sets
- [x] Verified: 3-set workout maxes at 3, never 4; 2 set_completed + 1 workout_completed

## Progress reset fix
- [x] End Workout now resets reps/sets/current_set_reps to 0
- [x] Clears stale AI coach text & voice on end

## Push-up "standing" fix
- [x] Processor now starts on the selected exercise (`set_default_exercise`) instead of defaulting to Squats
- [x] Added on-screen `EXERCISE:` label so the active detector is always visible
- [x] Verified push-up detector counts reps correctly (Straight / SAGGING statuses)
- [x] **Exercise-specific WebRTC key** (`get_webrtc_key()`): switching exercises now forces a fresh processor with the correct detector from frame #1 (no stale Squats processor showing "STANDING")

