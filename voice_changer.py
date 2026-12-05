# -*- coding: utf-8 -*-
"""Voice Changer realtime cho OBS / game (Windows).
Mic -> [đổi giọng] -> VB-CABLE Input. OBS/game chọn "CABLE Output" làm micro."""
import math
import threading
import numpy as np

SR = 48000
BLOCK = 480          # 10 ms
REF_F0 = 308.0       # cao độ trung bình của giọng mẫu (đo từ file tham chiếu)


def detect_f0(x, sr=SR):
    """Đo cao độ giọng (Hz) bằng autocorrelation. Trả về None nếu không có tiếng nói."""
    fr = int(0.03 * sr)
    f = []
    for i in range(0, len(x) - fr, fr):
        s = x[i:i + fr].astype(float)
        if np.sqrt((s * s).mean()) < 0.01:
            continue
        s = s - s.mean()
        ac = np.correlate(s, s, "full")[fr - 1:]
        lo, hi = int(sr / 450), int(sr / 70)
        k = lo + np.argmax(ac[lo:hi])
        if ac[k] / (ac[0] + 1e-12) > 0.5:
            f.append(sr / k)
    return float(np.median(f)) if f else None


class PitchShifter:
    """Đổi cao độ realtime bằng 2 đầu đọc trượt trên vòng đệm."""

    def __init__(self, sr=SR, window_ms=40):
        self.W = int(sr * window_ms / 1000)
        self.hist = np.zeros(self.W + BLOCK * 4 + 8, dtype=np.float64)
        self.d = 0.0

    def process(self, x, semitones):
        ratio = 2.0 ** (semitones / 12.0)
        n = len(x)
        H = len(self.hist)
        if abs(semitones) < 1e-3:
            self.hist = np.concatenate([self.hist, x])[-H:]
            return x.copy()
        ext = np.concatenate([self.hist, x])
        i = np.arange(n)
        W = self.W
        dA = (self.d + (1.0 - ratio) * (i + 1)) % W
        dB = (dA + W / 2.0) % W
        out = np.zeros(n)
        for d in (dA, dB):
            pos = H + i - d
            i0 = np.floor(pos).astype(np.int64)
            fr = pos - i0
            s = ext[i0] * (1 - fr) + ext[i0 + 1] * fr
            out += s * np.sin(np.pi * d / W) ** 2
        self.d = dA[-1]
        self.hist = ext[-H:]
        return out


class VoiceEngine:
    def __init__(self):
        self.shifter = PitchShifter()
        self.semitones = 0.0
        self.gain = 1.0
        self.gate = 0.01
        self.level = 0.0
        self.ring_hz = 0.0
        self._phase = 0
        self._gate_open = 0.0

    def process(self, x):
        x = x.astype(np.float64)
        rms = float(np.sqrt(np.mean(x * x)) + 1e-12)
        self.level = rms
        target = 1.0 if rms >= self.gate else 0.0
        self._gate_open += (target - self._gate_open) * 0.3
        y = self.shifter.process(x, self.semitones) * self._gate_open
        if self.ring_hz > 0:
            t = (np.arange(len(y)) + self._phase) / SR
            y = y * (0.35 + 0.65 * np.sin(2 * np.pi * self.ring_hz * t))
            self._phase += len(y)
        return np.clip(y * self.gain, -1.0, 1.0).astype(np.float32)


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox
    import sounddevice as sd

    engine = VoiceEngine()
    state = {"stream": None, "measured": None}

    root = tk.Tk()
    root.title("Voice Changer")
    root.geometry("480x560")
    root.resizable(False, False)
    pad = dict(padx=12, pady=4)

    def devices(kind):
        names = []
        for idx, d in enumerate(sd.query_devices()):
            key = "max_input_channels" if kind == "in" else "max_output_channels"
            if d[key] > 0:
                ha = sd.query_hostapis(d["hostapi"])["name"]
                names.append("%d: %s [%s]" % (idx, d["name"], ha))
        return names

    def pick(names, keyword=None):
        for n in names:
            if keyword and keyword.lower() in n.lower() and "MME" in n:
                return n
        for n in names:
            if keyword and keyword.lower() in n.lower():
                return n
        for n in names:
            if "MME" in n:
                return n
        return names[0] if names else ""

    ins, outs = devices("in"), devices("out")
    ttk.Label(root, text="Micro của bạn:").pack(anchor="w", **pad)
    cb_in = ttk.Combobox(root, values=ins, state="readonly", width=62)
    cb_in.set(pick(ins)); cb_in.pack(**pad)
    ttk.Label(root, text="Đầu ra (chọn CABLE Input để vào OBS/game):").pack(anchor="w", **pad)
    cb_out = ttk.Combobox(root, values=outs, state="readonly", width=62)
    cb_out.set(pick(outs, "CABLE Input")); cb_out.pack(**pad)

    lbl_semi = ttk.Label(root, text="")
    lbl_semi.pack(anchor="w", padx=12, pady=(12, 0))
    v_semi = tk.DoubleVar(value=0.0)
    ttk.Scale(root, from_=-12, to=18, variable=v_semi, length=440,
              command=lambda _=None: sync()).pack(**pad)

    lbl_gain = ttk.Label(root, text="")
    lbl_gain.pack(anchor="w", padx=12)
    v_gain = tk.DoubleVar(value=1.0)
    ttk.Scale(root, from_=0.1, to=3.0, variable=v_gain, length=440,
              command=lambda _=None: sync()).pack(**pad)

    lbl_info = ttk.Label(root, text="Chưa đo giọng.", wraplength=440)
    lbl_info.pack(anchor="w", padx=12, pady=(8, 0))

    def sync():
        engine.semitones = float(v_semi.get())
        engine.gain = float(v_gain.get())
        lbl_semi.config(text="Cao độ: %+.1f nửa cung" % engine.semitones)
        lbl_gain.config(text="Âm lượng: %.1fx" % engine.gain)

    def auto_match():
        """Ghi 3 giây giọng bạn, tính cao độ, tự chỉnh để khớp giọng mẫu (~308 Hz)."""
        btn_match.config(state="disabled")
        lbl_info.config(text="Hãy nói bình thường trong 3 giây...")
        root.update()
        try:
            rec = sd.rec(int(3 * SR), samplerate=SR, channels=1, dtype="float32",
                         device=int(cb_in.get().split(":")[0]))
            sd.wait()
            f0 = detect_f0(rec[:, 0])
            if not f0:
                lbl_info.config(text="Không nghe thấy giọng. Hãy thử lại, nói gần micro hơn.")
            else:
                semi = 12 * math.log2(REF_F0 / f0)
                semi = max(-12, min(18, semi))
                v_semi.set(round(semi, 1)); sync()
                lbl_info.config(text="Giọng bạn khoảng %.0f Hz. Đã chỉnh +%.1f nửa cung để khớp giọng mẫu. "
                                     "Nếu nghe còn thấp/cao, kéo thanh cao độ thêm."
                                     % (f0, semi) if semi >= 0 else
                                     "Giọng bạn khoảng %.0f Hz. Đã chỉnh %.1f nửa cung. "
                                     "Nếu nghe còn thấp/cao, kéo thanh cao độ thêm." % (f0, semi))
        except Exception as e:
            messagebox.showerror("Lỗi micro", str(e))
        btn_match.config(state="normal")

    btn_match = ttk.Button(root, text="Tự động khớp giọng (nói 3 giây)", command=auto_match)
    btn_match.pack(pady=6, ipadx=10)
    sync()

    def callback(indata, outdata, frames, time_info, status):
        outdata[:, :] = engine.process(indata[:, 0])[:, None]

    btn = ttk.Button(root, text="▶ BẮT ĐẦU")

    def toggle():
        if state["stream"] is None:
            try:
                i = int(cb_in.get().split(":")[0]); o = int(cb_out.get().split(":")[0])
                st = sd.Stream(samplerate=SR, blocksize=BLOCK, device=(i, o), channels=(1, 2),
                               dtype="float32", callback=callback, latency="low")
                st.start(); state["stream"] = st
                btn.config(text="■ DỪNG")
            except Exception as e:
                messagebox.showerror("Không mở được thiết bị", str(e))
        else:
            state["stream"].stop(); state["stream"].close(); state["stream"] = None
            btn.config(text="▶ BẮT ĐẦU")

    btn.config(command=toggle)
    btn.pack(pady=8, ipadx=30, ipady=6)

    meter = ttk.Progressbar(root, length=440, maximum=100)
    meter.pack(**pad)

    def tick():
        meter["value"] = min(100, engine.level * 600)
        root.after(50, tick)
    tick()

    def on_close():
        if state["stream"] is not None:
            state["stream"].stop(); state["stream"].close()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
