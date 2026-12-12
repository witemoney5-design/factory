// Genre sound library: every bed and effect is synthesised by FFmpeg (no third-party audio, no licences).
// Beds are 20 s loops; effects are one-shots. Names match genres/*.json "sound" lists.
const ev = (expr, d, af) => ["-f", "lavfi", "-i", `aevalsrc='${expr}':d=${d}:s=48000`, ...(af ? ["-af", af] : [])];
const noise = (color, d, af, amp = 0.5) => ["-f", "lavfi", "-i", `anoisesrc=color=${color}:amplitude=${amp}:d=${d}:r=48000`, "-af", af];
export const BEDS = {
  hum: ev("0.30*sin(2*PI*60*t)+0.15*sin(2*PI*120*t)+0.06*sin(2*PI*180.4*t)*(0.7+0.3*sin(2*PI*0.25*t))", 20, "lowpass=f=700"),
  pad: ev("0.12*(sin(2*PI*220*t)+sin(2*PI*277.2*t)+sin(2*PI*329.6*t))*(0.6+0.4*sin(2*PI*0.08*t))+0.08*sin(2*PI*110*t)", 20, "lowpass=f=1600,aecho=0.6:0.5:400|700:0.25|0.2"),
  "choir-pad": ev("0.1*(sin(2*PI*196*t)+sin(2*PI*196.9*t)+sin(2*PI*233.1*t)+sin(2*PI*293.7*t)+sin(2*PI*294.6*t))*(0.6+0.4*sin(2*PI*0.06*t))", 20, "lowpass=f=1800,aecho=0.7:0.6:600|900:0.3|0.25"),
  wind: noise("pink", 20, "bandpass=f=500:width_type=o:w=1.5,tremolo=f=0.12:d=0.6,volume=1.6"),
  clock: ev("0.5*sin(2*PI*2400*t)*exp(-120*mod(t,1))+0.35*sin(2*PI*1800*t)*exp(-120*mod(t+0.5,1))", 20, "highpass=f=900"),
  "piano-pad": ev("0.22*sin(2*PI*261.6*t)*exp(-1.2*mod(t,2.4))+0.18*sin(2*PI*329.6*t)*exp(-1.2*mod(t-0.6,2.4))*gte(mod(t,2.4),0.6)+0.16*sin(2*PI*392*t)*exp(-1.2*mod(t-1.2,2.4))*gte(mod(t,2.4),1.2)+0.14*sin(2*PI*493.9*t)*exp(-1.2*mod(t-1.8,2.4))*gte(mod(t,2.4),1.8)", 19.2, "lowpass=f=2500,aecho=0.6:0.5:300:0.3"),
  "room-tone": noise("brown", 20, "lowpass=f=300,volume=0.6", 0.3),
  "drum-pad": ev("0.8*sin(2*PI*55*t)*exp(-9*mod(t,1.5))+0.3*sin(2*PI*70*t)*exp(-12*mod(t-0.75,1.5))*gte(mod(t,1.5),0.75)", 19.5, "lowpass=f=300,volume=1.5"),
  "air-pad": ev("0.1*(sin(2*PI*174.6*t)+sin(2*PI*261.6*t)+sin(2*PI*349.2*t))*(0.5+0.5*sin(2*PI*0.05*t))", 20, "lowpass=f=1200,aecho=0.8:0.7:800|1300:0.35|0.3"),
  "pluck-loop": ev("0.3*sin(2*PI*392*t)*exp(-14*mod(t,0.5))*lt(mod(t,4),2)+0.3*sin(2*PI*523.3*t)*exp(-14*mod(t,0.5))*gte(mod(t,4),2)+0.2*sin(2*PI*196*t)*exp(-8*mod(t,1))", 20, "lowpass=f=3000"),
};
export const FX = {
  signal: ev("0.35*sin(2*PI*(900+300*sin(2*PI*3*t))*t)*lt(mod(t,0.4),0.25)", 2.4, "highpass=f=400,afade=t=out:st=2:d=0.4"),
  beep: ev("0.35*sin(2*PI*1320*t)*lt(t,0.09)+0.35*sin(2*PI*1760*t)*gte(t,0.16)*lt(t,0.25)", 0.4),
  chime: ev("0.3*(sin(2*PI*1046.5*t)+0.6*sin(2*PI*1568*t))*exp(-3*t)", 2.5),
  bell: ev("0.4*(sin(2*PI*220*t)+0.6*sin(2*PI*440.7*t)+0.4*sin(2*PI*567*t)+0.25*sin(2*PI*892*t))*exp(-0.9*t)", 5, "lowpass=f=4000"),
  tick: ev("0.6*sin(2*PI*2600*t)*exp(-150*t)", 0.2),
  whoosh: noise("white", 0.8, "bandpass=f=1200:width_type=o:w=2,afade=t=in:d=0.35,afade=t=out:st=0.4:d=0.4,volume=1.5"),
  pop: ev("0.6*sin(2*PI*(500-1800*t)*t)*exp(-25*t)", 0.3),
  boing: ev("0.5*sin(2*PI*(180+120*sin(2*PI*9*t)*exp(-3*t))*t)*exp(-2.5*t)", 1.2),
  crash: noise("white", 1.6, "lowpass=f=6000,afade=t=out:st=0.05:d=1.5,volume=1.2", 0.9),
  ember: ev("0.25*(sin(2*PI*880*t)+sin(2*PI*1318.5*t)+0.5*sin(2*PI*1760*t))*exp(-1.8*t)*min(1,t*8)", 2.6, "aecho=0.6:0.5:180:0.3"),
};
