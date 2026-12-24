/**
 * Utilities for client-side microphone capture and WAV encoding.
 */

export function encodeWAV(samples, sampleRate) {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);

  function writeString(offset, string) {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }

  // RIFF header
  writeString(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(8, "WAVE");

  // Format chunk
  writeString(12, "fmt ");
  view.setUint32(16, 16, true); // Subchunk1Size (16 for PCM)
  view.setUint16(20, 1, true);  // AudioFormat (1 for PCM)
  view.setUint16(22, 1, true);  // NumChannels (1 mono)
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // ByteRate = sampleRate * 1 * 2
  view.setUint16(32, 2, true);  // BlockAlign = channels * bytesPerSample = 2
  view.setUint16(34, 16, true); // BitsPerSample = 16

  // Data chunk
  writeString(36, "data");
  view.setUint32(40, samples.length * 2, true);

  // PCM samples
  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }

  return new Blob([view], { type: "audio/wav" });
}

export function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

/**
 * Capture microphone audio for a specified duration in seconds.
 * Returns { blob, base64, samples, duration, sampleRate }.
 */
export async function recordMicrophoneClip({
  duration = 2.0,
  onVolumeChange = null,
} = {}) {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!navigator.mediaDevices?.getUserMedia || !AudioCtx) {
    throw new Error("Microphone unavailable. Open this page over HTTPS in Safari or Chrome.");
  }

  // Start Web Audio during the tap, before the permission prompt consumes the gesture.
  const audioContext = new AudioCtx();
  let stream, processor, source, volumeInterval;
  try {
    if (audioContext.state === "suspended") await audioContext.resume();
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    const sampleRate = audioContext.sampleRate;
    source = audioContext.createMediaStreamSource(stream);
    processor = audioContext.createScriptProcessor(4096, 1, 1);
    const chunks = [];

    if (onVolumeChange) {
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      volumeInterval = setInterval(() => {
        analyser.getByteFrequencyData(data);
        const total = data.reduce((sum, value) => sum + value, 0);
        onVolumeChange(Math.min(1, total / data.length / 128));
      }, 50);
    }

    processor.onaudioprocess = (event) => {
      chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
    };
    source.connect(processor);
    processor.connect(audioContext.destination);
    await new Promise((resolve) => setTimeout(resolve, Math.max(500, duration * 1000)));

    const totalLength = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
    if (!totalLength) throw new Error("Microphone recorded no audio. Return to this tab and try again.");
    const samples = new Float32Array(totalLength);
    let offset = 0;
    for (const chunk of chunks) {
      samples.set(chunk, offset);
      offset += chunk.length;
    }
    const blob = encodeWAV(samples, sampleRate);
    return { blob, base64: await blobToBase64(blob), samples, duration: totalLength / sampleRate, sampleRate };
  } catch (error) {
    if (error.name === "NotAllowedError") {
      throw new Error("Microphone permission denied. Allow microphone access in your browser’s site settings and try again.");
    }
    throw error;
  } finally {
    clearInterval(volumeInterval);
    stream?.getTracks().forEach((track) => track.stop());
    processor?.disconnect();
    source?.disconnect();
    await audioContext.close();
    onVolumeChange?.(0);
  }
}
