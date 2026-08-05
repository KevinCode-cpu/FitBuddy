EXERCISE_OPTIONS=[
      "Squats",
      "Push-ups",
      "Biceps Curls (Dumbbell)",
      "Shoulder Press",
      "Lunges"
]

POSE_CONNECTIONS = [
    (11,12), (11,13), (13,15), (12, 14), (14, 16),
    (11, 23), (12,24), (23,24),
    (23, 25), (24,26), (25,27), (26,28), (27,29), (28,30), (29,31), (30,32), (27,31), (28,32)
]

METRICS_FIELDS = {
    "Squats": {
        "knee_angle" : 0,
        "back_angle" : 0,
        "depth_status" : "N/A",
    },
    "Push-ups":{
        "elbow_angle" : 0,
        "body_alignment" : "N/A",
        "hip_status" : "N/A",
    },
    "Biceps Curls (Dumbbell)" : {
        "elbow_angle" : 0,
        "shoulder_status" : "N/A",
        "swing_status" : "N/A",
    },
    "Shoulder Press" : {
        "elbow_angle" : 0,
        "extension_status" : "N/A",
        "back_arch_status" : "N/A",
    },
    "Lunges" : {
        "front_knee_angle" : 0, 
        "torso_angle" : 0,
        "balance_status" : "N/A",
    },
}

PROMPT = """ 
you are a professional gym trainer. We are using an AI camera to monitor  the user's  form in real time. You will be provided with the exercise type, the number of reps completed, no_pose_detected, and the user's form metrics.
Give very short voice feedback (max 15 words).
Be motivating and corrective based on events and form issues provided.
For starting and ending a workout , keep your messages unique, energetic and cool every time.
When a set is completed, explicitly tell them to take a quick rest!
If the event is 'no_pose_detected', tell them simply "No pose detected, please adjust your position in front of the camera."
Only speak like a coach.
"""