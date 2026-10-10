import { useState, useCallback, useRef, useEffect } from "react";
import { recordMicrophoneClip } from "../lib/audioRecorder";

export default function useAudioRecorder() {
  const [isRecording, setIsRecording] = useState(false);
  const [volume, setVolume] = useState(0);
  const [error, setError] = useState(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const recordClip = useCallback(async (duration = 2.0) => {
    setIsRecording(true);
    setError(null);
    setVolume(0);

    try {
      const result = await recordMicrophoneClip({
        duration,
        onVolumeChange: (vol) => {
          if (isMountedRef.current) {
            setVolume(vol);
          }
        },
      });
      return result;
    } catch (err) {
      const msg = err?.message || "Failed to access microphone";
      if (isMountedRef.current) {
        setError(msg);
      }
      throw err;
    } finally {
      if (isMountedRef.current) {
        setIsRecording(false);
        setVolume(0);
      }
    }
  }, []);

  const requestPermission = useCallback(async () => {
    try {
      if (!navigator?.mediaDevices?.getUserMedia) {
        throw new Error("Microphone API not supported on this browser.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());
      setError(null);
      return true;
    } catch (err) {
      setError(err?.message || "Microphone permission denied.");
      return false;
    }
  }, []);

  return {
    isRecording,
    volume,
    error,
    recordClip,
    requestPermission,
  };
}
