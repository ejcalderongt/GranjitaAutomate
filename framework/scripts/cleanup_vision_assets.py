"""Remove only local Vision images with matching received-response evidence."""
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone


def eligible(root, image, expected):
    root = Path(root).resolve()
    path = root / image
    if path.suffix.lower() not in ('.png', '.jpg', '.jpeg') or not path.is_file():
        return None
    resolved = path.resolve()
    if not any(resolved.is_relative_to(root / folder) for folder in ('runs', 'screenshots')):
        return None
    if any(part.is_symlink() or part.is_junction() for part in (path, *path.parents) if part != root and part.is_relative_to(root)):
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        return None
    return path


def clean(root, apply=False):
    root = Path(root).resolve()
    candidates = {}
    for record in (root / 'runs').rglob('*.json'):
        if record.is_symlink() or record.stat().st_size > 2_000_000:
            continue
        try:
            data = json.loads(record.read_text(encoding='utf-8-sig'))
            if not isinstance(data, dict) or not data.get('raw_response') or data.get('state') not in ('received', 'completed', 'error'):
                continue
            image, digest = data.get('image'), data.get('image_sha256')
            if not isinstance(image, str) or not isinstance(digest, str):
                continue
            path = eligible(root, image, digest)
            if path:
                candidates[path] = digest
        except (OSError, ValueError):
            continue
    report = dict(timestamp=datetime.now(timezone.utc).isoformat(), apply=apply, matched=len(candidates), deleted=[], bytes=0)
    for path, digest in candidates.items():
        if apply and eligible(root, str(path.relative_to(root)), digest):
            size = path.stat().st_size
            path.unlink()
            report['deleted'].append(dict(image=str(path.relative_to(root)), sha256=digest))
            report['bytes'] += size
    if apply:
        folder = root / 'runs'
        folder.mkdir(exist_ok=True)
        (folder / ('vision_cleanup_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f') + '.json')).write_text(json.dumps(report, indent=2), encoding='ascii')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    result = clean(Path(__file__).resolve().parents[1], args.apply)
    print(json.dumps({key: (len(value) if key == 'deleted' else value) for key, value in result.items()}))
