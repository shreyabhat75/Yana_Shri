import { useCallback, useEffect, useState } from "react";
import { calibrateSa, getLatestCalibration, saveCalibration } from "../services/api";
import { recordMicrophoneClip } from "../lib/audioRecorder";
import { useAuth } from "../contexts/AuthContext";
import { measureSteadySa } from "../lib/tonic";

const readStored = (key) => {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed?.reset || typeof parsed?.sa_freq === "number") {
      return parsed;
    }
    return null;
  } catch (error) {
    return null;
  }
};

const writeStored = (key, value) => {
  if (typeof window === "undefined") {
    return;
  }
  try {
    window.localStorage.setItem(key, JSON.stringify(value ?? { reset: true }));
  } catch (error) {
    // ignore quota errors
  }
};

const useCalibration = () => {
  const { user } = useAuth();
  const key = user?.username ? `yana.calibration.v2:user:${user.username}` : "yana.calibration.v2:guest";
  const [meta, setMeta] = useState(() => readStored(key));
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState(null);
  const saFreq = meta?.sa_freq ?? null;

  const remember = useCallback((value) => {
    setMeta(value);
    writeStored(key, value);
  }, [key]);

  useEffect(() => {
    const stored = readStored(key);
    setMeta(stored);
    if (stored) return;
    let canceled = false;
    getLatestCalibration().then((latest) => {
      // Never overwrite a manual setting or reset made during this request.
      if (!canceled && !readStored(key) && typeof latest?.sa_freq === "number") {
        remember(latest);
      }
    }).catch(() => {
      // Offline learners can still calibrate manually.
    });
    return () => { canceled = true; };
  }, [key, remember]);

  const calibrate = useCallback(
    async (duration = 3.0, onProgress = null) => {
      setError(null);
      try {
        const { blob, samples, sampleRate } = await recordMicrophoneClip({ duration, onVolumeChange: onProgress });
        const measured = measureSteadySa(samples, sampleRate);
        if (measured) return measured;
        setIsAnalyzing(true);
        const result = await calibrateSa({
          audioBlob: blob,
          duration,
        });
        return result;
      } catch (err) {
        setError(err?.code === "ECONNABORTED"
          ? "Analysis took too long. Record again or enter your Sa above."
          : err?.response?.data?.error || err?.message || "Calibration failed");
        throw err;
      } finally {
        setIsAnalyzing(false);
      }
    },
    []
  );

  const confirm = useCallback(
    async (result) => {
      if (!result || typeof result.sa_freq !== "number") {
        return null;
      }
      const next = {
        sa_freq: result.sa_freq,
        note_name: result.note_name,
        stability: result.stability,
        calibrated_at: new Date().toISOString(),
      };
      remember(next);
      try {
        await saveCalibration({
          sa_freq: result.sa_freq,
          note_name: result.note_name,
          stability: result.stability,
        });
      } catch (err) {
        // soft-fail: local state still updated
      }
      return next;
    },
    [remember]
  );

  const reset = useCallback(() => {
    remember(null);
    setError(null);
  }, [remember]);

  const setManual = useCallback((freq) => {
    const value = Number(freq);
    if (!Number.isFinite(value) || value <= 0) return;
    remember({
      sa_freq: value,
      note_name: null,
      stability: null,
      calibrated_at: new Date().toISOString(),
    });
  }, [remember]);

  return {
    saFreq,
    meta,
    isAnalyzing,
    error,
    isCalibrated: typeof saFreq === "number",
    calibrate,
    confirm,
    reset,
    setManual,
  };
};

export default useCalibration;
