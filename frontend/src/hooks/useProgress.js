import { useCallback, useEffect, useState } from "react";
import { getProgress } from "../services/api";

const useProgress = () => {
  const [progress, setProgress] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getProgress();
      setProgress(data || null);
      return data;
    } catch (err) {
      setError(err?.response?.data?.error || err?.message || "Failed to load progress");
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { progress, loading, error, refresh, setProgress };
};

export default useProgress;
