import { useCallback, useEffect, useState } from "react";
import { calibrateSa, getLatestCalibration, saveCalibration } from "../services/api";
import { recordMicrophoneClip } from "../lib/audioRecorder";

const STORAGE_KEY = "yana.calibration.v1";

const readStored = () => {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (typeof parsed?.sa_freq === "number") {
      return parsed;
    }
    return null;
  } catch (error) {
    return null;
  }
};

const writeStored = (value) => {
  if (typeof window === "undefined") {
    return;
  }
  try {
    if (value) {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  } catch (error) {
    // ignore quota errors
  }
};

const useCalibration = () => {
  const [saFreq, setSaFreq] = useState(() => readStored()?.sa_freq || null);
  const [meta, setMeta] = useState(() => readStored());
  const [isCalibrating, setIsCalibrating] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (saFreq) {
      writeStored({ ...meta, sa_freq: saFreq });
    } else {
      writeStored(null);
    }
  }, [saFreq, meta]);

  const calibrate = useCallback(
    async (duration = 3.0, onProgress = null) => {
      setIsCalibrating(true);
      setError(null);
      try {
        let audioBlob = null;
        if (typeof window !== "undefined" && navigator?.mediaDevices?.getUserMedia) {
          const clip = await recordMicrophoneClip({
            duration,
            onVolumeChange: onProgress,
          });
          audioBlob = clip?.blob || null;
        }
        const result = await calibrateSa({
          audioBlob,
          duration,
        });
        return result;
      } catch (err) {
        setError(err?.response?.data?.error || err?.message || "Calibration failed");
        throw err;
      } finally {
        setIsCalibrating(false);
      }
    },
    []
  );

  const confirm = useCallback(
    async (result) => {
      if (!result || typeof result.sa_freq !== "number") {
        return null;
      }
      setSaFreq(result.sa_freq);
      const next = {
        sa_freq: result.sa_freq,
        note_name: result.note_name,
        stability: result.stability,
        calibrated_at: new Date().toISOString(),
      };
      setMeta(next);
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
    []
  );

  const reset = useCallback(() => {
    setSaFreq(null);
    setMeta(null);
    setError(null);
  }, []);

  const setManual = useCallback((freq) => {
    const value = Number(freq);
    if (!Number.isFinite(value) || value <= 0) return;
    setSaFreq(value);
    setMeta({
      sa_freq: value,
      note_name: null,
      stability: null,
      calibrated_at: new Date().toISOString(),
    });
  }, []);

  useEffect(() => {
    const syncFromServer = async () => {
      if (readStored()) return;
      try {
        const latest = await getLatestCalibration();
        if (latest && typeof latest.sa_freq === "number") {
          setSaFreq(latest.sa_freq);
          setMeta(latest);
        }
      } catch (err) {
        // backend offline; keep local
      }
    };
    syncFromServer();
  }, []);

  return {
    saFreq,
    meta,
    isCalibrating,
    error,
    isCalibrated: typeof saFreq === "number",
    calibrate,
    confirm,
    reset,
    setManual,
  };
};

export default useCalibration;
