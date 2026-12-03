"""OmniverseX 01: Minion goggles. Builds index.html (HyperFrames) from the cut clips.

Edit language measured from Hidden Pixel (@HiddenPixel-78, "What if Sonic isn't actually naturally blue?", 3.35M):
  grade      saturation ~1.7x, darker (luma mean 0.37 vs 0.52 source), contrast up
  motion     every shot drifts (slow zoom), new shots often land with a zoom punch (1.3 -> 1.0 in ~6 frames)
  cuts       zoom punch / whip pan / zoom-blur smear / 1 black frame / white flash
  overlays   red dashed circle that pops on and turns, red arrows that bounce at the detail
  cta        like / subscribe / bell bar with a clicking hand
Captions + voice are added in the next step (they need the voiceover timings).
"""
import json, re, subprocess

FPS = 30
W, H = 1080, 1920          # stage (design) size
OUT_W, OUT_H = 1080, 1920   # final upload size
RED = "#ff1e1e"

# entry transition per shot, zoom direction, overlays (stage px)
SPEC = {
    "A1": dict(tr="whip", zoom="in", origin=(540, 900), ov=[("circle", 540, 900, 205, 205)]),
    "A2": dict(tr="zoomblur", zoom="in", origin=(270, 740), ov=[("circle", 270, 740, 180, 112), ("arrow", 470, 750, 180)]),
    "B":  dict(tr="tv", zoom="out", ov=[("circle", 375, 885, 135, 90)]),
    "C":  dict(tr="smear", zoom="in", origin=(795, 800), ov=[("circle", 795, 800, 150, 92)]),
    "C2": dict(tr="whipV", zoom="in"),
    "D":  dict(tr="punch", zoom="out"),
    "E":  dict(tr="flash", zoom="in"),
    "F":  dict(tr="paper", zoom="in", origin=(465, 990), ov=[("circle", 465, 990, 125, 92)]),
    "F2": dict(tr="spin", zoom="in", origin=(540, 820)),
    "G":  dict(tr="punch", zoom="in"),
    "H":  dict(tr="punch", zoom="out"),
    "I":  dict(tr="punch", zoom="in"),
    "J":  dict(tr="zoomblur", zoom="in", origin=(450, 1000), ov=[("arrow", 450, 950, 90)]),
    "K":  dict(tr="tv", zoom="in", cta=True),
    "K2": dict(tr="smear", zoom="in", origin=(540, 900)),
    "L":  dict(tr="whip", zoom="in", ov=[("circle", 300, 860, 140, 95), ("circle", 690, 872, 140, 95)]),
    "N":  dict(tr="flash", zoom="in"),
    "O":  dict(tr="flash", zoom="in", origin=(600, 1090), ov=[("circle", 600, 1090, 150, 190)]),
    "P":  dict(tr="punch", zoom="in", origin=(600, 850), shake=True, at=0.5,
               ov=[("circle", 670, 925, 320, 190), ("arrow", 450, 705, 45), ("arrow", 900, 705, 135)]),
    "Q":  dict(tr="tv", zoom="out"),
    "R":  dict(tr="zoomblur", zoom="in", origin=(690, 900), ov=[("arrow", 690, 820, 90)]),
    "S":  dict(tr="smear", zoom="out"),
    "T":  dict(tr="whipV", zoom="in"),
    "U":  dict(tr="tv", zoom="in", origin=(540, 820), ov=[("circle", 540, 800, 200, 200)]),
}

shots = json.load(open("../shots.json", encoding="utf-8"))


def dur_of(sid):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 f"assets/clips/{sid}.mp4"], capture_output=True, text=True).stdout.strip())


def f3(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def rgb_burst(t, amp=18, dur=0.2):
    """RGB split: red and blue channels shoved apart and snapped back (Premiere 'RGB split' / glitch)."""
    ks = [amp, -0.6 * amp, 0.7 * amp, -0.3 * amp, 0]
    step = dur / len(ks)
    out = []
    for i, v in enumerate(ks):
        out.append(f'tl.to("#rgbR", {{attr: {{dx: {v:.1f}}}, duration: {step:.3f}, ease: "none"}}, {f3(t + i * step)});')
        out.append(f'tl.to("#rgbB", {{attr: {{dx: {-v:.1f}}}, duration: {step:.3f}, ease: "none"}}, {f3(t + i * step)});')
    return out


def impact_shake(target, t, amp=22, rot=1.6, n=9):
    """Damped impact shake: a hard jolt that decays (each swing ~0.7x the last)."""
    kf, a = [], amp
    for k in range(n):
        sgn = 1 if k % 2 == 0 else -1
        kf.append(f"{{x: {sgn * a:.1f}, y: {-sgn * a * 0.6:.1f}, rotation: {sgn * rot * a / amp:.2f}}}")
        a *= 0.7
    kf.append("{x: 0, y: 0, rotation: 0}")
    return f'tl.fromTo("{target}", {{x: 0, y: 0, rotation: 0}}, {{keyframes: [{", ".join(kf)}], duration: {0.034 * (n + 1):.3f}, ease: "none", immediateRender: false}}, {f3(t)});'


# timing comes from the voiceover (shots.json start/dur were set from voice/words.json)
TOTAL = round(max(s["start"] + s["dur"] for s in shots), 3)
words = json.load(open("../voice/words.json"))
KEY = {"goggles", "gru", "dinosaurs", "cavemen", "egypt", "subscribe", "nope", "glass", "minions", "wheel", "invented", "built", "cracks", "why"}

ARROW_SVG = (f'<svg viewBox="0 0 230 120" width="230" height="120"><path d="M8 44 H140 V10 L222 60 L140 110 V76 H8 Z" '
             f'fill="{RED}" stroke="#fff" stroke-width="7" stroke-linejoin="round"/></svg>')

body, tl, ov_times, fx_events, seen_fx = [], [], [], [], set()
FX = {
    "E": {"shake": (0.0, 14)},
    "G": {"shake": (0.12, 12)},
    "N": {"shake": (0.03, 18), "rgb": 0.0},
    "O": {"shake": (0.3, 26)},
    "P": {"shake": (0.5, 20)},
    "Q": {"gray": (0.25, 1.1)},
    "K2": {"gray": (0.0, 0.05)},
}
for i, s in enumerate(shots):
    sid, st, d = s["id"], s["start"], s["dur"]
    sp = SPEC[sid]
    ov_html = []
    at = sp.get("at", 0.12)
    for k, o in enumerate(sp.get("ov", [])):
        oid = f"o-{sid}-{k}"
        if o[0] == "circle":
            _, cx, cy, rx, ry = o
            pad = 14
            ov_html.append(
                f'<div class="ov" id="{oid}" style="left:{cx - rx - pad}px;top:{cy - ry - pad}px;width:{2 * (rx + pad)}px;height:{2 * (ry + pad)}px">'
                f'<svg width="{2 * (rx + pad)}" height="{2 * (ry + pad)}"><ellipse cx="{rx + pad}" cy="{ry + pad}" rx="{rx}" ry="{ry}" fill="none" '
                f'stroke="{RED}" stroke-width="11" stroke-dasharray="30 18" stroke-linecap="round"/></svg></div>')
            tl.append(f'tl.fromTo("#{oid}", {{opacity: 0, scale: 1.7, rotation: -25}}, {{opacity: 1, scale: 1, rotation: 0, duration: 0.2, ease: "back.out(2)"}}, {f3(st + at)});')
            tl.append(f'tl.to("#{oid}", {{rotation: 18, duration: {f3(max(0.1, d - at - 0.23))}, ease: "none"}}, {f3(st + at + 0.2)});')
        else:
            _, tx, ty, ang = o
            # wrapper sits on the tip, rotated; inner arrow is drawn pointing right with its tip at the wrapper origin
            ov_html.append(
                f'<div class="ovw" style="left:{tx}px;top:{ty}px;transform:rotate({ang}deg)">'
                f'<div class="ar" id="{oid}">{ARROW_SVG}</div></div>')
            tl.append(f'tl.fromTo("#{oid}", {{opacity: 0, x: -170}}, {{opacity: 1, x: 0, duration: 0.18, ease: "power3.out"}}, {f3(st + at + 0.06)});')
            n = max(1, int((d - at - 0.33) / 0.36))
            tl.append(f'tl.to("#{oid}", {{x: -34, duration: 0.18, ease: "sine.inOut", yoyo: true, repeat: {2 * n - 1}}}, {f3(st + at + 0.26)});')
        tl.append(f'tl.to("#{oid}", {{opacity: 0, duration: 0.03}}, {f3(st + d - 0.03)});')

    cta_html = ""
    if sp.get("cta"):
        cta_html = ('<div class="cta" id="cta"><div class="thumb">&#128077;</div>'
                    '<div class="sub" id="subBtn"><span class="lbl" id="subA">SUBSCRIBE</span><span class="lbl" id="subB">SUBSCRIBED</span></div><div class="bell" id="bell">&#128276;</div>'
                    '<div class="hand" id="hand">&#128070;</div></div>')
        tl.append(f'tl.fromTo("#cta", {{opacity: 0, y: -60, scale: 0.8}}, {{opacity: 1, y: 0, scale: 1, duration: 0.22, ease: "back.out(2)"}}, {f3(st + 0.05)});')
        tl.append(f'tl.fromTo("#hand", {{x: 240, y: 200, opacity: 0}}, {{x: 0, y: 0, opacity: 1, duration: 0.35, ease: "power2.out"}}, {f3(st + 0.3)});')
        tl.append(f'tl.to("#hand", {{scale: 0.82, duration: 0.07, yoyo: true, repeat: 1}}, {f3(st + 0.7)});')
        tl.append(f'tl.to("#subBtn", {{backgroundColor: "#7a7a7a", duration: 0.05}}, {f3(st + 0.75)});')
        tl.append(f'tl.fromTo("#subA", {{opacity: 1}}, {{opacity: 0, duration: 0.05}}, {f3(st + 0.75)});')
        tl.append(f'tl.fromTo("#subB", {{opacity: 0}}, {{opacity: 1, duration: 0.05}}, {f3(st + 0.75)});')
        tl.append(f'tl.to("#hand", {{x: 150, duration: 0.25, ease: "power2.inOut"}}, {f3(st + 0.95)});')
        tl.append(f'tl.to("#hand", {{scale: 0.82, duration: 0.07, yoyo: true, repeat: 1}}, {f3(st + 1.22)});')
        tl.append(f'tl.fromTo("#bell", {{rotation: 0}}, {{rotation: 22, duration: 0.06, yoyo: true, repeat: 5}}, {f3(st + 1.27)});')
        tl.append(f'tl.to("#cta", {{opacity: 0, duration: 0.05}}, {f3(st + d - 0.05)});')

    body.append(
        f'      <div class="shot" id="s-{sid}" style="z-index:{i + 1}">'
        f'<video id="m-{sid}" class="clip" src="assets/clips/{sid}.mp4" data-start="{f3(st)}" data-duration="{f3(d)}" '
        f'data-track-index="{i % 2}" muted playsinline></video>{"".join(ov_html)}{cta_html}</div>')

    # --- shot motion: entry + drift (one tween chain per shot, on the shot wrapper)
    ox, oy = sp.get("origin", (540, 960))
    org = f'"{ox / W * 100:.1f}% {oy / H * 100:.1f}%"'
    z0, z1 = (1.0, 1.09) if sp["zoom"] == "in" else (1.09, 1.0)
    tr = sp["tr"]
    # blur-type transitions: (entry "from" props, outgoing kick "to" props on the previous shot)
    TR = {
        "smear":    ("scale: {a}, filter: 'blur(22px)'".format(a=z0 + 0.55), "scale: {b}, filter: 'blur(18px)'".format(b=z1 + 0.3)),
        "zoomblur": ("scale: {a}, filter: 'blur(28px)'".format(a=z0 + 0.9), "scale: {b}, filter: 'blur(24px)'".format(b=z1 + 0.6)),
        "whip":     ("x: -420, filter: 'blur(26px)'", "x: 420, filter: 'blur(26px)'"),
        "whipV":    ("y: -620, filter: 'blur(26px)'", "y: 620, filter: 'blur(26px)'"),
        "spin":     ("rotation: -14, scale: {a}, filter: 'blur(20px)'".format(a=z0 + 0.35), "rotation: 14, scale: {b}, filter: 'blur(18px)'".format(b=z1 + 0.25)),
    }
    nxt = SPEC[shots[i + 1]["id"]]["tr"] if i + 1 < len(shots) else None
    dd = d - 0.12 if nxt in TR else d
    if tr == "punch":
        tl.append(f'tl.fromTo("#s-{sid}", {{scale: {z0 + 0.32}, transformOrigin: {org}}}, {{scale: {z0 + 0.01}, duration: 0.2, ease: "power3.out"}}, {f3(st)});')
        tl.append(f'tl.to("#s-{sid}", {{scale: {z1}, duration: {f3(dd - 0.2)}, ease: "none"}}, {f3(st + 0.2)});')
    elif tr in TR:
        frm = TR[tr][0]
        if "scale" not in frm:
            frm += f", scale: {z0}"
        reset = "x: 0, y: 0, rotation: 0, filter: 'blur(0px)'"
        tl.append(f'tl.fromTo("#s-{sid}", {{{frm}, transformOrigin: {org}}}, {{{reset}, scale: {z0 + 0.01}, duration: 0.22, ease: "power2.out"}}, {f3(st)});')
        tl.append(f'tl.to("#s-{sid}", {{scale: {z1}, duration: {f3(dd - 0.22)}, ease: "none"}}, {f3(st + 0.22)});')
    else:  # black / flash: plain landing, drift only
        tl.append(f'tl.fromTo("#s-{sid}", {{scale: {z0}, transformOrigin: {org}}}, {{scale: {z1}, duration: {f3(dd)}, ease: "none"}}, {f3(st)});')
    if tr == "black" and i > 0:
        tl.append(f'tl.set("#black", {{opacity: 1}}, {f3(st)}); tl.set("#black", {{opacity: 0}}, {f3(st + 1 / FPS)});')
    if tr == "flash" or sp.get("flash") or i == 0:
        tl.append(f'tl.fromTo("#flash", {{opacity: 0.9}}, {{opacity: 0, duration: 0.2, ease: "power2.out"{"" if i == 0 else ", immediateRender: false"}}}, {f3(st + (0.12 if i == 0 else 0))});')
    if False and sp.get("shake"):
        tl.append(f'tl.fromTo("#m-{sid}", {{x: 0, y: 0}}, {{keyframes: [{{x: 14, y: -10}}, {{x: -12, y: 8}}, {{x: 10, y: 6}}, '
                  f'{{x: -8, y: -6}}, {{x: 5, y: 3}}, {{x: 0, y: 0}}], duration: 0.36, ease: "none"}}, {f3(st + 0.15)});')
    # outgoing kick into the next shot's blur transition
    if nxt in TR:
        tl.append(f'tl.to("#s-{sid}", {{{TR[nxt][1]}, duration: 0.12, ease: "power2.in"}}, {f3(st + d - 0.12)});')
    for o in sp.get("ov", []):
        ov_times.append({"t": round(st + (at if o[0] == "circle" else at + 0.06), 3), "type": o[0]})
    # --- v5 transitions: TV line reveal and paper crumple
    if tr == "tv":
        tl.append(f'tl.fromTo("#s-{sid}", {{clipPath: "inset(49.6% 0% 49.6% 0%)"}}, {{clipPath: "inset(0% 0% 0% 0%)", duration: 0.24, ease: "power3.out"}}, {f3(st + 0.03)});')
        first = "tv" not in seen_fx; seen_fx.add("tv")
        tl.append(f'tl.fromTo("#tvline", {{opacity: 1, scaleX: 0.05}}, {{opacity: 1, scaleX: 1, duration: 0.05, ease: "power2.out", immediateRender: false}}, {f3(st)});')
        tl.append(f'tl.to("#tvline", {{opacity: 0, duration: 0.06}}, {f3(st + 0.08)});')
        tl.extend(rgb_burst(st, 24, 0.26))
        fx_events.append({"t": st, "type": "tv"})
    if tr == "paper":
        first = "paper" not in seen_fx; seen_fx.add("paper")
        tl.append(f'tl.fromTo("#paper", {{opacity: 1, scale: 0.08, rotation: -80, borderRadius: "50%", yPercent: 0}}, {{opacity: 1, scale: 1.35, rotation: 0, borderRadius: "0%", duration: 0.26, ease: "power2.out", immediateRender: false}}, {f3(st - 0.26)});')
        tl.append(f'tl.to("#paper", {{yPercent: -125, rotation: 7, duration: 0.24, ease: "power2.in"}}, {f3(st + 0.06)});')
        tl.append(f'tl.set("#paper", {{opacity: 0}}, {f3(st + 0.31)});')
        fx_events.append({"t": st - 0.26, "type": "paper"})
    # --- v5 per-shot emotion / impact effects
    fx = FX.get(sid, {})
    if "shake" in fx:
        off, amp = fx["shake"]
        tl.append(impact_shake(f"#m-{sid}", st + off, amp))
        fx_events.append({"t": st + off, "type": "shake", "amp": amp})
    if "rgb" in fx:
        tl.extend(rgb_burst(st + fx["rgb"], 20, 0.22))
    if "gray" in fx:
        g0, gdur = fx["gray"]
        tl.append(f'tl.fromTo("#m-{sid}", {{filter: "grayscale(0) contrast(1)"}}, {{filter: "grayscale(1) contrast(1.18)", duration: {gdur}, ease: "power1.inOut"}}, {f3(st + g0)});')
        vfirst = "vig" not in seen_fx; seen_fx.add("vig")
        tl.append(f'tl.fromTo("#vig", {{opacity: 0}}, {{opacity: 0.75, duration: {max(0.05, gdur)}, ease: "power1.inOut"{"" if vfirst else ", immediateRender: false"}}}, {f3(st + g0)});')
        tl.append(f'tl.to("#vig", {{opacity: 0, duration: 0.08}}, {f3(st + d - 0.04)});')
        fx_events.append({"t": st + g0, "type": "gray", "dur": d - g0})

PULSE_WORDS = {"goggles", "nope", "glass", "invented"}
pulse_t, pulsed = [], set()
trans_t = [x["start"] for x in shots]
for w in words:
    # only the four biggest words get a (softer) pulse, no ticks
    if re.sub(r"[^a-z]", "", w["w"].lower()) in PULSE_WORDS and min(abs(w["s"] - t) for t in trans_t) > 0.18             and re.sub(r"[^a-z]", "", w["w"].lower()) not in pulsed:
        pulse_t.append(w["s"]); pulsed.add(re.sub(r"[^a-z]", "", w["w"].lower()))
for k, t in enumerate(pulse_t):
    tl.append(f'tl.fromTo("#cam", {{scale: 1.03}}, {{scale: 1, duration: 0.2, ease: "power2.out", immediateRender: false}}, {f3(t)});')
    fx_events.append({"t": t, "type": "pulse"})

cap_html = []
for i, w in enumerate(words):
    txt = re.sub(r"[^A-Za-z0-9'?]", "", w["w"]).upper()
    if not txt:
        continue
    end = words[i + 1]["s"] if i + 1 < len(words) else TOTAL - 0.05
    end = min(end, w["e"] + 0.45)
    key = re.sub(r"[^a-z]", "", w["w"].lower()) in KEY
    cap_html.append(f'<div class="cap{" key" if key else ""}" id="c{i}">{txt}</div>')
    tl.append(f'tl.fromTo("#c{i}", {{opacity: 1, scale: {1.32 if key else 1.18}}}, {{scale: 1, duration: 0.09, ease: "back.out(3)", immediateRender: false}}, {f3(w["s"])});')
    tl.append(f'tl.set("#c{i}", {{opacity: 0}}, {f3(end)});')

html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={OUT_W}, height={OUT_H}" />
    <script src="assets/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {OUT_W}px; height: {OUT_H}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: {OUT_W}px; height: {OUT_H}px; overflow: hidden; background: #000; }}
      #ground {{ position: absolute; inset: 0; background: #000; }}
      #stage {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; transform: scale({OUT_W / W:.7f}); transform-origin: 0 0; overflow: hidden;
        filter: url(#rgb) saturate(1.7) contrast(1.12) brightness(0.86); }}
      #cam {{ position: absolute; inset: 0; transform-origin: 50% 50%; }}
      #vig {{ position: absolute; inset: 0; opacity: 0; z-index: 700; background: radial-gradient(ellipse 70% 55% at 50% 50%, rgba(0,0,0,0) 35%, rgba(0,0,0,0.92) 100%); }}
      #tvline {{ position: absolute; left: 0; top: 954px; width: {W}px; height: 12px; opacity: 0; z-index: 850; background: #fff; transform-origin: 50% 50%;
        box-shadow: 0 0 30px 10px rgba(255,255,255,0.85); }}
      #paper {{ position: absolute; inset: 0; opacity: 0; z-index: 860; overflow: hidden; transform-origin: 50% 50%; box-shadow: 0 0 60px rgba(0,0,0,0.6); }}
      #paper svg {{ display: block; }}
      .shot {{ position: absolute; inset: 0; overflow: hidden; }}
      .shot video {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; object-fit: cover; }}
      .ov {{ position: absolute; opacity: 0; filter: drop-shadow(0 0 3px rgba(0,0,0,0.7)); }}
      .ov svg {{ display: block; }}
      .ovw {{ position: absolute; width: 0; height: 0; }}
      .ar {{ position: absolute; left: -230px; top: -60px; width: 230px; height: 120px; opacity: 0; filter: drop-shadow(0 3px 4px rgba(0,0,0,0.6)); }}
      .ar svg {{ display: block; }}
      .cta {{ position: absolute; left: 160px; top: 300px; width: 760px; height: 130px; opacity: 0; border-radius: 26px; background: #fff;
        box-shadow: 0 10px 30px rgba(0,0,0,0.45); font-family: "Segoe UI", Arial, sans-serif; }}
      .cta .thumb {{ position: absolute; left: 34px; top: 26px; font-size: 64px; line-height: 78px; }}
      .cta .sub {{ position: absolute; left: 150px; top: 22px; width: 440px; height: 86px; border-radius: 16px; background: #e00000; color: #fff;
        font-weight: 800; font-size: 46px; line-height: 86px; text-align: center; letter-spacing: 0.02em; }}
      .cta .lbl {{ position: absolute; left: 0; top: 0; width: 100%; height: 100%; }}
      #subB {{ opacity: 0; }}
      .cta .bell {{ position: absolute; left: 630px; top: 26px; font-size: 62px; line-height: 78px; transform-origin: 50% 10%; }}
      .cta .hand {{ position: absolute; left: 300px; top: 70px; font-size: 96px; line-height: 110px; opacity: 0; transform-origin: 40% 10%;
        filter: drop-shadow(0 4px 6px rgba(0,0,0,0.5)); }}
      .cap {{ position: absolute; left: 0; width: {W}px; top: 1150px; text-align: center; opacity: 0; transform-origin: 50% 50%;
        font-family: "Arial Black", "Arial", sans-serif; font-weight: 900; font-size: 92px; line-height: 1.1; color: #fff; letter-spacing: 1px;
        -webkit-text-stroke: 13px #000; paint-order: stroke fill; text-shadow: 0 7px 0 rgba(0,0,0,0.55); z-index: 800; }}
      .cap.key {{ color: #ffe03a; font-size: 104px; }}
      #black {{ position: absolute; inset: 0; background: #000; opacity: 0; z-index: 900; }}
      #flash {{ position: absolute; inset: 0; background: #fff; opacity: 0; z-index: 901; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{f3(TOTAL)}" data-width="{OUT_W}" data-height="{OUT_H}" data-fps="{FPS}">
      <div id="ground"></div>
      <svg width="0" height="0" style="position:absolute">
        <filter id="rgb" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
          <feColorMatrix in="SourceGraphic" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r"/>
          <feOffset id="rgbR" in="r" dx="0" dy="0" result="r2"/>
          <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0" result="g"/>
          <feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0" result="b"/>
          <feOffset id="rgbB" in="b" dx="0" dy="0" result="b2"/>
          <feBlend in="r2" in2="g" mode="screen" result="rg"/>
          <feBlend in="rg" in2="b2" mode="screen"/>
        </filter>
        <filter id="paperTex" x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="5" seed="7" result="n"/>
          <feDiffuseLighting in="n" lighting-color="#f4f1ea" surfaceScale="6" result="l"><feDistantLight azimuth="235" elevation="48"/></feDiffuseLighting>
        </filter>
      </svg>
      <div id="stage">
        <div id="cam">
{chr(10).join(body)}
        </div>
        <div id="vig"></div>
        <div id="tvline"></div>
        <div id="paper"><svg width="{W}" height="{H}"><rect width="{W}" height="{H}" filter="url(#paperTex)"/></svg></div>
{chr(10).join(cap_html)}
        <div id="black"></div>
        <div id="flash"></div>
      </div>
      <audio id="mix" class="clip" src="assets/mix.wav" data-start="0" data-duration="{f3(TOTAL)}" data-track-index="5"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {(chr(10) + '      ').join(tl)}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""
open("index.html", "w", encoding="utf-8").write(html)
json.dump({"shots": [{"id": x["id"], "start": x["start"], "dur": x["dur"], "tr": SPEC[x["id"]]["tr"]} for x in shots], "overlays": sorted(ov_times, key=lambda o: o["t"]), "fx": sorted(fx_events, key=lambda e: e["t"])}, open("timeline.json", "w", encoding="utf-8"), indent=1)
print(f"TOTAL {TOTAL}s, {len(shots)} shots, {len(tl)} tweens")
