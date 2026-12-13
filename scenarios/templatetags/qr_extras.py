import base64
import io

import qrcode
from django import template

register = template.Library()


@register.filter
def qr_data_uri(url: str) -> str:
    """QR code for `url` as an inline PNG data URI."""
    img = qrcode.make(url or "", box_size=6, border=2)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def host_of(url: str) -> str:
    from urllib.parse import urlparse
    try:
        return urlparse(url or "").netloc or url
    except ValueError:
        return url
