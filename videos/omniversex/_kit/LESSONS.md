# OmniverseX: lessons from published Shorts

Every new script and upload is checked against this list before voice or edit work starts. Each lesson says where the evidence came from. A lesson marked PENDING is waiting on the retention graph.

## Short 01: "Why EVERY Minion Wears Goggles 😳" (gyQyDXIHyhI, public 2026-12-04 00:05 UTC)
First 15 h: 4,817 views, 25.9 h watch time (about 19 s per view on 38.6 s, so about 50% watched), +10 subs, 53 likes. vidIQ's 14-day "typical" forecast was 1.9K; it beat that in under a day.

**Studio at about 25 h (2026-12-05, screenshots):** 8,912 views / 4,738 engaged (53%), stayed to watch 77.8% vs swiped 22.2%, **average 70.3% viewed (0:27 of 0:39)**, +18 subs (about 3.8 per 1K engaged views), 81 likes, 2 shares, 663 views in the last hour (575 from the Shorts feed). The earlier "about 50% watched" was computed from lagging API numbers and was wrong.
Retention read off the curve: 0:13 to 0:17, 80 to 72% (2 pts/s); **0:17 to 0:23, 72 to about 53% (3.2 pts/s, the CTA window 17.7 to 21.0 s)**; 0:23 to the end, about 53 to 45% (0.5 pts/s). The CTA costs about 8 to 10 extra points; past it, viewers stay to the end.
Audience: ages 25 to 34 47.6%, 35 to 44 29.8%, 13 to 17 12.2%; male 59%; **TV 46.5% of watch time, co-view 1.58** (likely parents with kids); US 25.4%, **Philippines 24.3%**, India 5.6%, Malaysia 4.2%, Canada 2.6%.

### Keep (worked)
1. **Hidden Pixel opening** (cover frames 0 to 2, blur drop, hit on the first word). YouTube's three test batches in hours 1 to 3 each passed (0 > 550 > 900 > 1,300), then it got a wider second push.
2. **Proven topic + detective structure** (obvious answer, suspects killed by real scenes).
3. **Mix:** music at 0.36, only 3 whooshes. No complaints about robotic sound.

### Fix (mistakes, with evidence)
1. **The payoff must answer the exact question in the title.** Title asked WHY; the payoff answered WHO made them. Viewer comment 11:06: "Nobody still tells me why". Rule: write the title question at the top of the script and check that the payoff line answers it word for word.
2. **No mid-video subscribe ask. If there's a CTA at all: 2 s max, before 10 s, themed.** Ours ran 3.4 s at 17.7 to 21.0 s, which is the flop pattern from our own teardown (Max Volt 222K, Unknown Lore 60K put theirs at 13 to 14 s). CONFIRMED 2026-12-05: retention drops 1.6x faster during the CTA window (17 to 23 s) than before it, then flattens. A dip, not a cliff.
3. **No vague loop ending.** "And now you know why..." restated instead of punching. End on the payoff line itself.
4. **Give the first 12 h US daytime: go public about 14:00 to 16:00 UTC (9 to 11 am New York, 3 to 5 pm Lagos).** We went public at 00:05 UTC (7 pm New York): the test batches used up the US evening, hours 3.5 to 8 (10:30 pm to 3 am New York) were flat at about 1,400 to 1,600, and growth came back from 08:00 UTC (Europe morning), faster from 11:00 UTC (US morning). Country split 2026-12-05: US 25.4%, Philippines 24.3%. The 08:00 UTC rebound was Philippines evening, not Europe. Best overlap is about 14:00 UTC (US morning + Manila 10 pm).
5. **Don't repeat the exact question competitors already answered** unless our answer is new. Short 01 copied Wentworth's payoff (Minions invented goggles); a new angle needs a new answer.

## Pre-publish checklist
- [ ] Title question written at the top of the script; payoff answers it directly
- [ ] Two suspects, each killed by a specific scene (timestamp noted)
- [ ] Payoff is bigger than the question and is the last line
- [ ] No CTA, or one themed CTA of 2 s max, before 10 s
- [ ] Humor beat about every 15 s
- [ ] 45 to 55 s, 120 to 140 words, about 175 to 185 wpm (measured on 118 mature niche Shorts: hits 51 s / 129 words / 176 wpm vs flops 37 s / 98 / 185; see research/script-structure-measured.md)
- [ ] Topic from the reliable list (topic_radar.py) + ONE claim that reframes a loved character; no lists, news or recent releases
- [ ] First 10 words say the title's promise; last line is the conclusion
- [ ] Hidden Pixel opening applied (opening_hp.py), frame 0 sharp
- [ ] Upload unlisted, wait for the copyright check, go public about 14:00 to 16:00 UTC
- [ ] Pin a comment that asks viewers a question
- [ ] 24 h and 72 h: pull stats with scripts/yt/yt_analytics.py and add a section here

## Short 02: running test (public 2026-12-05 16:00 UTC)
Test: no CTA at all vs Short 01's 3.4 s ask at 17.7 s. Measure: retention at 17 to 21 s, average % viewed, subs per 1K views. Results go here at 24 h and 72 h.

## Short 03: "Tom and Jerry's Owner Never Had a Name 😳" (built 2026-12-05, not yet public)
- **Topic:**
  - Tom and Jerry is the most reliable franchise in topic_radar: 42% of its Shorts are hits, across 5 channels.
  - The hidden-face claim already hit on 3 channels (36.9x, 9.0x, 2.7x). Our new angle: she was never named.
- **Pace:** first Short at 183 wpm (Liam speed 1.0 body / 1.1 hook). Shorts 01 and 02 ran at about 199. Tests whether the hits' slower pace (176) holds viewers longer.
- **CTA test 3:** nothing spoken. A silent subscribe animation plays in the last 2 s, over the hold on her face. Compare with 01 (spoken mid-video) and 02 (none).
- **Craft notes:**
  - **Clip boundaries:** check every clip for scene changes before rendering. The frame-difference check found 3 clips that opened on a neighbouring shot (B1, C1, G1). The contact sheet at 2 s intervals missed them.
  - **Years:** spell them out in the voice text ("nineteen-forty") and map them back to digits in the captions. ElevenLabs then reads them right, and the word count stays aligned for retime.
  - **Comparison footage:** a 1950 vs 1966 side-by-side source can be stacked top and bottom for 9:16 (`panel: stack` in cut.py).
- **Hook style (decided 2026-12-05):** kept the statement hook ("Tom and Jerry's owner never had a name. Not once.") rather than a question opener. In the corpus, question openers are fixed channel templates used in hits and flops alike, so they don't predict views. Question vs statement opener is the candidate single-variable test for Short 04.
