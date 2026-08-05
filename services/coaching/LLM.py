from services.config.workout_config import PROMPT


class LLMCoach:
    def __init__(self, groq_client):
        self.groq_client = groq_client
        self.history = []
        self.system_prompt = PROMPT

    def give_feedback(self, event, issue, exercise=None, reps=0):
        prompt = f"Event: {event}"
        if exercise:
            prompt += f"\nExercise: {exercise}"
        if reps:
            prompt += f"\nReps completed: {reps}"
        if issue:
            prompt += f"\nForm Issue: {issue}"

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history[-10:],
            {"role": "user", "content": prompt},
        ]

        response = self.groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.4,
        )
        text = response.choices[0].message.content.strip()

        self.history.append({"role": "assistant", "content": text})

        return text

