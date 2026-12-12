// ปรับคีย์โดยความเร็วไม่เปลี่ยน: phase vocoder (แบบ Bernsee) ทีละช่องเสียง
// ratio = อัตราส่วนความถี่ (2 ** (ครึ่งเสียง / 12)); ratio 1 ส่งเสียงเดิมผ่าน (หน่วงเท่ากันเสมอ เวลาไม่กระโดด)
const N = 2048, OS = 4, STEP = N / OS, LAT = N - STEP, HALF = N / 2;
const WIN = new Float32Array(N);
for (let k = 0; k < N; k++) WIN[k] = 0.5 - 0.5 * Math.cos(2 * Math.PI * k / N);
const EXPECT = 2 * Math.PI * STEP / N;

// FFT แบบ radix-2 ในที่ (re, im ยาว N)
const REV = new Uint32Array(N);
for (let i = 0, bits = Math.log2(N); i < N; i++) {
  let r = 0; for (let b = 0; b < bits; b++) r |= ((i >> b) & 1) << (bits - 1 - b);
  REV[i] = r;
}
const COS = new Float32Array(HALF), SIN = new Float32Array(HALF);
for (let i = 0; i < HALF; i++) { COS[i] = Math.cos(2 * Math.PI * i / N); SIN[i] = Math.sin(2 * Math.PI * i / N); }
function fft(re, im, inv){
  for (let i = 0; i < N; i++) { const j = REV[i]; if (j > i) { let t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; } }
  const sg = inv ? 1 : -1;
  for (let size = 2; size <= N; size <<= 1) {
    const h = size >> 1, step = N / size;
    for (let s = 0; s < N; s += size) {
      for (let k = 0; k < h; k++) {
        const c = COS[k * step], sn = sg * SIN[k * step];
        const a = s + k, b = a + h;
        const tr = re[b] * c - im[b] * sn, ti = re[b] * sn + im[b] * c;
        re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
      }
    }
  }
}

// แบบ Laroche–Dolson: หายอดคลื่นในสเปกตรัม แล้วย้าย "ทั้งก้อน" รอบยอดไปที่ความถี่ใหม่
// (คงรูปหน้าต่างและเฟสระหว่างช่องข้าง ๆ ไว้) เสียงไม่หายและไม่ก้องแบบ phase vocoder ธรรมดา
class Channel {
  constructor(){
    const H = HALF + 1;
    this.inF = new Float32Array(N); this.outF = new Float32Array(N); this.acc = new Float32Array(2 * N);
    this.re = new Float32Array(N); this.im = new Float32Array(N);
    this.mag = new Float32Array(H); this.ph = new Float32Array(H); this.lastPh = new Float32Array(H);
    this.srcPh = new Float32Array(H);  // เฟสที่สังเคราะห์ให้ช่องต้นทาง k ในเฟรมก่อน
    this.sM = new Float32Array(H); this.sP = new Float32Array(H); this.peaks = new Int32Array(H);
  }
  frame(ratio){
    const {inF, re, im, mag, ph, lastPh, srcPh, sM, sP, peaks, acc, outF} = this;
    for (let k = 0; k < N; k++) { re[k] = inF[k] * WIN[k]; im[k] = 0; }
    fft(re, im, false);
    let max = 0;
    for (let k = 0; k <= HALF; k++) { mag[k] = Math.hypot(re[k], im[k]); ph[k] = Math.atan2(im[k], re[k]); if (mag[k] > max) max = mag[k]; }
    let np = 0;
    const floor = max * 1e-5;
    for (let k = 1; k < HALF; k++) if (mag[k] > floor && mag[k] > mag[k - 1] && mag[k] >= mag[k + 1]) peaks[np++] = k;
    sM.fill(0); sP.fill(0);
    for (let p = 0; p < np; p++) {
      const kp = peaks[p];
      // ขอบเขตของยอดนี้: จุดต่ำสุดระหว่างยอดข้าง ๆ
      let lo = p ? peaks[p - 1] : 0, hi = p + 1 < np ? peaks[p + 1] : HALF;
      if (p) { let m = lo; for (let k = lo; k < kp; k++) if (mag[k] < mag[m]) m = k; lo = m + 1; }
      if (p + 1 < np) { let m = kp; for (let k = kp; k <= hi; k++) if (mag[k] < mag[m]) m = k; hi = m; }
      // ความถี่จริงของยอด (หน่วยช่อง) จากเฟสที่เปลี่ยนไปจากเฟรมก่อน
      let d = ph[kp] - lastPh[kp] - kp * EXPECT;
      d -= 2 * Math.PI * Math.round(d / (2 * Math.PI));
      const f = kp + d * OS / (2 * Math.PI);
      const shift = Math.round(kp * ratio) - kp;
      const peakPh = srcPh[kp] + 2 * Math.PI * f * ratio * STEP / N;
      for (let k = lo; k <= hi; k++) {
        const j = k + shift; if (j < 0 || j > HALF) continue;
        const phase = peakPh + ph[k] - ph[kp];
        srcPh[k] = phase;
        if (mag[k] > sM[j]) sP[j] = phase;
        sM[j] += mag[k];
      }
    }
    lastPh.set(ph);
    for (let k = 0; k <= HALF; k++) {
      srcPh[k] -= 2 * Math.PI * Math.round(srcPh[k] / (2 * Math.PI));  // กันตัวเลขโตจนเสียความละเอียด
      re[k] = sM[k] * Math.cos(sP[k]); im[k] = sM[k] * Math.sin(sP[k]);
    }
    for (let k = HALF + 1; k < N; k++) { re[k] = 0; im[k] = 0; }
    fft(re, im, true);
    const g = 4 / (HALF * OS) * 0.6667;  // ครึ่งสเปกตรัม ×2, Hann ซ้อน 4 ชั้นรวมได้ 1.5 เท่า
    for (let k = 0; k < N; k++) acc[k] += g * WIN[k] * re[k];
    outF.set(acc.subarray(0, STEP));
    acc.copyWithin(0, STEP); acc.fill(0, 2 * N - STEP);
    inF.copyWithin(0, STEP, N);
  }
}

class PitchShifter extends AudioWorkletProcessor {
  constructor(opt){
    super();
    const r0 = +opt?.processorOptions?.ratio;
    this.ratio = r0 > 0.25 && r0 < 4 ? r0 : 1; this.rover = LAT; this.ch = [new Channel(), new Channel()];
    this.port.onmessage = (e) => { const r = +e.data?.ratio; if (r > 0.25 && r < 4) this.ratio = r; };
  }
  process(inputs, outputs){
    const inp = inputs[0], out = outputs[0], n = out[0].length;
    const bypass = Math.abs(this.ratio - 1) < 1e-4;
    let rover = this.rover;
    for (let i = 0; i < n; i++) {
      for (let c = 0; c < 2; c++) {
        const C = this.ch[c], x = (inp[c] || inp[0])?.[i] ?? 0;
        const o = out[c] || out[0];
        // ratio 1: เสียงเดิมที่หน่วงเท่ากับตอนปรับคีย์ (LAT ตัวอย่าง)
        o[i] = bypass ? C.inF[rover - LAT] : C.outF[rover - LAT];
        C.inF[rover] = x;
      }
      if (++rover >= N) { rover = LAT; for (const C of this.ch) C.frame(this.ratio); }
    }
    this.rover = rover;
    return true;
  }
}
registerProcessor("pitch-shifter", PitchShifter);
