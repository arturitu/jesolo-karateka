#!/usr/bin/env python3
"""
Normalizes the 4x4 facial expressions sprite sheet into a crisp 2048x2048
atlas (512x512 per cell — 2x resolution) with generous fill and clean
transparent margins so expressions appear bold, large, and bleed-free on
the chibi karateka's head.
"""

from pathlib import Path
from PIL import Image


CELL_SIZE = 512  # 2048x2048 total atlas (2x larger than 1024x1024)
GRID_COLS = 4
GRID_ROWS = 4
SAFE_MARGIN = 22  # Transparent padding around each 512x512 cell
MAX_CONTENT = CELL_SIZE - SAFE_MARGIN * 2
BASE_BOOST = 1.42  # Enlarges facial features relative to the original 256px cell


def prepare_expressions(
    src_path: Path = Path("assets/expressions_raw.png"),
    dst_path: Path = Path("public/textures/expressions.png"),
) -> Path:
    src = Image.open(src_path).convert("RGBA")
    w, h = src.size
    src_cell_w = w // GRID_COLS
    src_cell_h = h // GRID_ROWS
    res_ratio = CELL_SIZE / float(src_cell_w)

    out = Image.new("RGBA", (CELL_SIZE * GRID_COLS, CELL_SIZE * GRID_ROWS), (0, 0, 0, 0))

    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            cell = src.crop((
                col * src_cell_w,
                row * src_cell_h,
                (col + 1) * src_cell_w,
                (row + 1) * src_cell_h,
            ))

            # Trim fully transparent border (alpha > 8)
            alpha_mask = cell.getchannel("A").point(lambda a: 255 if a > 8 else 0)
            bbox = alpha_mask.getbbox()
            if not bbox:
                continue

            cropped = cell.crop(bbox)
            cw, ch = cropped.size

            # Scale up cleanly for the 2x atlas & larger face presence, capped to keep safe margins
            target_scale = min(res_ratio * BASE_BOOST, MAX_CONTENT / max(cw, ch))
            new_w = max(1, int(round(cw * target_scale)))
            new_h = max(1, int(round(ch * target_scale)))
            cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)

            paste_x = col * CELL_SIZE + (CELL_SIZE - new_w) // 2
            paste_y = row * CELL_SIZE + (CELL_SIZE - new_h) // 2
            out.alpha_composite(cropped, (paste_x, paste_y))

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst_path, "PNG", optimize=True)
    print(f"[expressions] Wrote 2x normalized 4x4 atlas -> {dst_path} ({out.size[0]}x{out.size[1]})")
    return dst_path


if __name__ == "__main__":
    prepare_expressions()
