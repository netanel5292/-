# Wrestling reel (29 Nov 2026)

A 22.4-second 9:16 reel (1080×1920, 30 fps) promoting the wrestling classes.

- `jewjitsu-wrestling-reel.mp4`: the full-quality master (about 27 MB). Post this one.
- `cover.jpg`: cover frame (the shoulder lift).
- `caption.md`: Hebrew caption, hashtags and posting steps.
- `src/`: everything needed to change the edit and rebuild it.

The Drive folder "מוכן לפרסום" holds only the cover: the Drive connector refuses uploads over about 3 MB per call, so the video lives here.

## Source clips

All from the Drive folder "מדיה לעריכה" (id `1DmcJ1sHVDvAYyjByEt18DSNutWtgkVKy`), which is shared by link:

| Clip | Drive id | Used for |
|---|---|---|
| IMG_8030.MOV (4K) | `1viUGGLK0xurKcMKzlRZ8Dk7NGpQO3AU8` | the shot and shoulder lift, hand fight, tie-up, end card |
| IMG_8031.MOV (4K) | `1tp0BoC45jqatV1fkwqFogyMX6NloV0p3` | opening drive, takedown, throw, the hug and the laugh |
| IMG_4248.MOV | `1Jyn6PVn6Qm8zSSe2f8orE_KDsn_i964q` | takedown in the in-house competition |
| IMG_4247.MOV | `140tzTQTfIGxYYi6KTq3VVVD5wbxWNK55` | wide shot with the crowd |
| IMG_4245.MOV | `1KmYggpBw6kWNEiz8VIIixM_MKhY7iy5h` | the coach refereeing |
| IMG_1597.MOV | `1AhPWLl0GrApyyeluu1bY-IYYI6_IzNFs` | the coach lifting a trainee |

## Rebuild

Download the six clips into one folder under their names above, then:

```bash
REEL_RAW=/path/to/clips ./src/build.sh
```

- `src/spec.py`: the cut list. Each shot has a source, in and out times, a length in beats (150 BPM, one beat = 12 frames) and crop keyframes.
- `src/overlay.html`: the Hebrew captions, title, info card and end card. Change text and timing here.
- `src/synth.py`: the original music, synthesized with numpy. No samples, so no copyright claims.
- `../fonts/`: Rubik and Assistant (Open Font License), the same fonts as the flyers.

Facts printed on screen: Sunday and Tuesday 19:15, Lev Ashkelon mall top floor, trial class ₪25 by prior arrangement, 052-2339675.
