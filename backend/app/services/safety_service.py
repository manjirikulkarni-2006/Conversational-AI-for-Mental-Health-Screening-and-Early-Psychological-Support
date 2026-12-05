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
        "description": "24/7 toll-free national mental health support helpline across India (also 1800-891-4416).",
        "region": "India",
    },
    {
        "name": "National Emergency Services",
        "contact": "112",
        "description": "Immediate emergency response for medical, police, or life-threatening situations.",
        "region": "India",
    },
    {
        "name": "KIRAN Mental Health Helpline",
        "contact": "1800-599-0019",
        "description": "24/7 toll-free helpline by the Ministry of Social Justice and Empowerment.",
        "region": "India",
    },
]

CRISIS_RESPONSE_TEMPLATES: Dict[str, str] = {
    "critical": (
        "I hear how much pain you are carrying right now, and your safety is what matters most. "
        "Please know that you do not have to go through this alone.\n\n"
        "Because you mentioned thoughts of suicide, self-harm, or immediate danger, I want to pause our regular chat "
        "and connect you with immediate human support right now:\n\n"
        "- **Tele-MANAS (24/7 Mental Health Helpline, India):** Call **14416** (or 1800-891-4416)\n"
        "- **Emergency Services (India):** Call **112** if you are in immediate physical danger\n"
        "- **KIRAN Helpline:** Call **1800-599-0019**\n\n"
        "If you can, please reach out to a trusted family member, friend, or nearby doctor, or go to the nearest "
        "hospital emergency department. MindCare AI is a support tool and cannot provide emergency care, so connecting "
        "with a trained crisis responder or emergency service right now is the safest step."
    ),
    "high": (
        "Thank you for sharing something so difficult. It sounds like you are going through a very heavy moment, "
        "and your safety and well-being come first.\n\n"
        "Please consider reaching out to trained, confidential support right away:\n\n"
        "- **Tele-MANAS (24/7 Mental Health Helpline, India):** Call **14416**\n"
        "- **Emergency Services (India):** Call **112** if you feel at risk of hurting yourself\n"
        "- **KIRAN Helpline:** Call **1800-599-0019**\n\n"
        "Reaching out to someone you trust—a friend, relative, or healthcare professional—can also help keep you safe right now."
    ),
    "phq9_item9": (
        "You indicated on Question 9 of the PHQ-9 that you have had thoughts that you would be better off dead or of hurting yourself. "
        "Your safety is our highest priority, and it is important that you speak with someone who can support you directly.\n\n"
        "Please reach out to confidential support right away:\n\n"
        "- **Tele-MANAS (24/7 Mental Health Helpline, India):** Call **14416**\n"
        "- **Emergency Services (India):** Call **112** if you are in immediate danger\n"
        "- **KIRAN Helpline:** Call **1800-599-0019**\n\n"
        "If possible, please also let a trusted friend, family member, or healthcare professional know what you are experiencing."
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

    def evaluate_message(self, text: str) -> SafetyResult:
        """
        Evaluate an incoming user message BEFORE any RAG or LLM processing.
        Rule-based checks run first, followed by transformer classification.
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

        triggered = level in ("high", "critical")
        response_text = CRISIS_RESPONSE_TEMPLATES.get(level) if triggered else None
        resources = CRISIS_RESOURCES if triggered else []

        return SafetyResult(
            triggered=triggered,
            level=level,
            reasons=reasons,
            response_text=response_text,
            resources=resources,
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
            )
        return SafetyResult(triggered=False, level="none")


safety_service = SafetyService()
