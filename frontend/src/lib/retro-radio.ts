/**
 * Self-contained 1980s-90s Retro Indian Lo-Fi Radio synthesizer using Web Audio API.
 * Plays a warm Raag Yaman-inspired (C Lydian) electric piano progression, soft tanpura
 * root+fifth drone, mellow sub-bass pulse, and subtle filtered cassette tape warmth.
 */

// Raag Yaman / C Lydian scale frequencies (Hz)
const SCALE = {
  G1: 49.0,
  B1: 61.74,
  C2: 65.41,
  D2: 73.42,
  C3: 130.81,
  G3: 196.0,
  C4: 261.63,
  D4: 293.66,
  E4: 329.63,
  Fs4: 369.99,
  G4: 392.0,
  A4: 440.0,
  B4: 493.88,
  C5: 523.25,
} as const;

type ChordStep = {
  bass: number;
  chord: readonly number[];
  melody: readonly (number | null)[];
};

// 4-bar nostalgic progression (~71 BPM, 8 eighth-note steps per bar = 32 steps)
const PROGRESSION: readonly ChordStep[] = [
  {
    bass: SCALE.C2,
    chord: [SCALE.C4, SCALE.E4, SCALE.G4, SCALE.B4],
    melody: [SCALE.E4, null, SCALE.Fs4, SCALE.G4, null, SCALE.B4, SCALE.A4, null],
  },
  {
    bass: SCALE.D2,
    chord: [SCALE.D4, SCALE.Fs4, SCALE.A4, SCALE.C5],
    melody: [SCALE.A4, null, SCALE.G4, SCALE.Fs4, null, SCALE.E4, SCALE.D4, null],
  },
  {
    bass: SCALE.B1,
    chord: [SCALE.D4, SCALE.Fs4, SCALE.G4, SCALE.B4],
    melody: [SCALE.G4, null, SCALE.A4, SCALE.B4, null, SCALE.G4, SCALE.Fs4, null],
  },
  {
    bass: SCALE.G1,
    chord: [SCALE.C4, SCALE.D4, SCALE.G4, SCALE.B4],
    melody: [SCALE.E4, null, SCALE.D4, SCALE.C4, null, SCALE.D4, SCALE.E4, null],
  },
];

const STEP_MS = 420; // ~71 BPM chill cassette lo-fi
const MASTER_HEADROOM = 0.34;

type AudioContextCtor = typeof AudioContext;

function getAudioContextCtor(): AudioContextCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    AudioContext?: AudioContextCtor;
    webkitAudioContext?: AudioContextCtor;
  };
  return win.AudioContext ?? win.webkitAudioContext ?? null;
}

export class RetroRadioEngine {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private warmFilter: BiquadFilterNode | null = null;
  private droneNodes: AudioNode[] = [];
  private timerId: ReturnType<typeof setInterval> | null = null;
  private stepIndex = 0;
  private volume = 0.7;
  private playing = false;

  isPlaying(): boolean {
    return this.playing;
  }

  setVolume(v: number): void {
    const clamped = Math.max(0, Math.min(1, Number.isFinite(v) ? v : 0.7));
    this.volume = clamped;
    if (this.ctx && this.masterGain) {
      const now = this.ctx.currentTime;
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setTargetAtTime(clamped * MASTER_HEADROOM, now, 0.04);
    }
  }

  start(): void {
    if (this.playing) return;
    this.playing = true;

    const Ctor = getAudioContextCtor();
    if (!Ctor) {
      // Gracefully no-op in SSR or headless test environments without Web Audio API
      return;
    }

    try {
      const ctx = new Ctor();
      this.ctx = ctx;
      if (ctx.state === "suspended") {
        void ctx.resume().catch(() => {});
      }

      const master = ctx.createGain();
      master.gain.setValueAtTime(0.0001, ctx.currentTime);
      master.gain.exponentialRampToValueAtTime(
        Math.max(0.0001, this.volume * MASTER_HEADROOM),
        ctx.currentTime + 0.35,
      );

      const warmFilter = ctx.createBiquadFilter();
      warmFilter.type = "lowpass";
      warmFilter.frequency.setValueAtTime(2400, ctx.currentTime);
      warmFilter.Q.setValueAtTime(0.7, ctx.currentTime);

      warmFilter.connect(master);
      master.connect(ctx.destination);

      this.masterGain = master;
      this.warmFilter = warmFilter;

      this.startDrone(ctx, warmFilter);
      this.startTapeHiss(ctx, master);

      this.stepIndex = 0;
      this.triggerStep();
      this.timerId = setInterval(() => this.triggerStep(), STEP_MS);
    } catch {
      // Ignore audio initialization failures cleanly
      this.cleanupAudioNodes();
    }
  }

  stop(): void {
    if (!this.playing && !this.ctx && !this.timerId) return;
    this.playing = false;
    this.cleanupAudioNodes();
  }

  private startDrone(ctx: AudioContext, dest: AudioNode): void {
    const droneFilter = ctx.createBiquadFilter();
    droneFilter.type = "lowpass";
    droneFilter.frequency.setValueAtTime(520, ctx.currentTime);

    const droneGain = ctx.createGain();
    droneGain.gain.setValueAtTime(0.075, ctx.currentTime);

    // Subtle slow breathing LFO for tanpura warmth
    const lfo = ctx.createOscillator();
    const lfoGain = ctx.createGain();
    lfo.type = "sine";
    lfo.frequency.setValueAtTime(0.18, ctx.currentTime);
    lfoGain.gain.setValueAtTime(0.02, ctx.currentTime);
    lfo.connect(lfoGain);
    lfoGain.connect(droneGain.gain);
    lfo.start();

    droneFilter.connect(droneGain);
    droneGain.connect(dest);

    const freqs: readonly [number, number][] = [
      [SCALE.C3, 0.55],
      [SCALE.G3, 0.35],
      [SCALE.C2, 0.25],
    ];
    this.droneNodes.push(lfo, lfoGain, droneFilter, droneGain);

    for (const [freq, level] of freqs) {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, ctx.currentTime);
      g.gain.setValueAtTime(level, ctx.currentTime);
      osc.connect(g);
      g.connect(droneFilter);
      osc.start();
      this.droneNodes.push(osc, g);
    }
  }

  private startTapeHiss(ctx: AudioContext, dest: AudioNode): void {
    const length = Math.max(1, Math.floor(ctx.sampleRate * 2));
    const buffer = ctx.createBuffer(1, length, ctx.sampleRate);
    const data = buffer.getChannelData(0);
    let last = 0;
    for (let i = 0; i < length; i += 1) {
      const white = Math.random() * 2 - 1;
      last = (last + 0.04 * white) / 1.04;
      data[i] = last * 1.8;
    }

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;

    const bandpass = ctx.createBiquadFilter();
    bandpass.type = "bandpass";
    bandpass.frequency.setValueAtTime(1500, ctx.currentTime);
    bandpass.Q.setValueAtTime(0.8, ctx.currentTime);

    const hissGain = ctx.createGain();
    hissGain.gain.setValueAtTime(0.018, ctx.currentTime);

    src.connect(bandpass);
    bandpass.connect(hissGain);
    hissGain.connect(dest);
    src.start();

    this.droneNodes.push(src, bandpass, hissGain);
  }

  private triggerStep(): void {
    if (!this.playing || !this.ctx || !this.warmFilter) return;
    const ctx = this.ctx;
    const dest = this.warmFilter;
    const now = ctx.currentTime;

    const barIdx = Math.floor(this.stepIndex / 8) % PROGRESSION.length;
    const beatStep = this.stepIndex % 8;
    const bar = PROGRESSION[barIdx];

    // Warm electric piano chord on beat 1 (step 0)
    if (beatStep === 0) {
      bar.chord.forEach((freq, i) => {
        this.playRhodesNote(ctx, dest, freq, now + i * 0.028, 2.4, 0.085);
      });
    }

    // Soft sub-bass pulse on steps 0 and 4
    if (beatStep === 0 || beatStep === 4) {
      this.playSubBass(ctx, dest, bar.bass, now, beatStep === 0 ? 0.14 : 0.09);
    }

    // Gentle Raag Yaman melodic motif
    const melodyFreq = bar.melody[beatStep];
    if (melodyFreq != null) {
      this.playRhodesNote(ctx, dest, melodyFreq, now, 1.15, 0.12);
    }

    this.stepIndex = (this.stepIndex + 1) % (PROGRESSION.length * 8);
  }

  private playRhodesNote(
    ctx: AudioContext,
    dest: AudioNode,
    freq: number,
    startTime: number,
    duration: number,
    peakGain: number,
  ): void {
    const osc = ctx.createOscillator();
    const overtone = ctx.createOscillator();
    const env = ctx.createGain();
    const overtoneGain = ctx.createGain();

    osc.type = "sine";
    osc.frequency.setValueAtTime(freq, startTime);

    overtone.type = "triangle";
    overtone.frequency.setValueAtTime(freq * 2, startTime);
    overtoneGain.gain.setValueAtTime(0.14, startTime);

    env.gain.setValueAtTime(0.0001, startTime);
    env.gain.linearRampToValueAtTime(peakGain, startTime + 0.03);
    env.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

    osc.connect(env);
    overtone.connect(overtoneGain);
    overtoneGain.connect(env);
    env.connect(dest);

    osc.start(startTime);
    overtone.start(startTime);
    osc.stop(startTime + duration + 0.05);
    overtone.stop(startTime + duration + 0.05);
  }

  private playSubBass(
    ctx: AudioContext,
    dest: AudioNode,
    freq: number,
    startTime: number,
    peakGain: number,
  ): void {
    const osc = ctx.createOscillator();
    const env = ctx.createGain();

    osc.type = "sine";
    osc.frequency.setValueAtTime(freq, startTime);

    env.gain.setValueAtTime(0.0001, startTime);
    env.gain.linearRampToValueAtTime(peakGain, startTime + 0.04);
    env.gain.exponentialRampToValueAtTime(0.0001, startTime + 0.9);

    osc.connect(env);
    env.connect(dest);

    osc.start(startTime);
    osc.stop(startTime + 0.95);
  }

  private cleanupAudioNodes(): void {
    if (this.timerId !== null) {
      clearInterval(this.timerId);
      this.timerId = null;
    }
    for (const node of this.droneNodes) {
      try {
        if ("stop" in node && typeof (node as AudioScheduledSourceNode).stop === "function") {
          (node as AudioScheduledSourceNode).stop();
        }
      } catch {
        // Already stopped
      }
      try {
        node.disconnect();
      } catch {
        // Ignore
      }
    }
    this.droneNodes = [];
    try {
      this.warmFilter?.disconnect();
    } catch {
      // Ignore
    }
    try {
      this.masterGain?.disconnect();
    } catch {
      // Ignore
    }
    this.warmFilter = null;
    this.masterGain = null;

    if (this.ctx) {
      const ctx = this.ctx;
      this.ctx = null;
      void ctx.close().catch(() => {});
    }
  }
}
