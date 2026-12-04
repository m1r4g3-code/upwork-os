"""OmniScope forecast (clean-room). Learns from dataset.jsonl how a Short's opening, pacing, look
and sound relate to its views relative to its own channel's median, then forecasts a new video.
  train:    python forecast.py train <dataset.jsonl> <model.json>
  forecast: python forecast.py run <model.json> <video.mp4> --channel-median N [--json]
Output: p10/p50/p90 views at ~14 days, the 'similar Shorts' it resembles, and fixes ranked by how
far the video sits from what the top-quartile Shorts do on each measurable feature."""
import json, math, sys
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")

def flat(rec):
    o, p, l, a = rec["opening"], rec["pacing"], rec["look"], rec["audio"] or {}
    return {
        "frame0_vs_median": min(o["frame0_vs_median"], 4), "first_clear_s": o["first_clear_s"] if o["first_clear_s"] is not None else 1.0,
        "frame0_is_cover": float(o["frame0_is_cover"]), "frame0_sat": o["frame0_sat"],
        "change_first5s": p["change_first5s"], "cuts_first5s": p["cuts_first5s"], "change_after5s": p["change_after5s"],
        "bright": l.get("bright", 0), "contrast": l.get("contrast", 0), "sat": l.get("sat", 0), "centre_focus": l.get("centre_focus", 1),
        "voice_at_s": a.get("voice_at_s") if a.get("voice_at_s") is not None else 2.0,
        "hit_on_first_word_db": a.get("hit_on_first_word_db") or 0.0, "loudness_db": a.get("loudness_db", -30),
    }

LABEL = {"frame0_vs_median": "first-frame sharpness vs the rest", "first_clear_s": "seconds until the first clear frame",
         "frame0_is_cover": "frame 0 is a finished cover", "frame0_sat": "first-frame colour", "change_first5s": "visual change in the first 5 s",
         "cuts_first5s": "cuts in the first 5 s", "change_after5s": "visual change after 5 s", "bright": "brightness", "contrast": "contrast",
         "sat": "colour saturation", "centre_focus": "subject in the centre", "voice_at_s": "seconds until the voice starts",
         "hit_on_first_word_db": "sound hit on the first word (dB)", "loudness_db": "loudness"}

def train(ds, out):
    from sklearn.linear_model import RidgeCV
    from sklearn.model_selection import LeaveOneGroupOut, cross_val_predict
    recs = [json.loads(l) for l in open(ds, encoding="utf-8")]
    recs = [r for r in recs if r["median"] > 0 and r["views"] > 0]
    keys = list(flat(recs[0]).keys())
    X = np.array([[flat(r)[k] for k in keys] for r in recs], float); y = np.array([math.log10(r["views"] / r["median"]) for r in recs])
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = (X - mu) / sd
    groups = [r["channel"] for r in recs]
    m = RidgeCV(alphas=np.logspace(-1, 3, 30)).fit(Z, y)
    cv = cross_val_predict(RidgeCV(alphas=np.logspace(-1, 3, 30)), Z, y, groups=groups, cv=LeaveOneGroupOut())
    r = float(np.corrcoef(cv, y)[0, 1]); mae = float(np.mean(np.abs(cv - y)))
    top = y >= np.quantile(y, .75); bot = y <= np.quantile(y, .25)
    model = dict(keys=keys, mu=mu.tolist(), sd=sd.tolist(), coef=m.coef_.tolist(), intercept=float(m.intercept_), alpha=float(m.alpha_),
                 n=len(recs), channels=len(set(groups)), cv_r=r, cv_mae_log10=mae, resid_sd=float(np.std(cv - y)),
                 top_q={k: [float(np.quantile(X[top, i], q)) for q in (.25, .5, .75)] for i, k in enumerate(keys)},
                 bot_med={k: float(np.median(X[bot, i])) for i, k in enumerate(keys)},
                 bank=[dict(id=rr["id"], channel=rr["channel"], title=rr["title"], views=rr["views"], y=float(yy), z=zz.tolist())
                       for rr, yy, zz in zip(recs, y, Z)])
    json.dump(model, open(out, "w", encoding="utf-8"))
    print(f"trained on {len(recs)} Shorts from {len(set(groups))} channels | held-out-channel r={r:.2f}, "
          f"typical error x{10**mae:.2f} | ridge alpha={m.alpha_:.1f}")
    for k, c in sorted(zip(keys, m.coef_), key=lambda t: -abs(t[1]))[:8]:
        print(f"  {LABEL[k]:<40} weight {c:+.3f}")

def run(model_path, video, channel_median, as_json=False):
    from features import analyse
    M = json.load(open(model_path, encoding="utf-8")); f = flat(analyse(video))
    x = np.array([f[k] for k in M["keys"]]); z = (x - np.array(M["mu"])) / np.array(M["sd"])
    yhat = M["intercept"] + float(z @ np.array(M["coef"]))
    # similar Shorts: nearest neighbours in feature space; their outcomes give the spread
    bank = M["bank"]; d = [float(np.linalg.norm(z - np.array(b["z"]))) for b in bank]
    nn = [bank[i] for i in np.argsort(d)[:15]]; ny = np.array([b["y"] for b in nn])
    spread = np.quantile(ny - ny.mean(), [.1, .9]) if len(ny) > 3 else np.array([-M["resid_sd"], M["resid_sd"]]) * 1.28
    p50 = channel_median * 10 ** yhat
    p10, p90 = channel_median * 10 ** (yhat + min(spread[0], -1.28 * M["resid_sd"])), channel_median * 10 ** (yhat + max(spread[1], 1.28 * M["resid_sd"]))
    fixes = []
    for i, k in enumerate(M["keys"]):
        q1, med, q3 = M["top_q"][k]; c = M["coef"][i]
        if abs(c) < .01: continue
        gap = (med - x[i]) / M["sd"][i]                      # how far from the hits, in standard units
        gain = gap * c                                       # log10 views we expect to gain by closing the gap
        if gain > .02 and not (q1 <= x[i] <= q3):
            fixes.append(dict(feature=LABEL[k], yours=round(float(x[i]), 2), top_quartile_median=round(med, 2), est_gain_pct=round((10 ** gain - 1) * 100)))
    fixes.sort(key=lambda t: -t["est_gain_pct"])
    res = dict(video=video, channel_median=channel_median, forecast=dict(p10=int(p10), p50=int(p50), p90=int(p90)),
               relative_to_channel=round(10 ** yhat, 2), model=dict(n=M["n"], channels=M["channels"], cv_r=round(M["cv_r"], 2)),
               similar_shorts=[dict(channel=b["channel"], title=b["title"][:70], views=b["views"], vs_channel=round(10 ** b["y"], 2)) for b in nn[:5]],
               fixes=fixes[:5], features={k: round(float(v), 3) for k, v in f.items()})
    if as_json: print(json.dumps(res, indent=1)); return res
    print(f"OmniScope forecast  (channel median {channel_median:,} views)")
    print(f"  likely 14-day range  {res['forecast']['p10']:,} - {res['forecast']['p90']:,} views   typical {res['forecast']['p50']:,}")
    print(f"  vs this channel's normal: x{res['relative_to_channel']}   (model: {M['n']} Shorts, {M['channels']} channels, held-out r={M['cv_r']:.2f})")
    print("  most similar Shorts:")
    for s in res["similar_shorts"]: print(f"    {s['vs_channel']:>5}x  {s['views']:>10,}  {s['channel']}: {s['title']}")
    print("  fixes (biggest expected gain first):")
    for fx in res["fixes"] or [dict(feature="none: every measured feature sits within the top-quartile range", yours="", top_quartile_median="", est_gain_pct=0)]:
        print(f"    +{fx['est_gain_pct']}%  {fx['feature']}: yours {fx['yours']}, hits {fx['top_quartile_median']}")
    return res

if __name__ == "__main__":
    if sys.argv[1] == "train": train(sys.argv[2], sys.argv[3])
    else:
        cm = int(sys.argv[sys.argv.index("--channel-median") + 1]) if "--channel-median" in sys.argv else 2000
        run(sys.argv[2], sys.argv[3], cm, "--json" in sys.argv)
