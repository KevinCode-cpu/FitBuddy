import time
import streamlit as st


class VoicePipeline:
    def __init__(self, llm, tts):
        self.llm = llm
        self.tts = tts
        self.last_spoken_at = 0

    def _find_form_issue(self, exercise, metrics):
        if "issue" in metrics:
            return metrics["issue"]
        if exercise == "Squats":
            depth = metrics.get("depth_status", "N/A")
            back_angle = metrics.get("back_angle", 180)

            if depth == "TOO HIGH":
                return "The user's squat is not deep enough - knees are not bending sufficiently."
            if isinstance(back_angle, (int, float)) and back_angle < 130:
                return "The user is leaning too far forward during the squat."

        elif exercise == "Push-ups":
            alignment = metrics.get("body_alignment", "N/A")
            hip_status = metrics.get("hip_status", "N/A")

            if alignment == "Poor Form":
                return "The user's body is not aligned properly during the push-up."
            if hip_status == "SAGGING":
                return "The user's hips are sagging during the push-up."
            if hip_status == "PIKED UP":
                return "The user's hips are raised too high during the push-up."

        elif exercise == "Biceps Curls (Dumbbell)":
            swing = metrics.get("swing_status", "N/A")
            shoulder = metrics.get("shoulder_status", "N/A")

            if swing == "SWINGING":
                return "The user is swinging the dumbbell during the bicep curl."

            if shoulder == "ELBOW DRIFTING":
                return "The user's elbow is drifting away from the body during the bicep curl."

        elif exercise == "Shoulder Press":
            back_arch = metrics.get("back_arch_status", "N/A")

            if back_arch == "Excessive Arch":
                return "The user is arching their back too much during the shoulder press."
            if back_arch == "Slight Arch":
                return "The user is arching their back slightly during the shoulder press."

        elif exercise == "Lunges":
            balance = metrics.get("balance_status", "N/A")

            if balance == "OFF BALANCE":
                return "The user is off balance during the lunge."

        return None

    def _fallback_feedback(self, event, issue, exercise=None, reps=0):
        """Deterministic, local coaching text used when the LLM/API is
        unreachable so the app still gives real-time feedback."""
        if event == "workout_started":
            return "Let's go! Get into position and start your workout. You got this!"
        if event == "set_completed":
            return f"Great job, {reps} reps done! Take a quick rest before the next set."
        if event == "workout_completed":
            return "Workout complete! Amazing effort, you crushed it today!"
        if event == "no_pose_detected":
            return "No pose detected, please adjust your position in front of the camera."
        if issue:
            # Convert the form-issue description into a short coaching cue.
            return f"Form check: {issue}. Adjust and keep going, you've got this!"
        return "Keep going! Great form."

    def process_event(self, event, exercise, metrics):
        issue = self._find_form_issue(exercise, metrics)
        now = time.time()
        is_major_issue = event in ["workout_started", "set_completed", "workout_completed"]

        if not is_major_issue:
            if not issue:
                return None
            if now - self.last_spoken_at < 5:
                return None

        # Prefer the LLM coach, but fall back to local text if it fails
        # (offline, network error, API down, etc.) so feedback never breaks.
        try:
            text = self.llm.give_feedback(
                event,
                issue,
                exercise=exercise,
                reps=metrics.get("reps", 0),
            )
        except Exception:
            text = self._fallback_feedback(event, issue, exercise, metrics.get("reps", 0))

        try:
            voice = self.tts.speak(text)
        except Exception:
            voice = None

        self.last_spoken_at = now
        return voice, text


def autoplay_audio(audio_bytes):
    """Play a full TTS voice message without the workout loop cutting it off.

    The camera loop reruns the script every ~0.25s, and the original code
    cleared ``audio_to_play`` immediately, which removed the ``st.audio``
    element on the very next rerun and cut the voice off mid-sentence.

    Fix: keep the clip in session state and re-render the *same* ``st.audio``
    element on every rerun. Streamlit reconciles the identical element, so the
    browser keeps the <audio> node mounted and the full message plays through
    to completion. When a genuinely new clip arrives, it replaces the old one
    and a fresh playback starts.
    """
    if not audio_bytes:
        return

    # Only swap the playing clip when a brand-new message arrives.
    if st.session_state.get("_voice_clip") != audio_bytes:
        st.session_state["_voice_clip"] = audio_bytes

    clip = st.session_state.get("_voice_clip")
    if not clip:
        return

    # Hide the native player chrome (voice overlay, not a visible widget)
    # while keeping the <audio> element mounted so playback is uninterrupted.
    st.markdown(
        "<style>[data-testid='stAudio']{display:none;}</style>",
        unsafe_allow_html=True,
    )
    st.audio(clip, format="audio/mp3", autoplay=True)

