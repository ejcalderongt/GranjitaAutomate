"""Explicit screen-to-text observations. No image persistence or cloud upload."""
import base64
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
from PIL import Image


def local_ocr(png):
    if len(png) > 8 * 1024 * 1024:
        raise ValueError('screen_too_large')
    with Image.open(BytesIO(png)) as image:
        if image.format != 'PNG' or image.width * image.height > 20_000_000:
            raise ValueError('invalid_screen_image')
        image.verify()
    script = Path(__file__).resolve().parents[1]/'scripts/Read-ScreenText.ps1'
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script.read_text(encoding='ascii')],
        input=base64.b64encode(png).decode('ascii'), capture_output=True, text=True,
        encoding='utf-8', errors='replace', timeout=40, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError('local_ocr_unavailable')
    data = json.loads(result.stdout)
    if not isinstance(data.get('text'), str) or len(data['text']) > 20000:
        raise ValueError('invalid_ocr_response')
    return data


def candidates(text, app):
    """Syntactic candidates only: a feed mention is not an account owner."""
    found = []
    for email in sorted(set(re.findall(r'(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text))):
        found.append({'kind': 'email', 'value': email, 'state': 'unverified'})
    pattern = r'(?<![\w@])@[A-Za-z0-9_]{1,15}(?![\w.])' if app == 'x' else r'(?<![\w@])@[A-Za-z0-9._]{1,64}'
    for handle in sorted(set(re.findall(pattern, text))):
        found.append({'kind': 'handle', 'value': handle, 'state': 'unverified'})
    for url in sorted(set(re.findall(r'https://(?:www\.tiktok\.com/@[A-Za-z0-9._]+|x\.com/[A-Za-z0-9_]+)', text))):
        found.append({'kind': 'profile_url', 'value': url, 'state': 'unverified'})
    return found[:100]
