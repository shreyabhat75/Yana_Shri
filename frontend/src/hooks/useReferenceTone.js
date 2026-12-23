import { useEffect, useRef } from "react";
import { useToast } from "../components/ToastProvider";
import { getReferenceToneUrl } from "../services/api";

export default function useReferenceTone(saFreq) {
  const player = useRef(null);
  const { notify } = useToast();

  const stopTone = () => player.current?.pause();
  useEffect(() => () => player.current?.pause(), []);

  const playTone = async (swara) => {
    if (!swara) return;
    // Reuse the element after a manual play on browsers that restrict autoplay.
    const audio = player.current ??= new Audio();
    audio.src = getReferenceToneUrl(swara, saFreq || 220);
    try {
      await audio.play();
    } catch (error) {
      if (error.name === "NotAllowedError") notify("Tap the reference button to hear the note.");
      else if (error.name !== "AbortError") notify("Could not play the tone. Try again.");
    }
  };

  return { playTone, stopTone };
}
