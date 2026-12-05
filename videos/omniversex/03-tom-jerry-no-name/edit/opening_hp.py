"""Hidden Pixel opening, measured on 5 of his Shorts (confirmed by Emmanuel 2026-12-04):
frames 0-2 = sharp cover (char + emotion + red mark + 1 word), 1 dark smear frame,
~8 frames vertical motion blur dropping into the first shot; sound = silence, short upward
sweep (1.5 -> 5.5 kHz, ~70 ms, ~20 dB under the hit), then a hit as the voice starts (~0.12 s).
Here: 4 frames are prepended (0.133 s) so the original boom lands on the first word, the
original white flash frames are replaced by a blur-drop of the first clear frame."""
import subprocess, sys, numpy as np, cv2, soundfile as sf
SRC, MIX, COVER, OUT = sys.argv[1:5]
W, H, FPS, PRE = 1080, 1920, 30, 4
# stream the video: only the first 7 frames are held in memory (holding all 1,300+ 1080p frames
# needed ~8 GB and filled the disk through the page file on 2026-12-04)
cap = cv2.VideoCapture(SRC); frames = []
for _ in range(7):
    ok, f = cap.read(); assert ok, "source too short"
    frames.append(f)
TOTAL_OUT = (int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) + PRE) / FPS   # exact length: never let audio trim video
cover = cv2.resize(cv2.imread(COVER), (W, H))
def vblur(img, k, dy=0):
    k = max(1, int(k)) | 1
    out = cv2.blur(img, (1, k)) if k > 1 else img.copy()
    return np.roll(out, int(dy), axis=0)
clear = frames[6]
new = [cover, cover, (vblur(cover, 260) * 0.22).astype(np.uint8), vblur(clear, 300, -220)]
for i, (k, dy) in enumerate([(220, -150), (150, -90), (95, -45), (55, -18), (25, -6), (9, 0)]):
    new.append(vblur(clear, k, dy))
new += frames[6:]
p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-i", "_intro_audio.wav", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "16",
                      "-preset", "medium", "-pix_fmt", "yuv420p", "-af", "apad", "-c:a", "aac", "-b:a", "192k", "-t", f"{TOTAL_OUT:.4f}",
                      "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
# audio: PRE frames of new intro + original mix (its boom at 0.0 now lands on the first word)
mix, sr = sf.read(MIX); mix = mix if mix.ndim > 1 else np.stack([mix, mix], 1)
pre = int(PRE / FPS * sr); intro = np.zeros((pre, 2))
a, b = int(0.023 * sr), int(0.093 * sr); n = b - a
noise = np.random.default_rng(7).standard_normal(n); spec = np.fft.rfft(noise)
# upward sweep: band-pass centre rising 1.5 -> 5.5 kHz, built in 8 overlapping chunks
sweep = np.zeros(n); chunks = 8
for c in range(chunks):
    s0, s1 = int(c * n / chunks), int((c + 1) * n / chunks)
    seg = np.random.default_rng(c).standard_normal(s1 - s0); S = np.fft.rfft(seg)
    fq = np.fft.rfftfreq(len(seg), 1 / sr); fc = 1500 + (5500 - 1500) * c / (chunks - 1)
    S *= np.exp(-((fq - fc) / (fc * 0.35)) ** 2); sweep[s0:s1] = np.fft.irfft(S, len(seg))
env = np.linspace(1, 0.18, n) * np.minimum(1, np.arange(n) / (0.006 * sr))
sweep = sweep / (np.abs(sweep).max() + 1e-9) * env
hit_peak = np.abs(mix[: int(0.4 * sr)]).max()
intro[a:b, 0] = intro[a:b, 1] = sweep * hit_peak * 10 ** (-13 / 20)
sf.write("_intro_audio.wav", np.concatenate([intro, mix]), sr)
n_out = 0
for f in new:
    p.stdin.write(f.tobytes()); n_out += 1
while True:
    ok, f = cap.read()
    if not ok: break
    p.stdin.write(f.tobytes()); n_out += 1
p.stdin.close(); p.wait()
assert p.returncode == 0, "ffmpeg failed"
print("frames", n_out, "dur", round(n_out / FPS, 3))
