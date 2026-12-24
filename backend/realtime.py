import time
import io
import wave
import struct
import numpy as np
import librosa

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except Exception:
    sd = None
    SOUNDDEVICE_AVAILABLE = False

from utils import SA_FREQ, SWARA_RATIOS, SWARA_VARIANT_RATIOS, LESSONS
from swara_detection import freq_to_swara


SAMPLERATE = 22050
DURATION = 2.0
LONG_DURATION = 3.0
MIN_DURATION = 1.0
MAX_DURATION = 6.0


def generate_reference_tone(swara, sa_freq=SA_FREQ, duration=2.0, samplerate=SAMPLERATE):
    ratio = SWARA_RATIOS.get(swara)
    if ratio is None:
        ratio = SWARA_VARIANT_RATIOS.get(swara)
    if ratio is None:
        return None
    freq = sa_freq * ratio

    t = np.linspace(0, duration, int(samplerate * duration), endpoint=False)
    fade_len = int(samplerate * 0.1)
    envelope = np.ones_like(t)
    envelope[:fade_len] = np.linspace(0, 1, fade_len)
    envelope[-fade_len:] = np.linspace(1, 0, fade_len)

    audio = np.sin(2 * np.pi * freq * t) * envelope * 0.5
    audio_16bit = (audio * 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(samplerate)
        wf.writeframes(audio_16bit.tobytes())

    return buf.getvalue()


def record_audio(duration=DURATION, samplerate=SAMPLERATE):
    if not SOUNDDEVICE_AVAILABLE or sd is None:
        raise RuntimeError("Server-side audio recording hardware is not available. Audio must be captured on the client.")
    duration = max(MIN_DURATION, min(MAX_DURATION, float(duration)))
    try:
        audio = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1)
        sd.wait()
        return audio.flatten()
    except Exception as exc:
        raise RuntimeError(f"Server-side audio capture failed: {exc}")


def detect_pitch(audio, fmin="C2", fmax="C7"):
    pitch = librosa.yin(
        audio,
        fmin=librosa.note_to_hz(fmin),
        fmax=librosa.note_to_hz(fmax),
    )
    pitch = pitch[~np.isnan(pitch)]
    if len(pitch) == 0:
        return None, None
    median_pitch = float(np.median(pitch))
    stability = float(np.std(pitch) / max(1e-6, np.mean(pitch)))
    stability_score = max(0.0, 1.0 - stability)
    return median_pitch, stability_score


def feedback_for_pitch(pitch, expected_swara, sa_freq=SA_FREQ, expected_ratio=None):
    if pitch is None:
        return "No sound detected", 0.0

    detected = freq_to_swara(pitch, sa_freq=sa_freq)
    ratio = expected_ratio if expected_ratio else SWARA_VARIANT_RATIOS.get(expected_swara, SWARA_RATIOS.get(expected_swara, 1.0))
    expected_freq = sa_freq * ratio
    deviation = pitch - expected_freq
    deviation_ratio = abs(deviation) / expected_freq
    # More forgiving: use 4.0 instead of 6.0 so confidence drops slower
    confidence = max(0.0, 1.0 - deviation_ratio * 4.0)

    # Note match: exact match, or Sa' in high octave register (pitch >= 1.7 * sa_freq)
    is_note_match = (detected == expected_swara) or (
        expected_swara == "Sa'" and (detected == "Sa" or detected == "Sa'") and pitch >= sa_freq * 1.7
    )

    if is_note_match:
        return "Correct", confidence

    if deviation > 0:
        return "Too Sharp", confidence
    return "Too Flat", confidence


def guidance_for_feedback(feedback, pitch, expected_swara, sa_freq, stability_score, confidence, expected_ratio=None):
    if feedback == "No sound detected":
        return (
            "We couldn't hear any sound. Make sure you are close to the microphone "
            "and playing clearly. If using an external mic, check the connection."
        )
    if feedback == "Correct":
        if stability_score is not None and stability_score < 0.7:
            return (
                f"Your pitch is right for {expected_swara}, but the note wavers. "
                "Try sustaining with even bow pressure and a steady finger placement."
            )
        if stability_score is not None and stability_score < 0.98:
            return (
                f"Your pitch centers on {expected_swara} and moves around it. "
                "For a gamaka, keep the movement controlled. For a straight note, "
                "hold the finger steady and keep bow pressure even."
            )
        return (
            f"Excellent! Your {expected_swara} is accurate and stable. "
            "Keep this consistency as you move to the next swara."
        )

    expected_freq = sa_freq * (expected_ratio if expected_ratio else SWARA_RATIOS.get(expected_swara, 1.0))
    cents = 0
    if pitch and expected_freq:
        cents = 1200 * np.log2(pitch / expected_freq)

    if feedback == "Too Sharp":
        advice = (
            f"Your pitch ({pitch:.1f} Hz) is {cents:+.0f} cents sharper than {expected_swara}. "
        )
        if cents > 50:
            advice += (
                "Your finger may be too far up the string. Slide it slightly toward the "
                "scroll (lower pitch). Also try reducing bow pressure slightly."
            )
        else:
            advice += (
                "Ease up on bow pressure or check that your finger isn't pressing too hard "
                "on the string."
            )
        return advice

    if feedback == "Too Flat":
        advice = (
            f"Your pitch ({pitch:.1f} Hz) is {cents:+.0f} cents flatter than {expected_swara}. "
        )
        if cents < -50:
            advice += (
                "Your finger may need to move up the string toward the bridge. "
                "Apply slightly more bow weight and check your finger placement."
            )
        else:
            advice += (
                "Apply a little more bow pressure and ensure your finger is firmly "
                "pressing the string down."
            )
        return advice

    return "Keep practicing. Focus on matching the reference tone closely."


def run_lesson(lesson_name="lesson1"):
    lesson = LESSONS.get(lesson_name)
    if not lesson:
        raise ValueError(f"Unknown lesson: {lesson_name}")

    print("\nReal-time Violin Trainer\n")
    correct_count = 0

    for target in lesson:
        print(f"Play: {target}")
        time.sleep(1.0)
        audio = record_audio()
        pitch, stability = detect_pitch(audio)
        feedback, confidence = feedback_for_pitch(pitch, target)
        if feedback == "Correct":
            correct_count += 1
        print(f"Detected pitch: {pitch:.2f} Hz" if pitch else "Detected pitch: None")
        print(f"Stability score: {stability:.2f}" if stability else "Stability score: None")
        print(f"Confidence: {confidence:.2f}")
        print(f"Feedback: {feedback}\n")

    accuracy = (correct_count / len(lesson)) * 100.0
    print(f"Final accuracy: {accuracy:.2f}%")


if __name__ == "__main__":
    run_lesson("lesson1")
