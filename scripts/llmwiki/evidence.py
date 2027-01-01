"""Verify a private vault's optional evidence.json without reading external links."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote


def _local(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name or name.startswith('/') or '..' in name.split('/'):
        raise ValueError('invalid evidence path')
    path = root / name
    if path.relative_to(root).as_posix() != name or path.resolve() != path:
        raise ValueError('invalid evidence path: ' + name)
    return path


def load(root: Path) -> dict | None:
    root = root.resolve()
    path = _local(root, 'evidence.json')
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if not (isinstance(data, dict) and data.get('version') == 1
            and isinstance(data.get('frozen'), dict) and data['frozen']
            and isinstance(data.get('required'), list) and isinstance(data.get('links'), dict)):
        raise ValueError('invalid evidence manifest')
    for name in [*data['frozen'], *data['required']]:
        _local(root, name)
    for digest in data['frozen'].values():
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
            raise ValueError('invalid evidence digest')
    return data


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify(root: Path, original: Path | None = None) -> int:
    """Check immutable inputs, mutable notes and citations before backup rotation."""
    root = root.resolve()
    data = load(root)
    if original is not None and data != load(original):
        raise ValueError('backup evidence manifest missing or changed')
    if data is None:
        return 0
    names = set(data['required']).union(data['frozen'])
    for name in sorted(names):
        p = _local(root, name)
        if not p.is_file():
            raise ValueError('missing evidence: ' + name)
        expected = data['frozen'].get(name)
        if expected is None and original is not None:
            expected = digest(_local(original.resolve(), name))
        if expected and digest(p) != expected:
            raise ValueError('evidence digest mismatch: ' + name)
    for note, refs in data['links'].items():
        if note not in names or not isinstance(refs, list) or not refs:
            raise ValueError('invalid citation list')
        path = _local(root, note)
        text = path.read_text(encoding='utf-8')
        found = {os.path.normpath(os.path.join(path.parent, unquote(url.split('#')[0])))
                 for url in re.findall(r'\]\(([^)]+)\)', text) if not re.match(r'\w+:', url)}
        found.update(str(root / item) for item in re.findall(r'^source: (raw/[^\n]+)$', text, re.M))
        for ref in refs:
            if not isinstance(ref, str) or ref not in names or str(root / ref) not in found:
                raise ValueError('missing citation in ' + note)
    return len(names)
