from typing import Dict, List, Tuple

STANDARD_OPTIONS = [
    {"value": 0, "label": "Not at all"},
    {"value": 1, "label": "Several days"},
    {"value": 2, "label": "More than half the days"},
    {"value": 3, "label": "Nearly every day"},
]

SCREENING_TIMEFRAME = (
    "Over the last 2 weeks, how often have you been bothered by any of the following problems?"
)

SCREENING_DISCLAIMER = (
    "Important Notice: PHQ-9 and GAD-7 are validated preliminary mental health screening instruments, "
    "not medical or psychiatric diagnostic tools. A screening score alone cannot diagnose depression or "
    "an anxiety disorder. Please share your results with a qualified healthcare or mental health professional."
)

PHQ9_QUESTIONS: List[str] = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble falling or staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself — or that you are a failure or have let yourself or your family down",
    "Trouble concentrating on things, such as reading the newspaper or watching television",
    "Moving or speaking so slowly that other people could have noticed? Or the opposite — being so fidgety or restless that you have been moving around a lot more than usual",
    "Thoughts that you would be better off dead, or of hurting yourself in some way",
]

GAD7_QUESTIONS: List[str] = [
    "Feeling nervous, anxious, or on edge",
    "Not being able to stop or control worrying",
    "Worrying too much about different things",
    "Trouble relaxing",
    "Being so restless that it is hard to sit still",
    "Becoming easily annoyed or irritated",
    "Feeling afraid as if something awful might happen",
]


def get_questions_for_type(assessment_type: str) -> List[str]:
    if assessment_type == "PHQ-9":
        return PHQ9_QUESTIONS
    if assessment_type == "GAD-7":
        return GAD7_QUESTIONS
    raise ValueError(f"Unsupported assessment type: {assessment_type}")


def get_option_label(value: int) -> str:
    for opt in STANDARD_OPTIONS:
        if opt["value"] == value:
            return opt["label"]
    raise ValueError(f"Invalid response value: {value}. Must be 0, 1, 2, or 3.")


def score_phq9(responses: Dict[int, int]) -> Tuple[int, str, str, bool]:
    """
    Deterministically calculate PHQ-9 total score, severity, interpretation, and item 9 flag.
    Established ranges:
      0-4: Minimal depression
      5-9: Mild depression
      10-14: Moderate depression
      15-19: Moderately severe depression
      20-27: Severe depression
    """
    if len(responses) != len(PHQ9_QUESTIONS):
        raise ValueError(f"PHQ-9 requires all {len(PHQ9_QUESTIONS)} responses.")

    total = sum(int(responses[i]) for i in range(len(PHQ9_QUESTIONS)))
    item9_flagged = int(responses.get(8, 0)) >= 1

    if total <= 4:
        severity = "Minimal"
        interpretation = (
            "Your responses fall in the minimal depression symptom range (0–4). "
            "Continue healthy self-care routines and monitor how you feel over time."
        )
    elif total <= 9:
        severity = "Mild"
        interpretation = (
            "Your responses fall in the mild depression symptom range (5–9). "
            "Self-guided CBT tools, regular sleep, and speaking with a trusted person or counselor can be helpful."
        )
    elif total <= 14:
        severity = "Moderate"
        interpretation = (
            "Your responses fall in the moderate depression symptom range (10–14). "
            "Consider scheduling a consultation with a doctor, counselor, or mental health professional."
        )
    elif total <= 19:
        severity = "Moderately Severe"
        interpretation = (
            "Your responses fall in the moderately severe depression symptom range (15–19). "
            "Professional evaluation and structured psychological or medical support are strongly recommended."
        )
    else:
        severity = "Severe"
        interpretation = (
            "Your responses fall in the severe depression symptom range (20–27). "
            "Please reach out promptly to a qualified mental health professional or healthcare provider for support."
        )

    return total, severity, interpretation, item9_flagged


def score_gad7(responses: Dict[int, int]) -> Tuple[int, str, str, bool]:
    """
    Deterministically calculate GAD-7 total score, severity, and interpretation.
    Established ranges:
      0-4: Minimal anxiety
      5-9: Mild anxiety
      10-14: Moderate anxiety
      15-21: Severe anxiety
    """
    if len(responses) != len(GAD7_QUESTIONS):
        raise ValueError(f"GAD-7 requires all {len(GAD7_QUESTIONS)} responses.")

    total = sum(int(responses[i]) for i in range(len(GAD7_QUESTIONS)))

    if total <= 4:
        severity = "Minimal"
        interpretation = (
            "Your responses fall in the minimal anxiety symptom range (0–4). "
            "Maintaining steady relaxation and mindfulness practices can support ongoing calm."
        )
    elif total <= 9:
        severity = "Mild"
        interpretation = (
            "Your responses fall in the mild anxiety symptom range (5–9). "
            "Breathing exercises, thought reframing, and monitoring triggers can be supportive."
        )
    elif total <= 14:
        severity = "Moderate"
        interpretation = (
            "Your responses fall in the moderate anxiety symptom range (10–14). "
            "Speaking with a mental health professional or primary care doctor is recommended."
        )
    else:
        severity = "Severe"
        interpretation = (
            "Your responses fall in the severe anxiety symptom range (15–21). "
            "Please consider seeking prompt support from a qualified healthcare or mental health professional."
        )

    return total, severity, interpretation, False


def score_assessment(assessment_type: str, responses: Dict[int, int]) -> Tuple[int, str, str, bool]:
    if assessment_type == "PHQ-9":
        return score_phq9(responses)
    if assessment_type == "GAD-7":
        return score_gad7(responses)
    raise ValueError(f"Unsupported assessment type: {assessment_type}")
