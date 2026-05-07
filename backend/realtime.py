import time
import sounddevice as sd
import numpy as np
import librosa

from utils import SA_FREQ, SWARA_RATIOS, LESSONS
from swara_detection import freq_to_swara


SAMPLERATE = 22050
DURATION = 2.0


def record_audio(duration=DURATION, samplerate=SAMPLERATE):
    audio = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1)
    sd.wait()
    return audio.flatten()


def detect_pitch(audio):
    pitch = librosa.yin(
        audio,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
    )
    pitch = pitch[~np.isnan(pitch)]
    if len(pitch) == 0:
        return None
    return float(np.median(pitch))


def feedback_for_pitch(pitch, expected_swara):
    if pitch is None:
        return "No sound detected"

    detected = freq_to_swara(pitch, sa_freq=SA_FREQ)
    expected_freq = SA_FREQ * SWARA_RATIOS[expected_swara]
    deviation = pitch - expected_freq

    if detected == expected_swara:
        return "Correct"

    if deviation > 0:
        return "Too Sharp"
    return "Too Flat"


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
        pitch = detect_pitch(audio)
        feedback = feedback_for_pitch(pitch, target)
        if feedback == "Correct":
            correct_count += 1
        print(f"Detected pitch: {pitch:.2f} Hz" if pitch else "Detected pitch: None")
        print(f"Feedback: {feedback}\n")

    accuracy = (correct_count / len(lesson)) * 100.0
    print(f"Final accuracy: {accuracy:.2f}%")


if __name__ == "__main__":
    run_lesson("lesson1")
