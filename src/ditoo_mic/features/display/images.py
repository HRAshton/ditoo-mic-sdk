"""Optional Pillow file input."""
from .pixels import PixelFrame

def load_image(path, *, resize=False, max_frames=255):
    """Load PNG, GIF, WebP etc. Optional Pillow; alpha over black."""
    try:
        from PIL import Image, ImageSequence
    except ImportError as exc:
        raise ValueError("install ditoo-mic-sdk[images]") from exc
    frames = []
    with Image.open(path) as image:
        for item in ImageSequence.Iterator(image):
            if len(frames) >= max_frames:
                raise ValueError(f"more than {max_frames} frames")
            duration = max(1, int(item.info.get("duration") or 100))
            rgba = item.convert("RGBA")
            if rgba.size != (16, 16):
                if not resize:
                    raise ValueError("image must be 16x16; use --resize")
                rgba.thumbnail((16, 16), Image.Resampling.NEAREST)
            canvas = Image.new("RGBA", (16, 16), (0, 0, 0, 255))
            canvas.alpha_composite(rgba, ((16 - rgba.width)//2, (16 - rgba.height)//2))
            frames.append(PixelFrame(tuple(canvas.convert("RGB").getdata()), duration))
    if not frames:
        raise ValueError("no image frames")
    return frames
