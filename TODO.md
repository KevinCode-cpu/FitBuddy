# FitBuddy - AI Gym Trainer

## Camera Not Opening on Live Link (Streamlit Community Cloud) - Fix

### Problem
`streamlit-webrtc` with a **server-side Python processor** (`VideoProcessorClass`) requires the
browser to relay camera frames to/from the Streamlit server over a WebRTC media connection.

On **Streamlit Community Cloud**, the app server runs behind their proxy with internal-only IPs
and no publicly reachable media ports. The `rtc_configuration` in `main.py` only listed a **STUN**
server, which only discovers public IPs but cannot relay media. As a result, the WebRTC
connection never completes and the camera never opens on the deployed link (works locally only).

### Fix
1. Add **TURN relay servers** to `rtc_configuration` so the browser and server can relay media
   through a reachable third party.
2. Use the **free OpenRelay TURN server** as a working default so it works immediately on
   Streamlit Cloud with no extra signup.
3. Allow overriding TURN/STUN servers via environment variables / Streamlit secrets.
4. Add **graceful error handling** so a failed WebRTC connection shows a friendly message instead
   of a silent black box / crash.

### Steps
- [x] Understand the codebase and confirm root cause.
- [x] Add `get_rtc_configuration()` helper reading TURN/STUN from env/secrets with OpenRelay default.
- [x] Wire the new `rtc_configuration` into `webrtc_streamer(...)` in `main.py`.
- [x] Add graceful WebRTC connection-failure message in `main.py`.
- [x] Fix `StreamlitSecretNotFoundError` (guard `st.secrets` access with try/except).
- [x] Fix `WebRtcStreamerState.signaling_state AttributeError` (use `context.state.playing` only).
- [x] Document how to override TURN credentials via Streamlit secrets / `.env`.

## How to use your own TURN credentials (optional)

The app now defaults to the free **OpenRelay** TURN server so it works immediately.

If you want a production-grade TURN server (recommended for reliability — free public relays
can be rate-limited), obtain free credentials from **Metered** (https://www.metered.ca/turn)
or **Twilio** (https://www.twilio.com/docs/stun-turn).

Then set these in your **Streamlit secrets** (Secrets tab in Streamlit Cloud dashboard):

```toml
# .streamlit/secrets.toml
GROQ_API_KEY = "your_groq_key"

# Optional: full custom RTC configuration (overrides everything below)
RTC_CONFIGURATION = '{"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}, {"urls": ["turn:your-server:3478"], "username": "user", "credential": "pass"}]}'

# OR individual variables:
STUN_URLS = "stun:stun.l.google.com:19302"
TURN_URLS = "turn:your-server:3478,turn:your-server:3478?transport=tcp"
TURN_USERNAME = "your_turn_username"
TURN_CREDENTIAL = "your_turn_password"
```

### Deploying the fix
Just push this change to your repo. Streamlit Community Cloud will automatically rebuild the app.
Then use the live link and start a workout — the camera should now open and stream properly.

### Troubleshooting on the live link
- **Camera still won't open**: Check browser console (F12). Look for WebRTC / ICE failures.
  Some corporate networks block UDP entirely; TURN over TCP (already included) usually helps.
- **Very slow/frozen video**: The Streamlit Cloud free tier has limited CPU; MediaPipe runs
  server-side for every frame. For best performance consider running on a VPS with more resources.
- The app will now show a warning instead of a silent black box if the camera cannot connect.

