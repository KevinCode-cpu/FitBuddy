import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from services.persistence import exercise_repository


class StartWorkoutTest(unittest.TestCase):
    def test_start_workout_renders_webrtc_component(self):
        app_path = Path(__file__).resolve().parents[1] / "main.py"
        with (
            closing(sqlite3.connect(":memory:", check_same_thread=False)) as db,
            patch.object(exercise_repository, "_get_connection", return_value=db),
            patch("groq.Groq", side_effect=RuntimeError("Voice coaching is disabled for this test")),
            patch("streamlit_webrtc.component.get_this_session_info", return_value=None),
        ):
            db.row_factory = sqlite3.Row
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
            self.assert_no_app_exception(app)
            app.text_input[0].set_value("fitbuddy-test")
            next(button for button in app.button if button.label == "Start Session").click().run()
            self.assert_no_app_exception(app)

            rerun = st.rerun
            transition_requested = False

            def rerun_once(*args, **kwargs):
                # Allow the workout transition, then stop the continuous metrics polling.
                nonlocal transition_requested
                if not transition_requested:
                    transition_requested = True
                    rerun(*args, **kwargs)

            with patch.object(st, "rerun", new=rerun_once):
                app.button(key="start_session_button").click().run()

            self.assert_no_app_exception(app)
            self.assertEqual(app.button(key="end_session_button").label, "End Workout")
            self.assertTrue(
                any("streamlit_webrtc" in item.proto.component_name for item in app.get("component_instance")),
                "Starting a workout should render the WebRTC camera component",
            )

    def assert_no_app_exception(self, app):
        self.assertEqual([item.message for item in app.exception], [])
