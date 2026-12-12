"""
Certificate generator module.
Generates certificates by overlaying text onto template images using Pillow.
Supports PNG, JPG, and PDF templates.
"""

import os
import io
from collections import Counter

try:
    import fitz  # PyMuPDF for PDF template editing (optional in serverless deployments)
except ImportError:  # pragma: no cover - depends on the deployment
    fitz = None

from PIL import Image, ImageDraw, ImageFont

from config import Config

# Cache for fonts
_font_cache = {}


def _get_font(font_path, size):
    """Get or load a font with caching."""
    cache_key = (font_path, size)
    if cache_key not in _font_cache:
        try:
            _font_cache[cache_key] = ImageFont.truetype(font_path, size)
        except (IOError, OSError):
            # Fallback to default font
            _font_cache[cache_key] = ImageFont.load_default()
    return _font_cache[cache_key]


def _get_liberation_bold_italic():
    """Resolve the Liberation Serif Bold Italic font file.

    Spec: /usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf
    with the project-bundled fonts/LiberationSerif-BoldItalic.ttf as fallback.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
        os.path.join(base_dir, "fonts", "LiberationSerif-BoldItalic.ttf"),
        "fonts/LiberationSerif-BoldItalic.ttf",
    ]
    for p in candidates:
        if p and os.path.exists(p):
            return p
    return None


def _get_available_fonts():
    """Return a list of available font paths, preferring common system fonts.
    Prioritizes Liberation Serif Bold Italic when available."""
    # Get the base directory for project fonts
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    liberation_bold_italic = os.path.join(base_dir, "fonts", "LiberationSerif-BoldItalic.ttf")

    font_candidates = [
        # Project font (preferred) - Liberation Serif Bold Italic
        liberation_bold_italic,
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
        # macOS
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Helvetica.ttf",
        "/Library/Fonts/Arial.ttf",
        "/System/Library/Fonts/Times.ttc",
        "/System/Library/Fonts/Georgia.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        # Linux
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        # Windows
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\calibri.ttf",
        "C:\\Windows\\Fonts\\times.ttf",
    ]

    available = []
    for font_path in font_candidates:
        if os.path.exists(font_path):
            available.append(font_path)

    return available


# Certificate typography spec (single source of truth).
NEAR_BLACK = (20, 20, 20)
NAME_START_SIZE = 70
NAME_MAX_WIDTH = 1150
EVENT_START_SIZE = 70
EVENT_MAX_WIDTH = 1400
DATE_START_SIZE = 44
DATE_MAX_WIDTH = 700
PRIZE_START_SIZE = 44
PRIZE_MAX_WIDTH = 500


def _fit_font_to_width(draw, text, font_path, start_size, max_width, min_size=18):
    """Pick the largest font size (starting at start_size) whose rendered
    width fits within max_width. Returns (font, size)."""
    size = start_size
    while size > min_size:
        font = _get_font(font_path, size)
        try:
            bbox = draw.textbbox((0, 0), text, font=font)
            w = bbox[2] - bbox[0]
        except Exception:
            break
        if w <= max_width:
            return font, size
        size -= 2
    return _get_font(font_path, min_size), min_size


def _get_bold_font(font_path):
    """Get a bold variant of a font. For Liberation Serif Bold Italic, returns itself."""
    # If the font is already Liberation Serif Bold Italic, return it as-is
    if "LiberationSerif-BoldItalic" in font_path:
        return font_path

    bold_variants = {
        "/System/Library/Fonts/Helvetica.ttc": "/System/Library/Fonts/Helvetica-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttf": "/System/Library/Fonts/Helvetica-Bold.ttf",
        "/Library/Fonts/Arial.ttf": "/Library/Fonts/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf": "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    }
    bold_path = bold_variants.get(font_path)
    if bold_path and os.path.exists(bold_path):
        return bold_path
    return font_path


def _sample_background_color(img, cx, cy, radius=8):
    """
    Sample the most common color around a bounding box area to use as a masking background.
    Samples from multiple points (center, above, below, left, right of the area)
    to avoid picking up a decorative border or accent line.
    Falls back to white if the image can't be sampled.
    """
    width, height = img.size

    # Sample from multiple points around the area for robustness
    sample_points = [
        (cx, cy),           # center
        (cx, max(0, cy - radius * 2)),  # above
        (cx, min(height - 1, cy + radius * 2)),  # below
        (max(0, cx - radius * 2), cy),  # left
        (min(width - 1, cx + radius * 2), cy),  # right
    ]

    pixels = []
    for px, py in sample_points:
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                sx = px + dx
                sy = py + dy
                if 0 <= sx < width and 0 <= sy < height:
                    try:
                        p = img.getpixel((sx, sy))
                        if isinstance(p, tuple):
                            pixels.append(p[:3])  # Use RGB
                        else:
                            pixels.append((p, p, p))
                    except Exception:
                        pass

    if pixels:
        return Counter(pixels).most_common(1)[0][0]
    return (255, 255, 255)


def _erase_text_area(draw, img, text_x, text_y, text_width, text_height, padding=6):
    """
    Erase a rectangular area by painting over it with the sampled background color.
    This removes any placeholder text baked into the template before drawing new text.
    """
    # Sample background color from just above the text area
    bg_color = _sample_background_color(
        img, 
        text_x + text_width // 2, 
        max(0, text_y - 10)
    )
    
    # Paint a filled rectangle to erase any placeholder text or artifacts
    draw.rectangle(
        [
            (text_x - padding, text_y - padding),
            (text_x + text_width + padding, text_y + text_height + padding),
        ],
        fill=bg_color,
    )


def generate_from_image_template(
    template_path, output_path, data, placeholders=None, dpi=300
):
    """
    Generate a certificate from an image template by drawing text on it.
    Automatically masks/erases placeholder text areas before drawing values.

    Args:
        template_path: Path to the template image
        output_path: Path where the certificate will be saved
        data: Dict of field_name -> value mappings
        placeholders: Optional list of placeholder definitions with position info.
                      If None, fields are auto-positioned.
    """
    img = Image.open(template_path).convert("RGBA")
    
    # Work directly on the image (not a transparent overlay) so we can
    # erase placeholder text before drawing new values.
    img_rgb = img.convert("RGB")
    draw = ImageDraw.Draw(img_rgb)

    width, height = img_rgb.size

    # Typography spec: Liberation Serif Bold Italic + near-black for all fields.
    spec_font = _get_liberation_bold_italic()
    fonts = _get_available_fonts()
    primary_font = spec_font or (fonts[0] if fonts else None)
    ink = NEAR_BLACK
    # Spec pixel boxes were measured on 2000px-wide templates; scale for others.
    scale = width / 2000.0

    def _clean_date(v):
        val_str = str(v).strip()
        for time_pattern in [" 00:00:00", "T00:00:00", " 00:00", "T00:00"]:
            if time_pattern in val_str:
                val_str = val_str.replace(time_pattern, "")
        return val_str.strip()

    def _field_box(field_name, start_size, max_w):
        fn = (field_name or "").lower()
        if fn in ("participant_name", "name"):
            return start_size if start_size else NAME_START_SIZE, int(NAME_MAX_WIDTH * scale)
        if fn in ("event_name", "event"):
            return start_size if start_size else EVENT_START_SIZE, int(EVENT_MAX_WIDTH * scale)
        if fn == "date":
            return start_size if start_size else DATE_START_SIZE, int(DATE_MAX_WIDTH * scale)
        if fn == "prize_position":
            return start_size if start_size else PRIZE_START_SIZE, int(PRIZE_MAX_WIDTH * scale)
        return start_size or 36, int(max_w)

    if placeholders:
        # Use predefined placeholder positions, but enforce the spec
        # font (Liberation Serif Bold Italic) and near-black ink.
        for ph in placeholders:
            field_name = ph.get("field", "")
            value = data.get(field_name, "")

            if not value:
                continue

            if field_name.lower() == "date":
                value = _clean_date(value)
                if not value:
                    continue
            value = str(value)

            # Position from placeholder definition; style from spec.
            x = ph.get("x", width // 2)
            y = ph.get("y", height // 2)
            req_size = ph.get("font_size", 0) or None
            alignment = ph.get("alignment", "center")
            font_path = primary_font

            start_size, max_w = _field_box(field_name, req_size, EVENT_MAX_WIDTH * scale)
            font, _ = _fit_font_to_width(draw, value, font_path, start_size, max_w)

            # Handle text drawing with alignment
            bbox = draw.textbbox((0, 0), value, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]

            if alignment == "center":
                text_x = x - text_width // 2
            elif alignment == "right":
                text_x = x - text_width
            else:
                text_x = x

            text_y = y - text_height // 2

            # Erase any placeholder text at this position before drawing
            _erase_text_area(draw, img_rgb, text_x, text_y, text_width, text_height)
            draw.text((text_x, text_y), value, fill=ink, font=font)
    else:
        # Auto-position placeholders with smart layout
        # First, attempt to detect dashed lines in the image
        def detect_dashed_lines(img):
            width, height = img.size
            img_l = img.convert('L')
            
            lines = []
            start_x = int(width * 0.2)
            end_x = int(width * 0.8)
            scan_width = end_x - start_x
            
            pixels = img_l.load()
            
            # Scan below the top 30% to avoid headers/borders
            for y in range(int(height * 0.3), height):
                dark_count = sum(1 for x in range(start_x, end_x) if pixels[x, y] < 150)
                if dark_count > scan_width * 0.25:
                    lines.append(y)
                    
            grouped = []
            if lines:
                cur_group = [lines[0]]
                for y in lines[1:]:
                    if y - cur_group[-1] < 15:
                        cur_group.append(y)
                    else:
                        grouped.append(cur_group)
                        cur_group = [y]
                grouped.append(cur_group)

            valid_lines = []
            for g in grouped:
                y_center = sum(g) // len(g)
                g_height = len(g)
                
                if g_height <= 6:
                    x_min, x_max = width, 0
                    for y in range(max(0, y_center-2), min(height, y_center+3)):
                        for x in range(width):
                            if pixels[x, y] < 150:
                                if x < x_min: x_min = x
                                if x > x_max: x_max = x
                    
                    line_width = x_max - x_min
                    if line_width > width * 0.2:
                        valid_lines.append(y_center)
            
            return valid_lines

        detected_lines = detect_dashed_lines(img_rgb)

        # Spec layout, measured on 2000x1414 templates (proportional so any
        # template size works). Reference line rows:
        #   name solid line  ~y=746, event dashed ~y=895, date dashes ~y=1159,
        #   prize blank      ~y=803 (winner templates only).
        center_x = width // 2
        name_line_y = detected_lines[0] if len(detected_lines) >= 1 else int(height * 0.5275)
        # Prefer detected lines, else proportional guesses.
        if len(detected_lines) >= 3:
            event_line_y = detected_lines[-2]
            date_line_y = detected_lines[-1]
        else:
            event_line_y = int(height * 0.6330)
            date_line_y = int(height * 0.8200)
        prize_line_y = int(height * 0.5680)

        name_max_w = int(NAME_MAX_WIDTH * scale)
        event_max_w = int(EVENT_MAX_WIDTH * scale)
        date_max_w = int(DATE_MAX_WIDTH * scale)
        prize_max_w = int(PRIZE_MAX_WIDTH * scale)
        name_start = int(NAME_START_SIZE * scale) or NAME_START_SIZE
        event_start = int(EVENT_START_SIZE * scale) or EVENT_START_SIZE
        date_start = int(DATE_START_SIZE * scale) or DATE_START_SIZE
        prize_start = int(PRIZE_START_SIZE * scale) or PRIZE_START_SIZE

        def _printed_content_bottom(line_y, cx):
            """Lowest row of printed artwork above a line, near its center."""
            try:
                gray = img_rgb.convert("L")
                gp = gray.load()
                x0 = max(0, cx - int(500 * scale))
                x1 = min(width, cx + int(500 * scale))
                for yy in range(line_y - 6, max(0, line_y - int(220 * scale)), -1):
                    count = sum(1 for xx in range(x0, x1, 3) if gp[xx, yy] < 150)
                    if count > 2:
                        return yy
            except Exception:
                pass
            return None

        def _draw_on_line(text, line_y, start_size, max_w,
                          min_gap_above=0, fit_w=None, centered_at=None):
            """Draw text resting just above the underline at line_y.

            The rule stays intact underneath, like writing on ruled paper.
            Shrinks from start_size until the text fits max_w (and fit_w when
            given) and keeps a real gap below the printed text above it.
            """
            allowed = max_w if fit_w is None else min(max_w, fit_w)
            cx = centered_at if centered_at is not None else center_x
            size = start_size
            min_size = max(14, int(18 * scale))
            fixed_bottom = line_y - int(95 * scale)
            if min_gap_above:
                content_bottom = _printed_content_bottom(line_y, cx)
                if content_bottom is not None:
                    fixed_bottom = max(fixed_bottom, content_bottom + int(2 * scale))
            while True:
                font = _get_font(primary_font, size) if primary_font else ImageFont.load_default()
                bbox = draw.textbbox((0, 0), text, font=font)
                tw = bbox[2] - bbox[0]
                ink_top = line_y - 3 - bbox[3] + bbox[1]
                fits_w = tw <= allowed
                fits_h = (ink_top >= fixed_bottom) if min_gap_above else True
                if (fits_w and fits_h) or size <= min_size:
                    break
                size -= 2
            # Center the ink (not the advance box) and rest the whole glyph,
            # descenders included, just above the rule so nothing crosses it.
            tx = cx - tw // 2 - bbox[0]
            ty = line_y - 3 - bbox[3]
            draw.text((tx, ty), text, fill=ink, font=font)
            return size

        # ---------- 1. Participant Name ----------
        # Liberation Serif Bold Italic, starts at 70pt, shrinks to fit 1150px box.
        name_val = (data.get("participant_name") or data.get("Participant Name")
                    or data.get("Name") or data.get("name") or "")
        name_val = str(name_val).strip()
        if name_val and primary_font:
            _draw_on_line(name_val, name_line_y, name_start, name_max_w)

        # ---------- 2. Prize position (winner templates only) ----------
        # Same family. Rendered ONLY when the template has an inline
        # "For securing ___ place" blank: detected as a long contiguous dark
        # run near prize_line_y (body copy yields only short glyph runs).
        prize_val = str(data.get("prize_position", "") or "").strip()
        if (prize_val and prize_val.lower() not in ("", "none", "participation", "participant")
                and primary_font):
            try:
                gray_probe = img_rgb.convert("L")
                gp = gray_probe.load()
                py = max(0, min(height - 1, prize_line_y))
                y0, y1 = max(0, py - 45), min(height, py + 46)
                # Column profile over the band: dash-only columns are dark on
                # just a few rows (thin rule), while body-copy columns are
                # dark on many rows (tall glyphs). The blank is a wide span
                # of dash-only columns; plain sentences have none.
                xa, xb = int(width * 0.15), int(width * 0.85)
                prof = []
                for x in range(xa, xb):
                    c = 0
                    for y in range(y0, y1):
                        if gp[x, y] < 150:
                            c += 1
                    prof.append(c)
                spans, cur, gap = [], None, 0
                for i, c in enumerate(prof):
                    if 1 <= c <= 6:
                        if cur is None:
                            cur = [i, i]
                        elif gap > 15:
                            spans.append(tuple(cur))
                            cur = [i, i]
                        else:
                            cur[1] = i
                        gap = 0
                    elif c == 0:
                        gap += 1
                        if gap > 15 and cur is not None:
                            spans.append(tuple(cur))
                            cur = None
                    else:
                        if cur is not None:
                            spans.append(tuple(cur))
                            cur = None
                        gap = 0
                if cur is not None:
                    spans.append(tuple(cur))
                blank = None
                if spans:
                    s = max(spans, key=lambda t: t[1] - t[0])
                    bw = s[1] - s[0]
                    dashcols = sum(1 for i in range(s[0], s[1] + 1) if 1 <= prof[i] <= 6)
                    if bw >= int(250 * scale) and dashcols >= 0.5 * bw:
                        bx0, bx1 = xa + s[0], xa + s[1]
                        besty, bestc = py, -1
                        for y in range(y0, y1):
                            cc = sum(1 for x in range(bx0, bx1 + 1) if gp[x, y] < 150)
                            if cc > bestc:
                                bestc, besty = cc, y
                        blank = (bx0, bx1, besty)
            except Exception:
                blank = None
            if blank is not None:
                bx0, bx1, by = blank
                # Same fill-in style as name/event: sit on the blank's dashes,
                # erasing only the segment beneath the value.
                _draw_on_line(
                    prize_val, by, prize_start, prize_max_w,
                    fit_w=(bx1 - bx0) - int(20 * scale),
                    centered_at=(bx0 + bx1) // 2,
                )

        # ---------- 3. Event Name ----------
        # Liberation Serif Bold Italic, starts at 58pt, shrinks to fit 1400px
        # width and to stay below the fixed printed text above it.
        event_val = (data.get("event_name") or data.get("Event")
                     or data.get("event") or data.get("Event Name") or "")
        event_val = str(event_val).strip()
        if event_val and primary_font:
            _draw_on_line(event_val, event_line_y, event_start,
                          event_max_w, min_gap_above=1)

        # ---------- 4. Date ----------
        # Liberation Serif Bold Italic, starts at 44pt, shrinks to fit the
        # date dash box (~700px at reference scale).
        date_val = _clean_date(data.get("date") or data.get("Date") or "")
        if date_val and primary_font:
            # Detect the date dash segment on this row to center within it.
            try:
                gray = img_rgb.convert("L")
                gpix = gray.load()
                y = max(0, min(height - 1, date_line_y))
                runs, cur = [], None
                for x in range(width):
                    if gpix[x, y] < 150:
                        if cur is None:
                            cur = [x, x]
                        else:
                            cur[1] = x
                    elif cur is not None:
                        runs.append(tuple(cur))
                        cur = None
                if cur is not None:
                    runs.append(tuple(cur))
                dash = max(runs, key=lambda r: r[1] - r[0]) if runs else None
            except Exception:
                dash = None
            if dash and (dash[1] - dash[0]) > int(200 * scale):
                dx0, dx1 = dash
                dcx = (dx0 + dx1) // 2
                allowed = min(date_max_w, (dx1 - dx0) - int(20 * scale))
                size = date_start
                min_size = max(12, int(16 * scale))
                while True:
                    font = _get_font(primary_font, size)
                    bbox = draw.textbbox((0, 0), date_val, font=font)
                    tw = bbox[2] - bbox[0]
                    if tw <= allowed or size <= min_size:
                        break
                    size -= 2
                tx = dcx - tw // 2 - bbox[0]
                ty = y - 4 - bbox[3]
                draw.text((tx, ty), date_val, fill=ink, font=font)
            else:
                _draw_on_line(date_val, date_line_y, date_start,
                              date_max_w)


    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    img_rgb.save(output_path, "PDF", resolution=dpi)
    return output_path


def generate_from_pdf_template(
    template_path, output_path, data, placeholders=None
):
    """
    Generate a certificate from a PDF template using PyMuPDF (fitz).
    Dynamically detects underscore placeholder positions by scanning text
    spans, erases complete lines, and redraws them with filled values.

    Handles templates with these placeholder patterns:
      - Name: large underscore text (script font, size > 50)
      - Event: "for having [won Nth prize / participated] in ______"
               followed by a continuation line of underscores
      - Date: "held on ______ ."
    """
    if fitz is None:
        raise RuntimeError(
            "PDF templates are not supported in this deployment. Upload PNG or JPG templates instead."
        )

    doc = fitz.open(template_path)
    page = doc[0]

    # Get absolute base directory of the project
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # --- Typography spec: Liberation Serif Bold Italic, near-black (20,20,20) ---
    spec_candidates = [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
        os.path.join(base_dir, "fonts", "LiberationSerif-BoldItalic.ttf"),
        "fonts/LiberationSerif-BoldItalic.ttf",
    ]
    script_font_name = "helv"
    niconne_font = None  # reused as the spec-font measurer
    body_render_font = "helv"
    montserrat_font = None
    body_render_font_bold = "hebo"  # fallback built-in Helvetica Bold
    spec_registered = False
    for font_path in spec_candidates:
        if os.path.exists(font_path):
            try:
                page.insert_font(fontname="LiberationBI", fontfile=font_path)
                script_font_name = "LiberationBI"
                body_render_font = "LiberationBI"
                body_render_font_bold = "LiberationBI"
                niconne_font = fitz.Font(fontfile=font_path)
                montserrat_font = niconne_font
                spec_registered = True
                break
            except Exception:
                pass

    # Legacy fallbacks (kept only if the spec font is unavailable).
    if not spec_registered:
        for font_path in [
            os.path.join(base_dir, "fonts", "Niconne-Regular.ttf"),
            "fonts/Niconne-Regular.ttf"
        ]:
            if os.path.exists(font_path):
                try:
                    page.insert_font(fontname="Niconne", fontfile=font_path)
                    script_font_name = "Niconne"
                    niconne_font = fitz.Font(fontfile=font_path)
                    break
                except Exception:
                    pass
        for font_path in [
            os.path.join(base_dir, "fonts", "Montserrat-Regular.ttf"),
            "fonts/Montserrat-Regular.ttf"
        ]:
            if os.path.exists(font_path):
                try:
                    page.insert_font(fontname="Montserrat", fontfile=font_path)
                    body_render_font = "Montserrat"
                    montserrat_font = fitz.Font(fontfile=font_path)
                    break
                except Exception:
                    pass
        for font_path in [
            os.path.join(base_dir, "fonts", "Montserrat-Bold.ttf"),
            "fonts/Montserrat-Bold.ttf"
        ]:
            if os.path.exists(font_path):
                try:
                    page.insert_font(fontname="MontserratBold", fontfile=font_path)
                    body_render_font_bold = "MontserratBold"
                    break
                except Exception:
                    pass

    # Near-black ink per spec: RGB (20, 20, 20) -> 0..1 range for PyMuPDF.
    SPEC_INK = (20 / 255, 20 / 255, 20 / 255)

    def get_text_width(text, is_script=False, size=12):
        """Measure text width using loaded TTF files, falling back to base-14 Helvetica."""
        if is_script and niconne_font:
            try:
                return niconne_font.text_length(text, fontsize=size)
            except Exception:
                pass
        elif not is_script and montserrat_font:
            try:
                return montserrat_font.text_length(text, fontsize=size)
            except Exception:
                pass
        return fitz.get_text_length(text, fontname="helv", fontsize=size)

    # --- Scan all text spans to locate placeholder fields dynamically ---
    text_blocks = page.get_text(
        "dict", flags=fitz.TEXT_PRESERVE_WHITESPACE
    )["blocks"]

    name_span = None          # Large underscore placeholder for participant name
    event_line1_span = None   # "for having won Xth prize in ______..."
    event_line2_span = None   # "______________________" continuation line
    date_span = None          # "held on ______ ."

    for block in text_blocks:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                size = span["size"]
                bbox_y0 = span["bbox"][1]

                # Name placeholder: large font (>50pt), all underscores
                if size > 50 and all(c == "_" for c in text):
                    name_span = span

                # Event line 1: starts with "for having"
                elif text.lower().startswith("for having"):
                    event_line1_span = span

                # Event line 2: all underscores, body font size, below y=340
                elif (
                    all(c == "_" for c in text)
                    and 12 <= size <= 15
                    and bbox_y0 > 340
                ):
                    event_line2_span = span

                # Date line: contains "held" and underscores
                elif "held" in text.lower() and "_" in text:
                    date_span = span

    # --- Extract field values with flexible key matching ---
    participant_name = (
        data.get("participant_name")
        or data.get("Participant Name")
        or data.get("Name")
        or data.get("name")
        or ""
    )

    event_name = (
        data.get("Event")
        or data.get("event")
        or data.get("event_name")
        or data.get("Event Name")
        or ""
    )

    date_val = data.get("Date") or data.get("date") or ""

    body_fontsize = 13.1
    # Spec sizes for PDF templates (points): name starts at 70pt and shrinks
    # to fit its box; event starts at 58pt and shrinks to fit width / height.
    NAME_SPEC_START = 70
    EVENT_SPEC_START = 58

    # ---------- 1. Participant Name ----------
    if participant_name and name_span:
        name_str = str(participant_name).strip()
        nb = name_span["bbox"]  # (x0, y0, x1, y1)

        # Auto-size to fit within the placeholder width (with margin),
        # starting at the 70pt spec size.
        available_width = (nb[2] - nb[0]) - 40
        name_font_size = 16  # fallback minimum
        size = NAME_SPEC_START
        while size > 16:
            tw = get_text_width(name_str, is_script=True, size=size)
            if tw <= available_width:
                name_font_size = size
                break
            size -= 2
        else:
            name_font_size = 16

        # Erase the full underscore area
        page.draw_rect(
            fitz.Rect(nb[0] - 5, nb[1] - 2, nb[2] + 5, nb[3] + 2),
            color=(1, 1, 1),
            fill=(1, 1, 1),
            width=0,
            overlay=True,
        )

        # Center the name horizontally within the placeholder's bounding box using insert_textbox
        rect = fitz.Rect(nb[0], nb[1] - 15, nb[2], nb[3] + 15)
        page.insert_textbox(
            rect,
            name_str,
            fontname=script_font_name,
            fontsize=name_font_size,
            align=1,  # fitz.TEXT_ALIGN_CENTER
            color=SPEC_INK,
        )

    # ---------- 2. Event Name ----------
    if event_name and event_line1_span:
        event_str = str(event_name).strip()
        eb1 = event_line1_span["bbox"]
        full_text_line1 = event_line1_span["text"]

        # Extract the prefix (everything before underscores)
        underscore_idx = full_text_line1.find("_")
        if underscore_idx > 0:
            prefix = full_text_line1[:underscore_idx]
            # Ensure it ends with a space
            if not prefix.endswith(" "):
                prefix = prefix.rstrip() + " "
        else:
            prefix = ""

        # Erase event line 1 completely (prefix + underscores)
        page.draw_rect(
            fitz.Rect(eb1[0] - 5, eb1[1] - 2, eb1[2] + 5, eb1[3] + 2),
            color=(1, 1, 1),
            fill=(1, 1, 1),
            width=0,
            overlay=True,
        )

        # Erase event line 2 completely
        eb2 = None
        if event_line2_span:
            eb2 = event_line2_span["bbox"]
            page.draw_rect(
                fitz.Rect(eb2[0] - 5, eb2[1] - 2, eb2[2] + 5, eb2[3] + 2),
                color=(1, 1, 1),
                fill=(1, 1, 1),
                width=0,
                overlay=True,
            )

        # Determine text area boundaries from the widest span
        line_left = min(eb1[0], eb2[0]) if eb2 else eb1[0]
        line_right = max(eb1[2], eb2[2]) if eb2 else eb1[2]
        max_line_width = line_right - line_left
        text_area_center = (line_left + line_right) / 2

        # Build the combined text: prefix + event name
        combined_text = prefix + event_str

        # Spec: start at 58pt, shrink to fit width and the box height so the
        # text stays below the fixed printed text above it.
        event_font_size = EVENT_SPEC_START
        size = EVENT_SPEC_START
        while size > 10:
            tw = get_text_width(combined_text, is_script=False, size=size)
            if tw <= (max_line_width - 10):
                event_font_size = size
                break
            size -= 2
        else:
            event_font_size = 10

        # Determine a bounding box spanning from line 1 to line 2 (if present)
        top_y = eb1[1] - 5
        bottom_y = eb2[3] + 5 if eb2 else eb1[3] + 15
        rect = fitz.Rect(line_left, top_y, line_right, bottom_y)

        page.insert_textbox(
            rect,
            combined_text,
            fontname=body_render_font_bold,
            fontsize=event_font_size if spec_registered else body_fontsize,
            align=1,  # fitz.TEXT_ALIGN_CENTER
            color=SPEC_INK,
        )

    # ---------- 3. Date ----------
    if date_val and date_span:
        date_str = str(date_val).strip()

        # Clean 00:00:00 from date
        for time_pattern in [" 00:00:00", "T00:00:00", " 00:00", "T00:00"]:
            if time_pattern in date_str:
                date_str = date_str.replace(time_pattern, "")
        date_str = date_str.strip()

        db = date_span["bbox"]
        full_text = date_span["text"]

        # Extract prefix (everything before underscores, e.g. "held on ")
        underscore_idx = full_text.find("_")
        if underscore_idx > 0:
            prefix = full_text[:underscore_idx]
        else:
            prefix = "held on "

        # Erase the entire date line and redraw with filled value
        page.draw_rect(
            fitz.Rect(db[0] - 5, db[1] - 2, db[2] + 5, db[3] + 2),
            color=(1, 1, 1),
            fill=(1, 1, 1),
            width=0,
            overlay=True,
        )

        # Rebuild the full date text: "held on [date] ."
        full_date_text = f"{prefix}{date_str} ."
        rect = fitz.Rect(db[0], db[1] - 5, db[2], db[3] + 15)
        page.insert_textbox(
            rect,
            full_date_text,
            fontname=body_render_font_bold,
            fontsize=body_fontsize,
            align=1,  # fitz.TEXT_ALIGN_CENTER
            color=SPEC_INK,
        )

    # ---------- Save ----------
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc.save(output_path, garbage=4, deflate=True)
    doc.close()

    return output_path


def generate_certificate(
    template_path, template_type, output_path, data, placeholders=None
):
    """
    Generate a certificate using the appropriate method based on template type.

    Args:
        template_path: Path to the template file
        template_type: 'png', 'jpg', 'jpeg', or 'pdf'
        output_path: Path where the certificate PDF will be saved
        data: Dict of field values to populate
        placeholders: Optional list of placeholder definitions

    Returns:
        Path to the generated certificate
    """
    if template_type.lower() in ("png", "jpg", "jpeg"):
        return generate_from_image_template(
            template_path, output_path, data, placeholders
        )
    elif template_type.lower() == "pdf":
        return generate_from_pdf_template(
            template_path, output_path, data, placeholders
        )
    else:
        raise ValueError(f"Unsupported template type: {template_type}")
