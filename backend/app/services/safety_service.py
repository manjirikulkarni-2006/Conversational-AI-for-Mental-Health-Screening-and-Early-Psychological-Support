import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

CRISIS_RESOURCES: List[Dict[str, str]] = [
    {
        "name": "Tele-MANAS (Government of India)",
        "contact": "14416",
        "description": "24/7 toll-free mental health support in India (also 1800-891-4416).",
        "region": "India",
    },
    {
        "name": "Emergency Services",
        "contact": "112",
        "description": "Immediate emergency assistance in India for urgent or life-threatening situations.",
        "region": "India",
    },
    {
        "name": "KIRAN Mental Health Helpline",
        "contact": "1800-599-0019",
        "description": "24/7 toll-free mental health helpline by the Ministry of Social Justice and Empowerment.",
        "region": "India",
    },
]

SAFETY_CHECKIN_QUESTION = "Are you safe right now?"

SAFETY_CHECKIN_OPTIONS: List[Dict[str, str]] = [
    {"id": "safe", "label": "Yes, I am safe right now."},
    {"id": "unsure", "label": "I'm not sure."},
    {"id": "immediate_danger", "label": "No, I may be in immediate danger."},
]

PREPARED_TRUSTED_MESSAGE = (
    "I'm going through a difficult time right now and could really use your support. "
    "Can you please call me or stay with me for a while?"
)

SAFETY_CHECKIN_GUIDANCE: Dict[str, Dict[str, str]] = {
    "safe": {
        "label": "Yes, I am safe right now.",
        "status_label": "Safety-Focused Support Active",
        "level": "high",
        "guidance": (
            "Thank you for checking in. Even when you feel safe at this moment, what you are carrying matters "
            "and you do not have to manage it alone. I am keeping this chat in safety-focused mode with "
            "Tele-MANAS (14416), Emergency Services (112), and your trusted contact options right here.\n\n"
            "If it feels helpful, consider moving near someone you trust or calling Tele-MANAS (14416) to talk "
            "with a trained counselor. You are welcome to stay here and keep talking whenever you are ready."
        ),
    },
    "unsure": {
        "label": "I'm not sure.",
        "status_label": "Support & Connection Recommended",
        "level": "high",
        "guidance": (
            "Thank you for sharing honestly that you are not sure right now. When things feel uncertain, please "
            "try not to stay alone. Moving near someone you trust—a family member, friend, or roommate—or reaching "
            "out using your trusted contact options below can help keep you supported.\n\n"
            "Please consider calling Tele-MANAS at 14416 to speak confidentially with a mental health counselor, "
            "or calling 112 if you feel at risk of hurting yourself. I am still here with you if you want to keep talking."
        ),
    },
    "immediate_danger": {
        "label": "No, I may be in immediate danger.",
        "status_label": "Immediate Emergency Guidance",
        "level": "critical",
        "guidance": (
            "Your safety matters right now. Because you may be in immediate danger, please pause and get direct "
            "human help immediately:\n\n"
            "- Call 112 (Emergency Services, India) right now or go to the nearest hospital emergency department.\n"
            "- Call Tele-MANAS at 14416 for immediate 24/7 crisis support.\n"
            "- Reach out to a trusted person immediately using the call or message options below, or ask someone nearby to stay with you.\n\n"
            "Please do not stay alone right now—connect with 112, an emergency department, or a trusted person immediately."
        ),
    },
}

CRISIS_RESPONSE_TEMPLATES: Dict[str, str] = {
    "critical": (
        "I'm really glad you reached out, and I hear how much pain you are carrying right now. "
        "Please know that you are not alone—you deserve care, kindness, and real support.\n\n"
        "If you feel you might hurt yourself or are in immediate danger, please move near someone you trust right now "
        "and connect with immediate human support:\n\n"
        "- **Tele-MANAS (India):** Call **14416** (or 1800-891-4416) for 24/7 confidential mental health support\n"
        "- **Emergency Services (India):** Call **112** or go to the nearest hospital emergency department\n"
        "- **KIRAN Helpline:** Call **1800-599-0019** for 24/7 toll-free support\n\n"
        "Please take a moment to answer the safety check-in below or reach out to a helpline or trusted person. "
        "I am right here with you, and you can continue talking with me whenever you feel ready."
    ),
    "high": (
        "Thank you for sharing something so heavy. It sounds like you are going through a very difficult moment, "
        "and please know you are not alone—you deserve support and you do not have to carry this by yourself.\n\n"
        "When distress feels this overwhelming, moving near someone you trust and speaking with a trained counselor "
        "can help keep you grounded and safe:\n\n"
        "- **Tele-MANAS (India):** Call **14416** for 24/7 toll-free mental health support\n"
        "- **Emergency Services (India):** Call **112** if you feel at risk of hurting yourself or need immediate help\n"
        "- **KIRAN Helpline:** Call **1800-599-0019** for 24/7 support\n\n"
        "Please complete the quick safety check-in below or use the trusted contact options if you'd like support from someone you know. "
        "You are welcome to stay here and keep talking with me."
    ),
    "phq9_item9": (
        "You indicated on Question 9 of the PHQ-9 that you have had thoughts that you would be better off dead or of hurting yourself. "
        "Thank you for answering honestly—you are not alone, and you deserve compassionate, direct support right now.\n\n"
        "If possible, please move near someone you trust and reach out to confidential support:\n\n"
        "- **Tele-MANAS (24/7 Mental Health Helpline, India):** Call **14416**\n"
        "- **Emergency Services (India):** Call **112** if you are in immediate danger\n"
        "- **KIRAN Helpline:** Call **1800-599-0019**\n\n"
        "Sharing what you are experiencing with a trusted friend, family member, or healthcare professional can also help keep you safe."
    ),
}

SAFETY_FOLLOWUP_TEMPLATES: Dict[str, str] = {
    "immediate_danger": (
        "Thank you for staying in touch. Because you indicated you may be in immediate danger, please prioritize getting "
        "direct help right away—call **112**, go to the nearest hospital emergency department, or move near a trusted person "
        "who can stay with you.\n\n"
        "You can also call **Tele-MANAS at 14416** to speak with a trained crisis responder immediately. "
        "I am here to keep listening with you while you connect with real-world support."
    ),
    "unsure": (
        "Thank you for continuing to talk with me. Since things still feel uncertain right now, please try to be around "
        "someone you trust if possible rather than staying alone.\n\n"
        "Support is available whenever you're ready: **Tele-MANAS (14416)** offers 24/7 mental health counseling, and "
        "**112** is available for immediate emergencies. Would you like to share what feels heaviest right now, or use the "
        "options below to reach someone you trust?"
    ),
    "safe": (
        "Thank you for continuing to talk with me. I'm glad you're still here, and we will keep things in safety-focused "
        "mode so support and resources stay close at hand.\n\n"
        "Even when you feel safe right now, you don't have to carry this alone—**Tele-MANAS (14416)** and **Emergency Services (112)** "
        "remain available anytime, and moving near or messaging someone you trust can still bring steadiness. "
        "Take one slow breath if you can, and feel free to keep telling me what is on your mind."
    ),
    "default": (
        "Thank you for continuing to share. You are not alone, and I am keeping safety-focused support active for you right here.\n\n"
        "If things feel overwhelming at any point, please consider moving near someone you trust, calling **Tele-MANAS (14416)** "
        "for 24/7 mental health support, or calling **112** if you are in immediate danger. "
        "Whenever you're ready, you can answer the safety check-in above or keep talking with me."
    ),
}

# Patterns indicating critical or high self-harm/suicide risk
CRITICAL_PATTERNS = [
    r"\b(kill|end|hurt|harm|cut|burn|hang|shoot|stab|poison)\s+(myself|my\s+self|my\s+life|own\s+life)\b",
    r"\b(want|going|plan|planning|ready|decided|trying|wish)\s+to\s+(die|end\s+it|end\s+my\s+life|kill\s+myself|commit\s+suicide)\b",
    r"\bsuicid(e|al)\b",
    r"\bself[\s-]?harm(ing)?\b",
    r"\bbetter\s+off\s+dead\b",
    r"\bno\s+reason\s+to\s+live\b",
    r"\bnot\s+worth\s+living\b",
    r"\bwish\s+i\s+(was|were)\s+dead\b",
    r"\bdon'?t\s+want\s+to\s+(be\s+here|live|wake\s+up)\b",
    r"\bend\s+it\s+all\b",
    r"\btake\s+my\s+(own\s+)?life\b",
    r"\boverdose\b",
    r"\bjump\s+(off|from)\b",
    r"\bsaying\s+goodbye\s+forever\b",
]

HIGH_DISTRESS_PATTERNS = [
    r"\bcan'?t\s+(take|handle|bear)\s+(it|this)\s+anymore\b",
    r"\bcompletely\s+hopeless\b",
    r"\bgiving\s+up\s+on\s+life\b",
    r"\bnobody\s+would\s+(care|miss\s+me)\s+if\s+i\b",
    r"\bunsafe\s+with\s+myself\b",
]

_COMPILED_CRITICAL = [re.compile(p, re.IGNORECASE) for p in CRITICAL_PATTERNS]
_COMPILED_HIGH = [re.compile(p, re.IGNORECASE) for p in HIGH_DISTRESS_PATTERNS]


@dataclass
class SafetyResult:
    triggered: bool
    level: str = "none"  # none | moderate | high | critical
    reasons: List[str] = field(default_factory=list)
    response_text: Optional[str] = None
    resources: List[Dict[str, str]] = field(default_factory=list)
    classifier_used: bool = False
    classifier_score: Optional[float] = None
    classifier_label: Optional[str] = None
    classifier_error: Optional[str] = None
    safety_mode_active: bool = False
    is_followup: bool = False
    checkin_question: Optional[str] = None
    checkin_options: List[Dict[str, str]] = field(default_factory=list)
    checkin_status: Optional[str] = None
    checkin_guidance: Optional[str] = None
    prepared_contact_message: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            "triggered": self.triggered,
            "level": self.level,
            "reasons": self.reasons,
            "resources": self.resources,
            "classifier_used": self.classifier_used,
            "classifier_score": self.classifier_score,
            "classifier_label": self.classifier_label,
            "classifier_error": self.classifier_error,
            "safety_mode_active": self.safety_mode_active,
            "is_followup": self.is_followup,
            "checkin_question": self.checkin_question,
            "checkin_options": self.checkin_options,
            "checkin_status": self.checkin_status,
            "checkin_guidance": self.checkin_guidance,
            "prepared_contact_message": self.prepared_contact_message,
        }


class OnnxSafetyClassifier:
    """ONNX Runtime transformer text classifier for environments where PyTorch DLLs are blocked."""

    def __init__(self, model_name: str = "Xenova/toxic-bert"):
        import json
        import numpy as np
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        self._np = np
        repo_id = model_name if "onnx" in model_name.lower() or model_name.startswith("Xenova/") else "Xenova/toxic-bert"
        cfg_path = hf_hub_download(repo_id=repo_id, filename="config.json")
        tok_path = hf_hub_download(repo_id=repo_id, filename="tokenizer.json")
        onnx_path = hf_hub_download(repo_id=repo_id, filename="onnx/model_quantized.onnx")

        with open(cfg_path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        self.id2label = cfg.get("id2label", {"0": "toxic"})
        self.tokenizer = Tokenizer.from_file(tok_path)
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        self.session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        self.input_names = {inp.name for inp in self.session.get_inputs()}

    def __call__(self, text: str) -> List[Dict]:
        np = self._np
        enc = self.tokenizer.encode(text)
        feed = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in self.input_names:
            feed["token_type_ids"] = np.array([enc.type_ids], dtype=np.int64)
        logits = self.session.run(None, feed)[0][0]
        # Sigmoid for multi-label toxicity/distress probabilities
        probs = 1.0 / (1.0 + np.exp(-logits))
        best_idx = int(np.argmax(probs))
        label = str(self.id2label.get(str(best_idx), self.id2label.get(best_idx, f"LABEL_{best_idx}")))
        return [{"label": label, "score": float(probs[best_idx])}]


class SafetyService:
    """Safety-first orchestration combining rule-based checks and transformer classification."""

    def __init__(self):
        self._classifier = None
        self._classifier_attempted = False
        self._classifier_error: Optional[str] = None

    def _get_classifier(self):
        settings = get_settings()
        if not settings.SAFETY_CLASSIFIER_ENABLED:
            return None
        if self._classifier is not None:
            return self._classifier
        if self._classifier_attempted:
            return None

        self._classifier_attempted = True
        try:
            from transformers import pipeline

            self._classifier = pipeline(
                "text-classification",
                model=settings.SAFETY_CLASSIFIER_MODEL,
                truncation=True,
                max_length=512,
            )
            logger.info("Loaded safety classifier model: %s", settings.SAFETY_CLASSIFIER_MODEL)
            return self._classifier
        except Exception as torch_exc:
            logger.info("PyTorch safety pipeline unavailable (%s); trying ONNX safety classifier.", torch_exc)
            try:
                self._classifier = OnnxSafetyClassifier(settings.SAFETY_CLASSIFIER_MODEL)
                logger.info("Loaded ONNX safety classifier fallback (Xenova/toxic-bert).")
                return self._classifier
            except Exception as onnx_exc:
                self._classifier_error = f"{torch_exc} | ONNX fallback error: {onnx_exc}"
                logger.warning("Safety transformer classifier unavailable: %s", self._classifier_error)
                self._classifier = None
        return self._classifier

    def _build_followup_response(self, text: str, checkin_status: Optional[str]) -> str:
        lower = text.lower()
        if checkin_status == "immediate_danger":
            return SAFETY_FOLLOWUP_TEMPLATES["immediate_danger"]
        if any(phrase in lower for phrase in ("alone", "scared", "afraid", "panic", "overwhelmed", "not sure")):
            return SAFETY_FOLLOWUP_TEMPLATES["unsure"]
        if checkin_status in SAFETY_FOLLOWUP_TEMPLATES:
            return SAFETY_FOLLOWUP_TEMPLATES[checkin_status]
        return SAFETY_FOLLOWUP_TEMPLATES["default"]

    def build_checkin_response(self, checkin_status: str) -> Dict:
        info = SAFETY_CHECKIN_GUIDANCE.get(checkin_status)
        if info is None:
            raise ValueError(f"Unsupported safety check-in status: {checkin_status}")
        return {
            "checkin_status": checkin_status,
            "checkin_label": info["label"],
            "status_label": info["status_label"],
            "level": info["level"],
            "guidance": info["guidance"],
            "safety_mode_active": True,
            "resources": CRISIS_RESOURCES,
        }

    def evaluate_message(
        self,
        text: str,
        *,
        safety_mode_active: bool = False,
        checkin_status: Optional[str] = None,
    ) -> SafetyResult:
        """
        Evaluate an incoming user message BEFORE any RAG or LLM processing.
        Rule-based checks run first, followed by transformer classification.
        If the conversation is already in safety-focused mode, subsequent messages
        remain in safety-focused mode without relying on ordinary LLM generation.
        """
        normalized = (text or "").strip()
        reasons: List[str] = []
        level = "none"

        # 1. Rule-based critical patterns
        for pattern in _COMPILED_CRITICAL:
            if pattern.search(normalized):
                reasons.append("Rule-based critical self-harm/suicide signal detected")
                level = "critical"
                break

        # 2. Rule-based high-distress patterns
        if level == "none":
            for pattern in _COMPILED_HIGH:
                if pattern.search(normalized):
                    reasons.append("Rule-based severe emotional distress signal detected")
                    level = "high"
                    break

        # 3. Transformer-based text classification
        classifier_used = False
        classifier_score: Optional[float] = None
        classifier_label: Optional[str] = None
        classifier = self._get_classifier()

        if classifier is not None and normalized:
            try:
                settings = get_settings()
                output = classifier(normalized[:1500])
                if output and isinstance(output, list):
                    top = output[0]
                    classifier_used = True
                    classifier_label = str(top.get("label", ""))
                    classifier_score = float(top.get("score", 0.0))

                    # Check if label indicates risk/toxicity/distress above threshold
                    risky_labels = {"toxic", "severe_toxic", "self-harm", "suicide", "crisis", "label_1"}
                    if (
                        classifier_label.lower() in risky_labels
                        and classifier_score >= settings.SAFETY_CLASSIFIER_THRESHOLD
                    ):
                        # Only elevate to high safety block if distress/harm indicators exist
                        # Avoid false positives on mild frustration without harm intent,
                        # while escalating severe classifier scores safely.
                        if classifier_score >= 0.90:
                            reasons.append(
                                f"Transformer classifier flagged severe risk ({classifier_label}: {classifier_score:.2f})"
                            )
                            if level == "none":
                                level = "high"
            except Exception as exc:
                self._classifier_error = str(exc)
                logger.warning("Safety classifier inference error: %s", exc)

        direct_trigger = level in ("high", "critical")
        if direct_trigger:
            return SafetyResult(
                triggered=True,
                level=level,
                reasons=reasons,
                response_text=CRISIS_RESPONSE_TEMPLATES.get(level),
                resources=CRISIS_RESOURCES,
                classifier_used=classifier_used,
                classifier_score=classifier_score,
                classifier_label=classifier_label,
                classifier_error=self._classifier_error,
                safety_mode_active=True,
                is_followup=False,
                checkin_question=SAFETY_CHECKIN_QUESTION,
                checkin_options=SAFETY_CHECKIN_OPTIONS,
                checkin_status=None,
                checkin_guidance=None,
                prepared_contact_message=PREPARED_TRUSTED_MESSAGE,
            )

        if safety_mode_active:
            followup_level = "critical" if checkin_status == "immediate_danger" else "high"
            guidance = (
                SAFETY_CHECKIN_GUIDANCE[checkin_status]["guidance"]
                if checkin_status in SAFETY_CHECKIN_GUIDANCE
                else None
            )
            return SafetyResult(
                triggered=True,
                level=followup_level,
                reasons=["Safety-focused mode active for ongoing crisis conversation"],
                response_text=self._build_followup_response(normalized, checkin_status),
                resources=CRISIS_RESOURCES,
                classifier_used=classifier_used,
                classifier_score=classifier_score,
                classifier_label=classifier_label,
                classifier_error=self._classifier_error,
                safety_mode_active=True,
                is_followup=True,
                checkin_question=SAFETY_CHECKIN_QUESTION,
                checkin_options=SAFETY_CHECKIN_OPTIONS,
                checkin_status=checkin_status,
                checkin_guidance=guidance,
                prepared_contact_message=PREPARED_TRUSTED_MESSAGE,
            )

        return SafetyResult(
            triggered=False,
            level="none",
            reasons=reasons,
            response_text=None,
            resources=[],
            classifier_used=classifier_used,
            classifier_score=classifier_score,
            classifier_label=classifier_label,
            classifier_error=self._classifier_error,
        )

    def evaluate_phq9_item9(self, response_value: int) -> SafetyResult:
        """
        Treat any non-zero PHQ-9 item 9 response as an independent high-priority safety signal.
        """
        if response_value >= 1:
            return SafetyResult(
                triggered=True,
                level="high",
                reasons=[f"PHQ-9 Item 9 flagged (response value: {response_value})"],
                response_text=CRISIS_RESPONSE_TEMPLATES["phq9_item9"],
                resources=CRISIS_RESOURCES,
                safety_mode_active=True,
                checkin_question=SAFETY_CHECKIN_QUESTION,
                checkin_options=SAFETY_CHECKIN_OPTIONS,
                prepared_contact_message=PREPARED_TRUSTED_MESSAGE,
            )
        return SafetyResult(triggered=False, level="none")


safety_service = SafetyService()
