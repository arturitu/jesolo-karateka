#!/usr/bin/env python3
"""
Normalizes the 4x4 facial expressions sprite sheet so every cell has clean
transparent padding (no texture bleed across tile borders under mipmapping)
while preserving consistent facial feature scale across all 16 expressions.
"""

from pathlib import Path
from PIL import Image


CELL_SIZE = 256
GRID_COLS = 4
GRID_ROWS = 4
SAFE_MARGIN = 14  # Transparent padding around each cell to prevent UV bleed
MAX_CONTENT = CELL_SIZE - SAFE_MARGIN * 2


def prepare_expressions(
    src_path: Path = Path("assets/expressions_raw.png"),
    dst_path: Path = Path("public/textures/expressions.png"),
) -> Path:
    src = Image.open(src_path).convert("RGBA")
    w, h = src.size
    src_cell_w = w // GRID_COLS
    src_cell_h = h // GRID_ROWS

    out = Image.new("RGBA", (CELL_SIZE * GRID_COLS, CELL_SIZE * GRID_ROWS), (0, 0, 0, 0))

    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            cell = src.crop((
                col * src_cell_w,
                row * src_cell_h,
                (col + 1) * src_cell_w,
                (row + 1) * src_cell_h,
            ))

            # Trim only fully transparent border (alpha > 8)
            alpha_mask = cell.getchannel("A").point(lambda a: 255 if a > 8 else 0)
            bbox = alpha_mask.getbbox()
            if not bbox:
                continue

            cropped = cell.crop(bbox)
            cw, ch = cropped.size

            # Only downscale if the artwork exceeds MAX_CONTENT (never upscale small faces)
            scale = min(1.0, MAX_CONTENT / max(cw, ch))
            if scale < 1.0:
                new_w = max(1, int(round(cw * scale)))
                new_h = max(1, int(round(ch * scale)))
                cropped = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
                cw, ch = new_w, new_h

            # Center cleanly inside the 256x256 tile
            paste_x = col * CELL_SIZE + (CELL_SIZE - cw) // 2
            paste_y = row * CELL_SIZE + (CELL_SIZE - ch) // 2
            out.alpha_composite(cropped, (paste_x, paste_y))

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst_path, "PNG", optimize=True)
    print(f"[expressions] Wrote normalized 4x4 atlas -> {dst_path} ({out.size[0]}x{out.size[1]})")
    return dst_path


if __name__ == "__main__":
    prepare_expressions()
