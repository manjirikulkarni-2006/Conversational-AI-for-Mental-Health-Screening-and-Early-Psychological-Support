from typing import Any, Dict, List, Optional

EXERCISE_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "thought-record-standard",
        "category": "thought_record",
        "title": "CBT Thought Record",
        "description": (
            "Examine distressing automatic thoughts objectively by weighing evidence for and against them "
            "and crafting a balanced alternative perspective."
        ),
        "estimated_minutes": 10,
        "instructions": [
            "Describe the specific situation that triggered emotional distress.",
            "Write down the automatic thought that went through your mind.",
            "Name the emotion you felt and its intensity.",
            "List objective evidence supporting the thought, then evidence against it.",
            "Formulate a realistic, balanced alternative thought and note how you feel afterward.",
        ],
        "fields": [
            {"name": "situation", "label": "Situation", "type": "textarea", "required": True, "placeholder": "What happened? Where were you and who was involved?"},
            {"name": "automatic_thought", "label": "Automatic Thought", "type": "textarea", "required": True, "placeholder": "What thought or image went through your mind?"},
            {"name": "associated_emotion", "label": "Associated Emotion & Intensity (1-10)", "type": "text", "required": True, "placeholder": "e.g., Anxious (7/10), Sad (6/10)"},
            {"name": "evidence_for", "label": "Evidence Supporting the Thought", "type": "textarea", "required": True, "placeholder": "What facts seem to support this thought?"},
            {"name": "evidence_against", "label": "Evidence Against the Thought", "type": "textarea", "required": True, "placeholder": "What facts contradict it, or what would you tell a friend?"},
            {"name": "balanced_thought", "label": "Balanced Alternative Thought", "type": "textarea", "required": True, "placeholder": "What is a fairer, more realistic way to view this situation?"},
            {"name": "reflection", "label": "Reflection", "type": "textarea", "required": False, "placeholder": "How do you feel now after examining the evidence?"},
        ],
    },
    {
        "id": "behavioral-activation-planner",
        "category": "behavioral_activation",
        "title": "Behavioral Activation Step",
        "description": (
            "Counteract low motivation or avoidance by scheduling a small, meaningful, achievable activity "
            "aligned with your values and tracking how it goes."
        ),
        "estimated_minutes": 8,
        "instructions": [
            "Identify one manageable activity that gives a sense of mastery, connection, or calm.",
            "Set a realistic, concrete goal (keep the first step small).",
            "Choose a planned date for the activity.",
            "Update completion status and reflect on what happened afterward.",
        ],
        "fields": [
            {"name": "activity_name", "label": "Activity Identification", "type": "text", "required": True, "placeholder": "e.g., 15-minute morning walk, call a close friend"},
            {"name": "realistic_goal", "label": "Realistic Goal Setting", "type": "textarea", "required": True, "placeholder": "What is the smallest clear step to make this doable?"},
            {"name": "planned_date", "label": "Planned Date", "type": "date", "required": True, "placeholder": "YYYY-MM-DD"},
            {"name": "completion_status", "label": "Completion Status", "type": "select", "required": True, "options": ["planned", "completed", "skipped"]},
            {"name": "feedback", "label": "Feedback & Observation", "type": "textarea", "required": False, "placeholder": "How did it feel before and after doing or planning this activity?"},
        ],
    },
    {
        "id": "breathing-box-4444",
        "category": "breathing_relaxation",
        "title": "Box Breathing & Grounding (4-4-4-4)",
        "description": (
            "Calm acute stress or anxiety using paced 4-second breathing cycles combined with 5-4-3-2-1 "
            "sensory grounding."
        ),
        "estimated_minutes": 5,
        "instructions": [
            "Sit comfortably with your shoulders relaxed and feet grounded on the floor.",
            "Use the interactive timer to inhale for 4 seconds, hold for 4 seconds, exhale for 4 seconds, and hold for 4 seconds.",
            "Complete at least 4–6 calm cycles at your own pace.",
            "Optionally note 5 things you see, 4 you feel, 3 you hear, 2 you smell, and 1 you taste.",
        ],
        "fields": [
            {"name": "breathing_style", "label": "Technique", "type": "select", "required": True, "options": ["Box Breathing (4-4-4-4)", "4-7-8 Calm Breathing", "5-4-3-2-1 Sensory Grounding"]},
            {"name": "cycles_completed", "label": "Cycles Completed", "type": "number", "required": False, "placeholder": "e.g., 6"},
            {"name": "grounding_notes", "label": "Grounding Observations", "type": "textarea", "required": False, "placeholder": "Notice what shifted in your body or mind during the exercise."},
        ],
    },
    {
        "id": "mood-journaling-guided",
        "category": "mood_journaling",
        "title": "Guided Mood Journaling",
        "description": (
            "Put words to your current emotional state, identify triggers or patterns, and reflect gently "
            "without self-judgment."
        ),
        "estimated_minutes": 7,
        "instructions": [
            "Select the mood label that best matches how you feel right now.",
            "Write freely about what is on your mind.",
            "Identify any recent stressors, events, or physical factors (sleep, workload, conflict).",
            "Add a closing compassionate reflection or small next step.",
        ],
        "fields": [
            {"name": "mood_selection", "label": "Current Mood", "type": "select", "required": True, "options": ["Calm", "Content", "Hopeful", "Neutral", "Tired", "Stressed", "Anxious", "Sad", "Overwhelmed", "Irritable"]},
            {"name": "journal_text", "label": "Journal Entry", "type": "textarea", "required": True, "placeholder": "Write freely about what you are experiencing today..."},
            {"name": "possible_triggers", "label": "Possible Triggers", "type": "text", "required": False, "placeholder": "e.g., Poor sleep, exam deadline, social tension"},
            {"name": "personal_reflection", "label": "Personal Reflection", "type": "textarea", "required": False, "placeholder": "What do you need most right now?"},
        ],
    },
]


def list_exercises() -> List[Dict[str, Any]]:
    return EXERCISE_CATALOG


def get_exercise_by_id(exercise_id: str) -> Optional[Dict[str, Any]]:
    for item in EXERCISE_CATALOG:
        if item["id"] == exercise_id:
            return item
    return None
