import { createContext, useEffect, useRef, useState } from "react";
import { checkHealth } from "../services/api";

export const ConnectionContext = createContext("connecting");

export function useConnection() {
  const [status, setStatus] = useState("connecting");
  const retry = useRef(null);

  useEffect(() => {
    let timer;
    let failures = 0;
    let pending = null;

    const offline = () => {
      clearTimeout(timer);
      pending?.abort();
      pending = null;
      setStatus("offline");
    };

    const ping = async () => {
      if (navigator.onLine === false) return offline();
      if (pending) return;
      clearTimeout(timer);
      const controller = new AbortController();
      pending = controller;
      let healthy = false;
      try {
        healthy = await checkHealth(controller.signal);
      } catch {
        // A slow first response or a short network interruption gets one quick retry.
      }
      if (controller.signal.aborted) return;
      pending = null;
      failures = healthy ? 0 : failures + 1;
      setStatus(healthy ? "connected" : failures === 1 ? "connecting" : "offline");
      timer = setTimeout(ping, healthy ? 30000 : failures === 1 ? 1000 : 5000);
    };

    const reconnect = () => {
      if (pending) return;
      failures = 0;
      setStatus(current => current === "connected" ? current : "connecting");
      ping();
    };
    const resume = () => {
      if (document.visibilityState === "visible") reconnect();
    };

    retry.current = reconnect;
    ping();
    window.addEventListener("offline", offline);
    window.addEventListener("online", reconnect);
    document.addEventListener("visibilitychange", resume);
    return () => {
      clearTimeout(timer);
      pending?.abort();
      window.removeEventListener("offline", offline);
      window.removeEventListener("online", reconnect);
      document.removeEventListener("visibilitychange", resume);
    };
  }, []);

  return { status, retry: () => retry.current?.() };
}
