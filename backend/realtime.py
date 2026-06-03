import time
import sounddevice as sd
import numpy as np
import librosa

from utils import SA_FREQ, SWARA_RATIOS, LESSONS
from swara_detection import freq_to_swara


SAMPLERATE = 22050
DURATION = 2.0
LONG_DURATION = 3.0
MIN_DURATION = 1.0
MAX_DURATION = 6.0


def record_audio(duration=DURATION, samplerate=SAMPLERATE):
    duration = max(MIN_DURATION, min(MAX_DURATION, float(duration)))
    audio = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1)
    sd.wait()
    return audio.flatten()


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


def feedback_for_pitch(pitch, expected_swara, sa_freq=SA_FREQ):
    if pitch is None:
        return "No sound detected", 0.0

    detected = freq_to_swara(pitch, sa_freq=sa_freq)
    expected_freq = sa_freq * SWARA_RATIOS[expected_swara]
    deviation = pitch - expected_freq
    deviation_ratio = abs(deviation) / expected_freq
    confidence = max(0.0, 1.0 - deviation_ratio * 6.0)

    if detected == expected_swara:
        return "Correct", confidence

    if deviation > 0:
        return "Too Sharp", confidence
    return "Too Flat", confidence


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
