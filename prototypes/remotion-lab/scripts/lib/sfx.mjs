// Procedural sound design: every effect is synthesised by FFmpeg filters, so there is no
// third-party audio and no licence to track. Each entry is the FFmpeg input arguments.
const ev = (expr, d) => ["-f", "lavfi", "-i", `aevalsrc='${expr}':d=${d}:s=48000`];
export const SFX = {
  // pink noise band-passed, with a slow swell: steady rain on glass
  rain: ["-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.6:d=20:r=48000", "-af", "highpass=f=500,lowpass=f=7000,tremolo=f=0.15:d=0.3,afade=t=in:d=0.5"],
  // two close sines beat against each other (55 / 58.3 Hz) plus a faint octave: unease
  drone: [...ev("0.35*sin(2*PI*55*t)+0.28*sin(2*PI*58.3*t)+0.1*sin(2*PI*110.6*t)*(0.6+0.4*sin(2*PI*0.2*t))", 20), "-af", "lowpass=f=400"],
  // crack (bright noise burst) then a long brown-noise rumble
  thunder: ["-f", "lavfi", "-i", "anoisesrc=color=brown:amplitude=1:d=5:r=48000", "-af", "lowpass=f=260,volume=4,afade=t=in:d=0.05,afade=t=out:st=0.6:d=4.2"],
  // phone vibration: 170 Hz gated at 28 Hz, two pulses
  buzz: ev("0.5*sin(2*PI*170*t)*gt(sin(2*PI*28*t),0)*lt(mod(t,0.55),0.38)", 1.05),
  // heartbeat: lub-dub every 0.85 s, getting faster is left to the beat sheet
  heartbeat: [...ev("0.9*sin(2*PI*50*t)*exp(-28*mod(t,0.85))+0.6*sin(2*PI*46*t)*exp(-28*(mod(t,0.85)-0.26))*gte(mod(t,0.85),0.26)", 7), "-af", "lowpass=f=140,volume=2.2,afade=t=in:d=1.5,afade=t=out:st=5.5:d=1.5"],
  // three knocks: damped low tone with a noise transient
  knock: [...ev("(exp(-45*(t-0))*gte(t,0)+exp(-45*(t-0.38))*gte(t,0.38)+exp(-45*(t-0.74))*gte(t,0.74))*(0.8*sin(2*PI*95*t)+0.5*(random(0)*2-1))", 1.6), "-af", "lowpass=f=900,volume=2"],
  // voicemail static: band-limited white noise
  static: ["-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.25:d=1.6:r=48000", "-af", "highpass=f=900,lowpass=f=3500,tremolo=f=9:d=0.6,afade=t=in:d=0.05,afade=t=out:st=1.2:d=0.4"],
  // twist sting: low boom + dissonant cluster that swells then decays
  sting: [...ev("0.9*sin(2*PI*38*t)*exp(-1.6*t)+0.18*(sin(2*PI*220*t)+sin(2*PI*233.1*t)+sin(2*PI*311.1*t)+sin(2*PI*329.6*t))*min(1,t*6)*exp(-0.7*t)", 4.5), "-af", "lowpass=f=2500,volume=1.4"],
};
