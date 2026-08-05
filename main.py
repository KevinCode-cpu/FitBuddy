import streamlit as st
from dotenv import load_dotenv
from services.auth.login_wall import render_login_wall
from services.state.session_defaults import initial_session_defaults
from services.config.workout_config import EXERCISE_OPTIONS
import os
from services.tracking.metrics import sync_metrics_update
from services.ui.style_loader import load_css, inject_local_font, inject_webrtc_styles
from services.persistence.exercise_repository import get_users_exercises, init_db
from streamlit_webrtc import webrtc_streamer, WebRtcMode
from services.vision.exercise_video_processor import VideoProcessorClass, set_default_exercise
import time
from services.persistence.exercise_repository import add_exercise
import pandas as pd
from services.coaching.TTS import TextToSpeech
from services.coaching.LLM import LLMCoach
from services.coaching.voice_pipeline import VoicePipeline, autoplay_audio
from groq import Groq


def get_rtc_configuration():
    """Return a WebRTC RTCConfiguration that works both locally and on deployed hosts.

    Locally, a plain STUN server is enough because the browser and server are on the
    same network. When deployed (e.g. Streamlit Community Cloud), the app server runs
    behind a proxy with no publicly reachable media ports, so a direct browser->server
    WebRTC connection fails. Adding a TURN relay server provides a reachable relay path.

    Defaults to the free OpenRelay TURN server so the camera works immediately on Streamlit
    Cloud with no extra signup. You can override STUN/TURN servers via environment variables
    or Streamlit secrets (see README / TODO.md).
    """
    import json

    # Allow overriding via Streamlit secrets first, then env vars.
    # Note: accessing st.secrets raises StreamlitSecretNotFoundError when no
    # secrets.toml exists, so guard it with try/except.
    raw = None
    try:
        if hasattr(st, "secrets") and "RTC_CONFIGURATION" in st.secrets:
            raw = st.secrets["RTC_CONFIGURATION"]
    except Exception:
        raw = None
    if not raw:
        raw = os.getenv("RTC_CONFIGURATION")

    if raw:
        try:
            cfg = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(cfg, dict) and cfg.get("iceServers"):
                return cfg
        except Exception:
            pass

    stun_urls = os.getenv("STUN_URLS", "stun:stun.l.google.com:19302")
    turn_urls = os.getenv("TURN_URLS", "")
    turn_username = os.getenv("TURN_USERNAME", "")
    turn_credential = os.getenv("TURN_CREDENTIAL", "")

    ice_servers = [{"urls": [u.strip() for u in stun_urls.split(",") if u.strip()]}]

    # Prefer overriding via TURN_URLS, else fall back to the free OpenRelay TURN server.
    if turn_urls:
        turn_server = {"urls": [u.strip() for u in turn_urls.split(",") if u.strip()]}
        if turn_username:
            turn_server["username"] = turn_username
        if turn_credential:
            turn_server["credential"] = turn_credential
        ice_servers.append(turn_server)
    else:
        ice_servers.append(
            {
                "urls": [
                    "turn:openrelay.metered.ca:80",
                    "turn:openrelay.metered.ca:443",
                    "turn:openrelay.metered.ca:443?transport=tcp",
                ],
                "username": "openrelayproject",
                "credential": "openrelayproject",
            }
        )

    return {"iceServers": ice_servers}


def get_webrtc_key():
    """Return a WebRTC component key unique to the selected exercise.

    Using an exercise-specific key forces streamlit-webrtc to create a brand
    new processor when the exercise changes, so the correct detector (push-ups,
    squats, etc.) runs from the very first frame instead of a stale one from a
    previous exercise.
    """
    exercise = st.session_state.get("exercise_type", "Squats")
    safe = (
        exercise.lower()
        .replace(" ", "_")
        .replace("(", "")
        .replace(")", "")
        .replace("-", "_")
    )
    return f"exercise-analysis-{safe}"


def render_workout_metrics():
    """Live-updating workout metrics shown in the sidebar.

    Reads the latest detector output from the WebRTC processor and
    renders it. Called on every script run while the workout is active
    (the script reruns continuously while the camera is playing).
    """
    context = st.session_state.get(get_webrtc_key())
    if context is not None:
        sync_metrics_update(context)

    exercise = st.session_state.get("exercise_type")

    st.subheader("Progress")
    st.metric("Total Reps", f"{st.session_state.get('reps', 0)}")
    st.metric(
        "Current Set Reps",
        f"{st.session_state.get('current_set_reps', 0)} / {st.session_state.get('reps_per_set', 0)}",
    )
    st.metric(
        "Sets Completed",
        f"{st.session_state.get('sets_completed', 0)} / {st.session_state.get('target_sets', 0)}",
    )

    st.divider()

    if exercise == "Squats":
        st.subheader("Squats Metrics")
        st.metric("Knee Angle", f"{st.session_state.get('knee_angle', 0)}°")
        st.metric("Back Angle", f"{st.session_state.get('back_angle', 0)}°")
        st.metric("Depth Status", st.session_state.get("depth_status", "N/A"))

    elif exercise == "Push-ups":
        st.subheader("Push-up Metrics")
        st.metric("Elbow Angle", f"{st.session_state.get('elbow_angle', 0)}°")
        st.metric("Body Alignment", st.session_state.get("body_alignment", "N/A"))
        st.metric("Hip Position", st.session_state.get("hip_status", "N/A"))

    elif exercise == "Biceps Curls (Dumbbell)":
        st.subheader("Curl Metrics")
        st.metric("Elbow Angle", f"{st.session_state.get('elbow_angle', 0)}°")
        st.metric("Shoulder Stability", st.session_state.get("shoulder_status", "N/A"))
        st.metric("Swing Detection", st.session_state.get("swing_status", "N/A"))

    elif exercise == "Shoulder Press":
        st.subheader("Shoulder Press Metrics")
        st.metric("Elbow Angle", f"{st.session_state.get('elbow_angle', 0)}°")
        st.metric("Arm Extension", st.session_state.get("extension_status", "N/A"))
        st.metric("Back Arch", st.session_state.get("back_arch_status", "N/A"))

    elif exercise == "Lunges":
        st.subheader("Lunges Metrics")
        st.metric("Front Knee Angle", f"{st.session_state.get('front_knee_angle', 0)}°")
        st.metric("Torso Angle", f"{st.session_state.get('torso_angle', 0)}°")
        st.metric("Balance Status", st.session_state.get("balance_status", "N/A"))


def main():
    load_dotenv()
    st.set_page_config(
        page_icon="🏋️",
        page_title="FitBuddy - Your AI Gym Coach",
        initial_sidebar_state="expanded",
        layout="centered"
    )
    load_css(os.path.join(os.getcwd(), "static", "style.css"))
    inject_local_font(os.path.join(os.getcwd(), "static", "AdobeClean.otf"), "AdobeClean")

    init_db()
    if not render_login_wall():
        return

    initial_session_defaults()

    if "voice_pipeline" not in st.session_state:
        try:
            api_key = os.environ.get("GROQ_API_KEY", "")

            if not api_key and hasattr(st, "secrets") and "GROQ_API_KEY" in st.secrets:
                api_key = st.secrets["GROQ_API_KEY"]

            groq_client = Groq(api_key=api_key)
            lim_coach = LLMCoach(groq_client)
            tts = TextToSpeech()
            st.session_state.voice_pipeline = VoicePipeline(lim_coach, tts)
        except Exception:
            st.session_state.voice_pipeline = None

    workout_started = st.session_state.get("workout_started", False)

    context = None

    # --- Main Page Content (outside sidebar) ---
    if not workout_started and st.session_state.get("username"):
        st.markdown(
            """
            <div style="
                border: 2px dashed #444;
                border-radius: 16px;
                padding: 48px 32px;
                text-align: center;
                color: #888;
                margin-top: 32px;
                ">
                <h2 style="color:#ccc; margin-bottom:8px;">👈 Set your workout plan</h2>
                <p style="font-size:1.05rem;">
                Choose your exercise, sets and reps in the sidebar,<br>
                then click <strong>Start Workout</strong> to activate the camera and AI Coach
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if workout_started and st.session_state.get("username"):
        # Ensure the processor starts on the correct exercise (not Squats) from
        # the very first frame, then let sync_metrics_update keep it in sync.
        set_default_exercise(st.session_state.get("exercise_type", "Squats"))

        context = webrtc_streamer(
            key=get_webrtc_key(),
            mode=WebRtcMode.SENDRECV,
            video_processor_factory=VideoProcessorClass,
            rtc_configuration=get_rtc_configuration(),
            media_stream_constraints={
                "video": True,
                "audio": False
            },
            async_processing=True,
            desired_playing_state=True,
        )

        sync_metrics_update(context)
        inject_webrtc_styles()

        # Graceful handling: if the WebRTC connection fails to establish (e.g. the
        # camera was denied, or the media path is unreachable), show a helpful
        # message instead of a silent black box.
        if context is not None and context.state.playing is False and context.state.signaling_state == "closed":
            st.warning(
                "⚠️ Could not connect to the camera. Please make sure you have granted "
                "camera permission in your browser, then click START again. "
                "If it still does not work on this hosted link, try a browser that "
                "supports WebRTC (Chrome/Edge/Firefox)."
            )
    st.divider()

    st.markdown("#### Workout History")
    user_id = st.session_state.get("user_id", 0)
    if isinstance(user_id, int):
        history_rows = get_users_exercises(user_id)
        arr = [
            {
                "Exercise": row["exercise_name"],
                "Reps": row["reps"],
                "Sets": row["sets"],
                "Time (s)": row["time"],
                "Date": row["created_at"]
            }
            for row in history_rows
        ]
        df = pd.DataFrame(arr)

        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"]).dt.date
            agg_df = df.groupby(["Exercise", "Date"]).agg({
                "Reps": "sum",
                "Sets": "sum",
                "Time (s)": "sum"
            }).reset_index()
            agg_df.index += 1
            st.table(agg_df, border="horizontal")
        else:
            st.info("No workout history found. Start a workout to see your progress here.")

    # --- Sidebar ---
    with st.sidebar:
        st.title("🏋️ FitBuddy")

        if st.session_state.username:
            st.caption(f"👤 Login as {st.session_state.username}")
            st.divider()
            st.subheader("Workout Plan")

            if not workout_started:
                st.selectbox("Exercise", options=EXERCISE_OPTIONS, key="plan_exercise")

                st.number_input("Sets", min_value=0, max_value=50, key="plan_sets", step=1)
                st.number_input("Reps per set", min_value=0, max_value=50, key="plan_reps", step=1)
                st.markdown("")
                start_session_button = st.button("Start Workout", width="stretch", key="start_session_button")

                if start_session_button:
                    st.session_state["workout_started"] = True
                    st.session_state["exercise_type"] = st.session_state.get("plan_exercise", "Squats")
                    st.session_state["target_sets"] = st.session_state.get("plan_sets", 3)
                    st.session_state["reps_per_set"] = st.session_state.get("plan_reps", 10)
                    st.session_state.set_cycle_started_at = time.time()
                    st.session_state.last_saved_sets_completed = 0
                    st.session_state.last_notified_sets_completed = 0
                    st.session_state.last_notified_workout_completed = False

                    if st.session_state.get("voice_pipeline"):
                        try:
                            result = st.session_state.voice_pipeline.process_event(
                                event="workout_started",
                                exercise=st.session_state.get("plan_exercise", "Squats"),
                                metrics={"reps": 0},
                            )
                            if result:
                                st.session_state.audio_to_play, st.session_state.coach_feedback = result
                        except Exception:
                            pass
                    st.rerun()

                if st.session_state.get("plan_exercise"):
                    exercise = st.session_state.get("plan_exercise")
                    sets = st.session_state.get("plan_sets")
                    reps = st.session_state.get("plan_reps")
                    st.info(f"**{exercise}** -- {sets} Sets / {reps} Reps")

            if workout_started:
                st.divider()
                render_workout_metrics()

                end_session_button = st.button("End Workout", key="end_session_button", width="stretch", type="primary")
                if end_session_button:
                    st.session_state["workout_started"] = False
                    reset_progress()
                    st.session_state.coach_feedback = None
                    st.session_state.audio_to_play = None
                    st.rerun()

    st.title("FitBuddy - Your AI Gym Coach")
    st.markdown("#### Real-time pose detection with proactive AI voice coaching")

    if st.session_state.get("audio_to_play"):
        autoplay_audio(st.session_state.audio_to_play)
    if st.session_state.get("coach_feedback"):
        st.markdown("")
        st.success(f"💬 **AI Coach:** {st.session_state.coach_feedback}")

    if workout_started and context is not None:
        time.sleep(0.25)
        st.rerun()


def reset_progress():
    """Reset workout progress so a finished workout does not leave stale
    reps/sets in the sidebar when the user starts the next exercise."""
    st.session_state.reps = 0
    st.session_state.sets_completed = 0
    st.session_state.current_set_reps = 0
    st.session_state.workout_completed = False
    st.session_state.last_saved_sets_completed = 0
    st.session_state.last_notified_sets_completed = 0
    st.session_state.last_notified_workout_completed = False


if __name__ == "__main__":
    main()
