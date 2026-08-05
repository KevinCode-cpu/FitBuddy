import time
import streamlit as st
from services.config.workout_config import METRICS_FIELDS
from services.persistence.exercise_repository import add_exercise


def sync_metrics_update(context):
    """Pull the latest detector metrics from the WebRTC processor and
    write them into session_state so the sidebar can display them.

    Wrapped in try/except so a transient error (e.g. a DB hiccup while
    saving a completed set) can never crash the script and block the
    live-update loop.
    """
    try:
        if not context:
            return
        processor = getattr(context, "video_processor", None)
        if not processor:
            return

        exercise = st.session_state.get("exercise_type")
        if not exercise:
            return

        processor.set_exercise(exercise)
        latest_metrics = processor.get_latest_metrics()
        if not latest_metrics:
            return

        pose_detected = latest_metrics.get("pose_detected", True)
        if not pose_detected:
            # Pose is out of frame: preserve the last known reps/sets state,
            # but still let the voice coach tell the user to step back in.
            if st.session_state.get("voice_pipeline"):
                try:
                    result = st.session_state.voice_pipeline.process_event(
                        event="no_pose_detected",
                        exercise=exercise,
                        metrics={"issue": "No pose detected! please step into the camera frame."},
                    )
                    if result:
                        st.session_state.audio_to_play, st.session_state.coach_feedback = result
                except Exception:
                    pass
            return

        reps = latest_metrics.get("reps", 0) or 0

        reps_per_set = st.session_state.get("reps_per_set", 0)
        target_sets = st.session_state.get("target_sets", 0)

        if reps_per_set > 0 and target_sets > 0:
            total_target_reps = target_sets * reps_per_set
            # Clamp to the workout target so extra reps after completion
            # never push sets beyond the plan (e.g. "4 / 3").
            capped_reps = min(reps, total_target_reps)

            sets_completed = capped_reps // reps_per_set
            current_set_reps = capped_reps % reps_per_set
            workout_completed = reps >= total_target_reps

            if workout_completed:
                # Final completed set should read "10 / 10", not "0 / 10".
                current_set_reps = reps_per_set

            st.session_state.reps = capped_reps
        else:
            sets_completed = 0
            current_set_reps = 0
            workout_completed = False
            st.session_state.reps = reps

        st.session_state.sets_completed = sets_completed
        st.session_state.current_set_reps = current_set_reps
        st.session_state.workout_completed = workout_completed

        fields = METRICS_FIELDS.get(exercise)
        if not fields:
            return

        for key, default in fields.items():
            st.session_state[key] = latest_metrics.get(key, default)

        last_saved_sets = st.session_state.get("last_saved_sets_completed", 0)

        if target_sets > 0 and reps_per_set > 0 and sets_completed > last_saved_sets:
            last_saved_sets = min(last_saved_sets, target_sets)
            newly_completed_sets = sets_completed - last_saved_sets
            newly_completed_sets = min(newly_completed_sets, target_sets - last_saved_sets)
            now_ts = time.time()
            started_at = st.session_state.get("set_cycle_started_at", now_ts)
            time_taken = now_ts - started_at
            user_id = st.session_state.get("user_id", 0)

            add_exercise(
                user_id,
                exercise,
                newly_completed_sets * reps_per_set,
                newly_completed_sets,
                time_taken,
            )

            # Announce set completion only when it is NOT the final set, so the
            # last set triggers the "workout completed" message instead of a
            # "take a quick rest" that would conflict with the finish.
            if not workout_completed:
                try:
                    if st.session_state.get("voice_pipeline"):
                        result = st.session_state.voice_pipeline.process_event(
                            event="set_completed",
                            exercise=exercise,
                            metrics=latest_metrics,
                        )
                        if result:
                            st.session_state.audio_to_play, st.session_state.coach_feedback = result
                except Exception:
                    pass

            st.session_state.set_cycle_started_at = now_ts
            st.session_state.last_saved_sets_completed = sets_completed
        if workout_completed and not st.session_state.get("last_notified_workout_completed", False):
            st.session_state.last_notified_workout_completed = True

            try:
                if st.session_state.get("voice_pipeline"):
                    result = st.session_state.voice_pipeline.process_event(
                        event="workout_completed",
                        exercise=exercise,
                        metrics=latest_metrics,
                    )
                    if result:
                        st.session_state.audio_to_play, st.session_state.coach_feedback = result
            except Exception:
                pass

        if st.session_state.get("voice_pipeline"):
            try:
                result = st.session_state.voice_pipeline.process_event(
                    event="ongoing_form_check",
                    exercise=exercise,
                    metrics=latest_metrics,
                )
                if result:
                    st.session_state.audio_to_play, st.session_state.coach_feedback = result
            except Exception:
                pass
    except Exception as exc:  # noqa: BLE001 - never crash the live loop
        st.session_state["metrics_error"] = str(exc)
