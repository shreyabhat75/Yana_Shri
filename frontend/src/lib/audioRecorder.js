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
 * Returns { blob, base64, duration, sampleRate }.
 */
export async function recordMicrophoneClip({
  duration = 2.0,
  onVolumeChange = null,
} = {}) {
  if (!navigator?.mediaDevices?.getUserMedia) {
    throw new Error("Microphone access is not supported by your browser or requires HTTPS.");
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    },
  });

  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  const audioContext = new AudioCtx();
  const sampleRate = audioContext.sampleRate;
  const source = audioContext.createMediaStreamSource(stream);

  // ScriptProcessor or Analyser for PCM capture
  const bufferSize = 4096;
  const processor = audioContext.createScriptProcessor(bufferSize, 1, 1);
  const recordedChunks = [];

  let volumeInterval = null;
  if (onVolumeChange) {
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 256;
    source.connect(analyser);
    const dataArray = new Uint8Array(analyser.frequencyBinCount);

    volumeInterval = setInterval(() => {
      analyser.getByteFrequencyData(dataArray);
      let sum = 0;
      for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
      const avg = sum / dataArray.length;
      onVolumeChange(Math.min(1, avg / 128));
    }, 50);
  }

  processor.onaudioprocess = (e) => {
    const inputData = e.inputBuffer.getChannelData(0);
    recordedChunks.push(new Float32Array(inputData));
  };

  source.connect(processor);
  processor.connect(audioContext.destination);

  return new Promise((resolve, reject) => {
    setTimeout(async () => {
      try {
        if (volumeInterval) clearInterval(volumeInterval);
        if (onVolumeChange) onVolumeChange(0);

        // Disconnect & cleanup
        processor.disconnect();
        source.disconnect();
        stream.getTracks().forEach((track) => track.stop());
        await audioContext.close();

        // Concatenate all chunks
        let totalLength = 0;
        for (const chunk of recordedChunks) {
          totalLength += chunk.length;
        }

        const mergedSamples = new Float32Array(totalLength);
        let offset = 0;
        for (const chunk of recordedChunks) {
          mergedSamples.set(chunk, offset);
          offset += chunk.length;
        }

        const blob = encodeWAV(mergedSamples, sampleRate);
        const base64 = await blobToBase64(blob);

        resolve({
          blob,
          base64,
          duration: totalLength / sampleRate,
          sampleRate,
        });
      } catch (err) {
        reject(err);
      }
    }, Math.max(500, duration * 1000));
  });
}
