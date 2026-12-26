"""What both systems share to make a screenshot for the model."""

import io

from PIL import Image, ImageDraw

# The longest side of a screenshot, in pixels: enough to read, and fewer tokens.
LONGEST_SIDE = 1280

# Their windows are painted black. From Freefall (MIT, see NOTICE): clients/core/src/privacy.rs.
PASSWORD_MANAGERS = [
    "1password", "bitwarden", "keepassxc", "keepass", "dashlane", "lastpass", "protonpass", "credentialuibroker",
    "seahorse", "gcrprompter", "kwalletmanager",
]


def is_password_manager(name: str) -> bool:
    plain = "".join(c for c in name.lower() if c.isalnum())
    return any(p in plain for p in PASSWORD_MANAGERS)


def black_out(image: Image.Image, windows: list, origin: tuple) -> None:
    """Paint password managers black. `windows`, from the lowest to the highest: (is one, whether it
    surely hides what is under it, its box on the desktop)."""
    if not any(w[0] for w in windows):
        return
    mask = Image.new("1", image.size, 0)
    draw = ImageDraw.Draw(mask)
    for secret, opaque, (left, top, right, bottom) in windows:
        if (secret or opaque) and right > left and bottom > top:
            draw.rectangle((left - origin[0], top - origin[1], right - origin[0] - 1, bottom - origin[1] - 1), fill=1 if secret else 0)
    image.paste((0, 0, 0), mask=mask)


def to_jpeg(image: Image.Image) -> bytes:
    scale = min(1, LONGEST_SIDE / max(image.size))
    if scale < 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    out = io.BytesIO()
    image.convert("RGB").save(out, "JPEG", quality=80)
    return out.getvalue()
