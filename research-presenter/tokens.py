"""Single source of truth for research-presenter mechanical style bounds."""

EMU_PER_PT = 12700

# Type scale. A style fixes size, weight and colour together; callers pick a style, never a size.
# name: (points, bold, colour name)
STYLES = {
    'title':    (28.0, True,  'black'),   # slide title placeholder
    'tag':      (16.0, True,  'navy'),    # section tag placeholder
    'key':      (24.0, True,  'orange'),  # the one message of the slide
    'equation': (24.0, False, 'black'),   # display equation
    'heading':  (20.0, True,  'navy'),    # column or row heading
    'body':     (20.0, False, 'black'),   # anything the audience must read
    'label':    (14.0, False, 'black'),   # names inside a drawing or beside a figure
    'note':     (12.0, False, 'black'),   # sources, conditions, remarks
}
DISPLAY_PT = 28.0                          # this size and above: covers, dividers, one big number
SCALE_PT = sorted({v[0] for k, v in STYLES.items() if k != 'tag'})

TAG_SZ = int(STYLES['tag'][0] * 100)
TITLE_SZ = int(STYLES['title'][0] * 100)
MIN_BODY_SZ = int(STYLES['body'][0] * 100)
MIN_NOTE_SZ = int(STYLES['note'][0] * 100)
SCALE_SZ = [int(p * 100) for p in SCALE_PT]
DISPLAY_SZ = int(DISPLAY_PT * 100)
LINE_SPACING = 1.1

# Vector arrow line widths (points & EMU)
MIN_ARROW_PT = 1.5
MIN_ARROW_W_EMU = int(round(MIN_ARROW_PT * EMU_PER_PT))
ARROW_WIDTH_PT = {'callout': 2.25, 'flow': 3.0}

# Raster image OCR thresholds (estimated pt on slide)
MIN_IMG_HARD_PT = 10.0
MIN_IMG_NOTE_PT = 12.0

# Layout spacing & stacked-equation height multiplier
MIN_GAP_EMU = 70000     # 0.19 cm of clear space between an equation and other text
SNAP_EMU = 90000        # left edges closer than this (0.25 cm) but not equal look misaligned

# Slide canvas & margins (standard 16:9 widescreen, EMU)
SLIDE_W = 12192000
EDGE = 100000
FOOTER_Y = 6419088
TITLE_MAX_CHARS = 62

# Content grid (cm). Every layout places its parts on these lines.
EMU_PER_CM = 360000
LEFT, WIDTH = 1.52, 30.83       # the title's letters start here (its box has a 0.25 cm inset)
TOP, BOTTOM = 3.9, 15.8         # body zone, down to the source line
KEY_Y, KEY_H = 13.9, 2.2        # key sentence strip (two lines at most)
SOURCE_Y, SOURCE_H = 16.39, 1.1
GUTTER = 1.2

# Named palette (6-hex RGB)
COLORS = {
    'navy': '102F47',
    'orange': 'E97132',
    'red': 'C0392B',
    'slate': '5A7D9A',
    'black': '000000',
    'tint_blue': 'EAF1F6',
    'tint_orange': 'FDF4EF',
    'rule': 'C9D6E0',
    'white': 'FFFFFF',
}


def validate_size(size_pt):
    """A size on the type scale (or display size); anything else is refused."""
    sz = float(size_pt)
    if sz not in SCALE_PT and sz < DISPLAY_PT:
        raise ValueError(f'{sz} pt is not on the type scale {SCALE_PT}; choose a style from tokens.STYLES')
    return sz
