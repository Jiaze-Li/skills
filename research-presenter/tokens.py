"""Single source of truth for research-presenter mechanical style bounds."""

EMU_PER_PT = 12700

# Text size bounds (points & hundredths of a point)
TAG_PT = 16.0
TITLE_PT = 28.0
MIN_BODY_PT = 20.0
MIN_REMARK_PT = 12.0
MAX_REMARK_PT = 14.0

TAG_SZ = int(TAG_PT * 100)
TITLE_SZ = int(TITLE_PT * 100)
MIN_BODY_SZ = int(MIN_BODY_PT * 100)
MIN_NOTE_SZ = int(MIN_REMARK_PT * 100)
MAX_REMARK_SZ = int(MAX_REMARK_PT * 100)

# Vector arrow line widths (points & EMU)
MIN_ARROW_PT = 1.5
MIN_ARROW_W_EMU = int(round(MIN_ARROW_PT * EMU_PER_PT))
ARROW_WIDTH_PT = {'callout': 2.25, 'flow': 3.0}

# Raster image OCR thresholds (estimated pt on slide)
MIN_IMG_HARD_PT = 10.0
MIN_IMG_NOTE_PT = 12.0

# Layout spacing & stacked-equation height multiplier
MIN_GAP_EMU = 140000    # ~0.39 cm / 11 pt minimum vertical breathing gap
TALL_EQ_MULT = 2.4      # conservative height multiplier for <m:f> / <m:nary>

# Slide canvas & margins (standard 16:9 widescreen, EMU)
SLIDE_W = 12192000
EDGE = 100000
FOOTER_Y = 6419088
TITLE_MAX_CHARS = 62

# Named palette (6-hex RGB)
COLORS = {
    'navy': '102F47',
    'orange': 'E97132',
    'red': 'C0392B',
    'slate': '5A7D9A',
    'black': '000000',
    'tint_blue': 'EAF1F6',
    'tint_orange': 'FDF4EF',
}


def validate_size_for_role(size_pt, role='body'):
    """Enforce body >= 20 pt and remark in [12, 14] pt (no 15-19 pt dead zone)."""
    sz = float(size_pt)
    if role == 'body':
        if sz < MIN_BODY_PT:
            raise ValueError(f'body size {sz} pt is below minimum {MIN_BODY_PT} pt')
    elif role == 'remark':
        if not (MIN_REMARK_PT <= sz <= MAX_REMARK_PT):
            raise ValueError(f'remark size {sz} pt must be in {MIN_REMARK_PT}-{MAX_REMARK_PT} pt')
    else:
        raise ValueError(f'unknown role {role!r}; choose "body" or "remark"')
    return sz
