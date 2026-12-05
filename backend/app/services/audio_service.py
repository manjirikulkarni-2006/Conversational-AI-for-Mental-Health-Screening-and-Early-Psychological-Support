import math
from pathlib import Path
from typing import Any, Dict, List
import wave

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import AudioTrack

SAMPLE_RATE = 22050

AUDIO_CATEGORIES = [
    {"id": "rain_ocean_forest", "label": "Rain, Ocean & Forest"},
    {"id": "nature_white_noise", "label": "Nature & White Noise"},
    {"id": "relaxation_music_piano", "label": "Relaxation Music & Piano"},
    {"id": "guided_breathing_meditation", "label": "Guided Breathing & Sleep Meditation"},
    {"id": "mindfulness", "label": "Mindfulness Audio"},
]

CURATED_AUDIO_TRACKS: List[Dict[str, Any]] = [
    {
        "slug": "gentle-rain-ambience",
        "title": "Gentle Rain on Leaves",
        "description": "Soft, steady rainfall ambience layered with warm low-frequency patter to calm racing thoughts before rest.",
        "category": "rain_ocean_forest",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["rain", "sleep", "calm", "nature"],
    },
    {
        "slug": "calm-ocean-waves",
        "title": "Calm Evening Ocean Waves",
        "description": "Slow, rhythmic coastal surf rising and receding smoothly to encourage slow diaphragmatic breathing.",
        "category": "rain_ocean_forest",
        "duration_seconds": 32,
        "duration_label": "0:32 (Loop)",
        "tags": ["ocean", "waves", "sleep", "relaxation"],
    },
    {
        "slug": "quiet-forest-breeze",
        "title": "Quiet Forest Canopy Breeze",
        "description": "Gentle woodland air movement paired with delicate harmonic chimes for grounding and focus.",
        "category": "rain_ocean_forest",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["forest", "wind", "nature", "grounding"],
    },
    {
        "slug": "night-meadow-ambience",
        "title": "Evening Meadow Ambience",
        "description": "Soft twilight nature ambience with gentle rhythmic crickets and warm night air texture.",
        "category": "nature_white_noise",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["night", "nature", "sleep", "meadow"],
    },
    {
        "slug": "warm-pink-white-noise",
        "title": "Warm Pink & White Noise",
        "description": "Balanced, soft-spectrum pink and white noise engineered without harsh highs to mask sudden room sounds.",
        "category": "nature_white_noise",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["white noise", "pink noise", "focus", "sleep"],
    },
    {
        "slug": "soft-ambient-piano",
        "title": "Soft Ambient Piano Reflections",
        "description": "Warm original piano chord progression (Cmaj7 – Am7 – Fmaj7 – G6) played gently for stress relief.",
        "category": "relaxation_music_piano",
        "duration_seconds": 32,
        "duration_label": "0:32 (Loop)",
        "tags": ["piano", "music", "calm", "study"],
    },
    {
        "slug": "evening-lullaby-pad",
        "title": "Evening Harmonics & Warm Pad",
        "description": "Slow-evolving warm harmonic tones designed to ease evening tension and transition toward sleep.",
        "category": "relaxation_music_piano",
        "duration_seconds": 32,
        "duration_label": "0:32 (Loop)",
        "tags": ["music", "sleep", "ambient", "evening"],
    },
    {
        "slug": "guided-box-breathing-4444",
        "title": "Guided 4-4-4-4 Breathing Tone Cue",
        "description": "Audio pace cue for box breathing: 4s rising inhale tone, 4s hold chime, 4s falling exhale tone, 4s quiet rest.",
        "category": "guided_breathing_meditation",
        "duration_seconds": 32,
        "duration_label": "0:32 (Loop)",
        "tags": ["breathing", "4-4-4-4", "guided", "anxiety"],
    },
    {
        "slug": "deep-sleep-meditation-bowl",
        "title": "Deep Sleep Singing Bowl Meditation",
        "description": "Resonant warm singing bowl overtones with a slow breathing cadence for deep sleep meditation.",
        "category": "guided_breathing_meditation",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["sleep meditation", "bowl", "guided", "sleep"],
    },
    {
        "slug": "mindful-grounding-chime",
        "title": "Mindful Grounding Chime & Drone",
        "description": "Gentle mindfulness bell intervals resting over a warm, low harmonic drone to anchor attention.",
        "category": "mindfulness",
        "duration_seconds": 30,
        "duration_label": "0:30 (Loop)",
        "tags": ["mindfulness", "meditation", "grounding", "chime"],
    },
]


def _lowpass_noise(n_samples: int, seed: int, alpha: float = 0.08) -> np.ndarray:
    rng = np.random.default_rng(seed)
    white = rng.normal(0.0, 1.0, n_samples)
    out = np.empty(n_samples, dtype=np.float64)
    prev = 0.0
    for i in range(n_samples):
        prev = prev + alpha * (white[i] - prev)
        out[i] = prev
    peak = np.max(np.abs(out)) or 1.0
    return out / peak


def _loop_crossfade(signal: np.ndarray, fade_samples: int = 2205) -> np.ndarray:
    """Apply smooth edge taper so seamless looping produces zero clicks."""
    n = len(signal)
    f = min(fade_samples, n // 4)
    ramp = 0.5 * (1.0 - np.cos(np.pi * np.arange(f) / f))
    out = signal.copy()
    out[:f] *= ramp
    out[-f:] *= ramp[::-1]
    return out


def _write_wav(path: Path, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.95, 0.95)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _synthesize_track(slug: str, duration_seconds: int) -> np.ndarray:
    n = SAMPLE_RATE * duration_seconds
    t = np.linspace(0.0, float(duration_seconds), n, endpoint=False)

    if slug == "gentle-rain-ambience":
        base = _lowpass_noise(n, seed=101, alpha=0.14) * 0.42
        hiss = _lowpass_noise(n, seed=102, alpha=0.35) * 0.14
        rng = np.random.default_rng(103)
        drops = np.zeros(n)
        for idx in rng.integers(0, n - 400, size=90):
            dt = np.arange(400) / SAMPLE_RATE
            drops[idx : idx + 400] += 0.12 * np.exp(-dt * 45.0) * np.sin(2 * np.pi * rng.uniform(900, 1800) * dt)
        return _loop_crossfade(base + hiss + drops)

    if slug == "calm-ocean-waves":
        surf = _lowpass_noise(n, seed=201, alpha=0.07)
        swell = 0.25 + 0.45 * (0.5 * (1.0 - np.cos(2 * np.pi * t / 8.0))) ** 1.6
        deep = 0.06 * np.sin(2 * np.pi * 65.0 * t) * swell
        return _loop_crossfade(surf * swell + deep)

    if slug == "quiet-forest-breeze":
        breeze = _lowpass_noise(n, seed=301, alpha=0.06) * (0.25 + 0.18 * np.sin(2 * np.pi * t / 10.0))
        chimes = np.zeros(n)
        for start_s, freq in [(2.5, 523.25), (9.0, 659.25), (16.5, 587.33), (23.0, 783.99)]:
            idx = int(start_s * SAMPLE_RATE)
            length = min(int(3.2 * SAMPLE_RATE), n - idx)
            dt = np.arange(length) / SAMPLE_RATE
            env = np.exp(-dt * 1.4) * np.minimum(1.0, dt * 40.0)
            chimes[idx : idx + length] += 0.15 * env * np.sin(2 * np.pi * freq * dt)
        return _loop_crossfade(breeze + chimes)

    if slug == "night-meadow-ambience":
        air = _lowpass_noise(n, seed=401, alpha=0.05) * 0.24
        pulse = (0.5 + 0.5 * np.sin(2 * np.pi * 2.2 * t)) ** 4
        cricket = 0.05 * pulse * np.sin(2 * np.pi * 2400.0 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * t / 6.0))
        return _loop_crossfade(air + cricket)

    if slug == "warm-pink-white-noise":
        pink = _lowpass_noise(n, seed=501, alpha=0.18) * 0.36
        brown = _lowpass_noise(n, seed=502, alpha=0.04) * 0.28
        return _loop_crossfade(pink + brown)

    if slug == "soft-ambient-piano":
        chords = [
            [261.63, 329.63, 392.00, 493.88],  # Cmaj7
            [220.00, 261.63, 329.63, 392.00],  # Am7
            [174.61, 220.00, 261.63, 329.63],  # Fmaj7
            [196.00, 246.94, 293.66, 329.63],  # G6
        ]
        sig = np.zeros(n)
        bar_len = duration_seconds / 4.0
        for b_idx, chord in enumerate(chords):
            for n_idx, freq in enumerate(chord):
                start_s = b_idx * bar_len + n_idx * 0.45
                idx = int(start_s * SAMPLE_RATE)
                length = min(int(5.5 * SAMPLE_RATE), n - idx)
                if length <= 0:
                    continue
                dt = np.arange(length) / SAMPLE_RATE
                env = np.exp(-dt * 0.75) * np.minimum(1.0, dt * 35.0)
                tone = 0.7 * np.sin(2 * np.pi * freq * dt) + 0.2 * np.sin(4 * np.pi * freq * dt)
                sig[idx : idx + length] += 0.16 * env * tone
        return _loop_crossfade(sig)

    if slug == "evening-lullaby-pad":
        freqs = [146.83, 220.00, 293.66, 369.99, 440.00]  # D major warm pad
        sig = np.zeros(n)
        for i, f in enumerate(freqs):
            swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / (8.0 + i * 2.0) + i)
            sig += (0.14 / (1 + i * 0.25)) * swell * np.sin(2 * np.pi * f * t)
        return _loop_crossfade(sig)

    if slug == "guided-box-breathing-4444":
        sig = np.zeros(n)
        cycle_len = 16  # 4s inhale, 4s hold, 4s exhale, 4s rest
        for cyc in range(duration_seconds // cycle_len):
            base_idx = cyc * cycle_len * SAMPLE_RATE
            # 4s Inhale: smooth pitch rise 220 -> 330 Hz
            inhale_n = 4 * SAMPLE_RATE
            dt = np.arange(inhale_n) / SAMPLE_RATE
            freq_in = 220.0 + (110.0 * (dt / 4.0))
            phase_in = 2 * np.pi * np.cumsum(freq_in) / SAMPLE_RATE
            env_in = np.sin(np.pi * dt / 4.0)
            sig[base_idx : base_idx + inhale_n] += 0.25 * env_in * np.sin(phase_in)
            # 4s Hold: gentle steady chime at 330 Hz
            hold_idx = base_idx + 4 * SAMPLE_RATE
            dt_h = np.arange(4 * SAMPLE_RATE) / SAMPLE_RATE
            sig[hold_idx : hold_idx + 4 * SAMPLE_RATE] += 0.12 * np.exp(-dt_h * 0.6) * np.sin(2 * np.pi * 330.0 * dt_h)
            # 4s Exhale: smooth pitch fall 330 -> 196 Hz
            ex_idx = base_idx + 8 * SAMPLE_RATE
            dt_ex = np.arange(4 * SAMPLE_RATE) / SAMPLE_RATE
            freq_ex = 330.0 - (134.0 * (dt_ex / 4.0))
            phase_ex = 2 * np.pi * np.cumsum(freq_ex) / SAMPLE_RATE
            env_ex = np.sin(np.pi * dt_ex / 4.0)
            sig[ex_idx : ex_idx + 4 * SAMPLE_RATE] += 0.25 * env_ex * np.sin(phase_ex)
        return _loop_crossfade(sig)

    if slug == "deep-sleep-meditation-bowl":
        sig = np.zeros(n)
        for strike_s in [0.5, 10.5, 20.5]:
            idx = int(strike_s * SAMPLE_RATE)
            length = min(int(9.5 * SAMPLE_RATE), n - idx)
            dt = np.arange(length) / SAMPLE_RATE
            env = np.exp(-dt * 0.35) * np.minimum(1.0, dt * 15.0)
            bowl = (
                0.55 * np.sin(2 * np.pi * 174.0 * dt)
                + 0.28 * np.sin(2 * np.pi * 348.5 * dt)
                + 0.15 * np.sin(2 * np.pi * 522.0 * dt)
            )
            sig[idx : idx + length] += 0.35 * env * bowl
        return _loop_crossfade(sig)

    # mindful-grounding-chime
    drone = 0.09 * np.sin(2 * np.pi * 136.1 * t) + 0.05 * np.sin(2 * np.pi * 204.15 * t)
    bells = np.zeros(n)
    for strike_s in [1.0, 11.0, 21.0]:
        idx = int(strike_s * SAMPLE_RATE)
        length = min(int(7.0 * SAMPLE_RATE), n - idx)
        dt = np.arange(length) / SAMPLE_RATE
        env = np.exp(-dt * 0.55) * np.minimum(1.0, dt * 30.0)
        bells[idx : idx + length] += 0.25 * env * (
            np.sin(2 * np.pi * 432.0 * dt) + 0.35 * np.sin(2 * np.pi * 864.0 * dt)
        )
    return _loop_crossfade(drone + bells)


def get_audio_file_path(slug: str) -> Path:
    settings = get_settings()
    return Path(settings.MEDIA_AUDIO_DIR) / f"{slug}.wav"


def ensure_audio_assets_and_seeded(db: Session) -> None:
    """
    Seed AudioTrack metadata in DB and generate genuine original WAV files on disk if absent.
    Large audio binaries live on filesystem/media directory, while DB stores metadata & references.
    """
    existing_slugs = {row[0] for row in db.query(AudioTrack.slug).all()}
    added = False
    for item in CURATED_AUDIO_TRACKS:
        slug = item["slug"]
        wav_path = get_audio_file_path(slug)
        if not wav_path.exists():
            samples = _synthesize_track(slug, item["duration_seconds"])
            _write_wav(wav_path, samples)

        if slug not in existing_slugs:
            db.add(
                AudioTrack(
                    slug=slug,
                    title=item["title"],
                    description=item["description"],
                    category=item["category"],
                    duration_seconds=item["duration_seconds"],
                    duration_label=item["duration_label"],
                    license_type="Original MindCare AI Audio (CC0)",
                    source_reference=f"media/audio/{slug}.wav",
                    tags=item["tags"],
                )
            )
            added = True
    if added:
        db.commit()
