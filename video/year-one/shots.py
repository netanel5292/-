# Shot list for the year-one film, laid out on the bars of the song "עוף מוזר".
# The song is exactly 120 bpm: one bar = 2.0 s, the first downbeat is at 0.27 s, phrases are 4 bars.
# Photos: p = number in manifest.json, f0/f1 = (focus x, focus y, zoom) at start/end.
#   base 'fill': zoom 1 fills the 9:16 frame; 'fit': zoom 1 shows the whole picture on a blurred backdrop.
# Videos: v = number, ss = in point in seconds.
# b = length in bars, x = dissolve (seconds, centred on the downbeat), cap = date stamp.
SONG = dict(T0=0.27, BAR=2.0, END=207.0)


def ph(n, f0, f1=None, b=1, x=0.3, **k):
    return dict(p=n, f0=f0, f1=f1 or f0, b=b, x=x, **k)


def vd(n, ss, b=2, x=0.3, **k):
    return dict(v=n, ss=ss, b=b, x=x, **k)


Q = 0.12   # near-hard cut for the choruses

SHOTS = [
    # A  0:00  quiet intro: the empty place
    ph(21, (.5, .46, 1.0), (.5, .36, 1.14), b=2, x=0, cap='נובמבר 2025', capdt=0.9),
    vd(2, 0.8, b=2, x=0.6),                                   # walking through the entrance lobby
    # B  0:08
    ph(20, (.5, .5, 1.0), (.5, .6, 1.08), b=1, x=0.5),         # the mess inside
    vd(2, 11.0, b=1, x=0.5),                                  # into the empty hall
    ph(5, (.35, .5, 1.0), (.62, .5, 1.0), b=2, x=0.6),
    # C  0:16  verse 1: the work starts
    ph(16, (.5, .46, 1.0), (.56, .40, 1.10)),
    ph(30, (.5, .36, 1.0), (.35, .30, 1.2)),
    ph(27, (.46, .5, 1.0), (.40, .47, 1.10)),
    ph(28, (.5, .46, 1.0), (.5, .40, 1.16)),
    ph(39, (.5, .45, 1.0), (.55, .40, 1.08)),
    vd(6, 0.1, b=1),
    ph(38, (.5, .62, 1.0), (.5, .56, 1.14)),
    ph(42, (.5, .42, 1.0), (.5, .33, 1.16)),
    # D  0:32
    ph(43, (.30, .5, 1.0), (.68, .5, 1.0), b=2),
    ph(45, (.5, .46, 1.0), (.5, .38, 1.14), cap='דצמבר 2025'),
    ph(47, (.40, .5, 1.0), (.62, .5, 1.0), b=2, crop=(0, .215, 1, .785)),
    ph(55, (.55, .5, 1.0), (.60, .5, 1.07)),
    ph(90, (.5, .5, 1.0), (.52, .5, 1.14), b=2),
    # E  0:48  chorus 1: building it together
    ph(61, (.5, .40, 1.0), (.5, .32, 1.15), x=Q),
    ph(62, (.30, .52, 1.8), (.70, .52, 1.8), b=2, x=Q),
    ph(59, (.5, .55, 1.0), (.42, .5, 1.12), x=Q),
    ph(69, (.5, .46, 1.0), (.62, .42, 1.20), x=Q),
    ph(67, (.5, .46, 1.0), (.58, .42, 1.25), x=Q),
    ph(86, (.30, .5, 1.0), (.70, .5, 1.0), b=2, x=Q),
    ph(85, (.5, .46, 1.0), (.60, .40, 1.15), x=Q),
    ph(75, (.5, .46, 1.0), (.5, .36, 1.15), x=Q),
    ph(94, (.55, .5, 1.0), (.57, .48, 1.08), x=Q),
    ph(101, (.5, .5, 1.0), (.45, .5, 1.14), b=2, x=Q),
    ph(98, (.5, .5, 1.0), (.5, .58, 1.30), x=Q),
    ph(103, (.38, .5, 1.0), (.62, .5, 1.0), b=2, x=0.3),
    # F  1:20  verse 2: first sessions, last stretch, opening night
    ph(128, (.5, .40, 1.10), (.5, .33, 1.40)),
    ph(133, (.42, .30, 1.0), (.40, .26, 1.2)),                 # balloons at the entrance, 1 Jan
    vd(11, 1.0, b=2),
    ph(157, (.55, .5, 1.0), (.60, .5, 1.10), cap='ינואר 2026'),
    vd(18, 4.0, b=2),
    ph(148, (.35, .5, 1.0), (.65, .5, 1.0)),
    ph(145, (.5, .5, 1.0), (.5, .5, 1.10)),
    vd(22, 1.0, b=1),
    ph(282, (.5, .42, 1.0), (.45, .33, 1.20)),
    ph(606, (.27, .42, 1.15), (.60, .42, 1.15), b=2),         # laughing on the mat, opening night
    ph(287, (.36, .5, 1.0), (.60, .5, 1.0), b=2),
    ph(267, (.5, .43, 1.0), (.5, .40, 1.15)),
    # G  1:52  chorus 2: the year
    ph(300, (.45, .48, 1.0), (.38, .45, 1.2), x=Q),
    ph(330, (.45, .45, 1.2), (.40, .43, 1.5), x=Q, cap='פברואר 2026'),
    vd(34, 0.0, b=2, x=Q, speed=0.9),
    vd(91, 15.4, b=1, x=Q),                                   # Muay Thai sparring with the coach
    ph(398, (.5, .42, 1.0), (.5, .40, 1.08), x=Q),
    ph(604, (.28, .5, 1.0), (.52, .5, 1.0), x=Q, cap='אביב 2026'),
    vd(41, 1.3, b=2, x=Q),
    ph(603, (.30, .5, 1.0), (.68, .5, 1.0), x=Q),
    vd(53, 2.8, b=2, x=Q, z=1.45, fx=.55, fy=.8, cap='קיץ 2026'),
    vd(56, 1.2, b=1, x=Q),
    ph(422, (.55, .55, 1.0), (.60, .58, 1.25), x=Q),
    ph(423, (.30, .5, 1.0), (.70, .5, 1.0), b=2, x=Q),
    ph(426, (.5, .5, 1.0), (.60, .5, 1.15), x=Q),
    ph(441, (.32, .5, 1.0), (.68, .5, 1.0), b=2, x=Q),
    ph(451, (.45, .5, 1.0), (.47, .48, 1.12), x=Q),
    # H  2:32
    ph(462, (.36, .5, 1.0), (.34, .48, 1.15), x=0.2, cap='סתיו 2026'),
    ph(488, (.55, .5, 1.0), (.65, .5, 1.20), x=0.2),
    vd(90, 11.6, b=1, x=0.2, speed=0.84),                     # the laugh at the end of the skit
    ph(491, (.45, .6, 1.0), (.35, .70, 1.20), x=0.2),
    vd(83, 67.3, b=1, x=0.2, z=1.6, fx=.45, fy=.42, cap='נובמבר 2026'),
    ph(511, (.33, .5, 1.0), (.67, .5, 1.0), x=0.2),
    vd(81, 1.0, b=2, x=0.2),                                  # a full class, last week
    # I  2:48  the quiet bars: everyone listening, today's class, the kids
    ph(510, (.36, .5, 1.0), (.66, .5, 1.0), b=2, x=0.8),
    vd(89, 1.5, b=2, x=0.8),
    ph(424, (.5, .5, 1.0), (.5, .5, 1.07), b=2, x=0.8, base='fit', bgk=0.85),
    # J  3:00  last chorus: medals, laughs, everyone
    ph(602, (.43, .5, 1.0), (.40, .5, 1.12), b=2, x=0.3),     # the competition, with medals
    ph(601, (.44, .52, 1.0), (.47, .50, 1.10), b=2, x=Q),     # the four in gis
    ph(605, (.26, .5, 1.0), (.74, .5, 1.0), b=2, x=Q),
    ph(503, (.45, .5, 1.15), (.42, .5, 1.22), b=.5, x=.07),
    ph(497, (.6, .4, 1.1), (.6, .4, 1.18), b=.5, x=.07),
    # the last picture stays until the song ends
    ph(435, (.5, .62, 1.33), (.5, .5, 1.0), b=3, x=1.0, base='fit', bgk=0.85, ease=True),
]

CAPTIONS = [dict(shot=i, text=sh['cap'], dt=sh.get('capdt', 0.3), dur=sh.get('capdur', 3.0)) for i, sh in enumerate(SHOTS) if 'cap' in sh]

END_TEXT = dict(lines=['שנה אחת.', 'תודה לכל מי שבנה אותה איתנו'], y=1560, sizes=[92, 44], weights=[500, 300], dt=5.6, spacing=26)
