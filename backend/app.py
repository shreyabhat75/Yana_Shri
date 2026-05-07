import os
import argparse

from audio_processing import (
    extract_audio,
    load_audio,
    detect_pitch,
    smooth_pitch,
    save_pitch_plot,
)
from swara_detection import pitch_to_swaras
from evaluation import evaluate_performance
from utils import OUTPUT_DIR, SA_FREQ, LESSONS, ensure_dir, validate_file


def process_video(video_path, lesson_name="lesson1"):
    validate_file(video_path, "Video")
    ensure_dir(OUTPUT_DIR)

    audio_path = os.path.join(OUTPUT_DIR, "audio.wav")
    plot_path = os.path.join(OUTPUT_DIR, "pitch_plot.png")

    extract_audio(video_path, audio_path)
    y, sr = load_audio(audio_path)
    pitch = detect_pitch(y, sr)
    pitch = smooth_pitch(pitch)

    detected_swaras = pitch_to_swaras(pitch, sa_freq=SA_FREQ)
    expected_swaras = LESSONS.get(lesson_name, LESSONS["lesson1"])

    evaluation = evaluate_performance(detected_swaras, expected_swaras)
    save_pitch_plot(pitch, sr, SA_FREQ, plot_path)

    return {
        "audio_path": audio_path,
        "plot_path": plot_path,
        "detected_swaras": detected_swaras,
        "expected_swaras": expected_swaras,
        "evaluation": evaluation,
    }


def resolve_default_video_path():
    candidates = [
        os.path.join(os.path.dirname(__file__), "..", "test.mp4"),
        os.path.join(os.path.dirname(__file__), "..", "..", "test.mp4"),
    ]

    for path in candidates:
        abs_path = os.path.abspath(path)
        if os.path.isfile(abs_path):
            return abs_path

    return None


def main():
    parser = argparse.ArgumentParser(description="Violin lesson evaluation")
    parser.add_argument("--video", help="Path to input video")
    parser.add_argument("--lesson", default="lesson1", help="Lesson name")
    args = parser.parse_args()

    video_path = args.video or resolve_default_video_path()
    if not video_path:
        raise FileNotFoundError("Provide --video path to a practice video")

    results = process_video(video_path, lesson_name=args.lesson)

    print("Detected swaras (sample):")
    print(results["detected_swaras"][:30])
    print("Expected swaras:")
    print(results["expected_swaras"])
    print("Evaluation:")
    print(results["evaluation"])
    print(f"Plot saved to: {results['plot_path']}")


if __name__ == "__main__":
    main()
