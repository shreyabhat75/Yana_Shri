// A steady open string can be measured before the API worker finishes
// starting. Only accept strong periodicity across the whole recording.
function framePitch(samples, start, rate) {
  const maxLag = Math.ceil(rate / 80);
  const length = maxLag * 3;
  let energy = 0;
  for (let i = 0; i < length; ++i) energy += samples[start + i] ** 2;
  if (energy / length < 0.001 ** 2) return null;

  // YIN cumulative mean normalized difference. The first deep minimum
  // identifies the fundamental period. Interpolate for sub-sample precision.
  const diff = new Float64Array(maxLag + 2);
  let sum = 0;
  for (let lag = 1; lag <= maxLag + 1; ++lag) {
    let error = 0;
    for (let i = start; i < start + length; ++i) {
      error += (samples[i] - samples[i + lag]) ** 2;
    }
    sum += error;
    diff[lag] = sum ? error * lag / sum : 1;
    if (lag < Math.floor(rate / 1000) + 1) continue;
    const left = diff[lag - 2], mid = diff[lag - 1], right = diff[lag];
    if (mid < 0.08 && mid < left && mid <= right) {
      const offset = (left - right) / (2 * (left + right - 2 * mid));
      return rate / (lag - 1 + offset);
    }
  }
  return null;
}

export function measureSteadySa(samples, rate) {
  if (!samples || rate < 8000 || rate > 96000 || samples.length < rate) return null;
  const pitches = [];
  for (let i = 1; i <= 9; ++i) {
    const pitch = framePitch(samples, Math.floor(samples.length * i / 10), rate);
    if (pitch >= 80 && pitch <= 1000) pitches.push(pitch);
  }
  if (pitches.length < 7) return null;
  pitches.sort((a, b) => a - b);
  const hz = pitches[Math.floor(pitches.length / 2)];
  const spread = Math.sqrt(pitches.reduce((s, p) => s + (p - hz) ** 2, 0) / pitches.length);
  if (spread / hz > 0.015) return null;
  const midi = Math.round(69 + 12 * Math.log2(hz / 440));
  const label = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"][midi % 12];
  return {
    sa_freq: hz,
    note_name: label + (Math.floor(midi / 12) - 1),
    stability: 1 - spread / hz,
    valid_frames: pitches.length,
    total_frames: 9,
    duration: samples.length / rate,
    fallback: false,
  };
}
