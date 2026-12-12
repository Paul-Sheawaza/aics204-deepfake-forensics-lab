#!/usr/bin/env python3
"""Turn a `script` terminal log into readable text: strips ANSI/OSC escape
sequences, carriage returns and backspace edits. Raw logs are never modified."""
import re, sys
from pathlib import Path

ANSI = re.compile(r'\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~]|[@-Z\\-_])')

def clean(text: str) -> str:
    text = ANSI.sub('', text)
    text = text.replace('\r\n', '\n').replace('\r', '')
    while '\x08' in text:
        new = re.sub(r'[^\x08\n]\x08', '', text)
        if new == text:
            new = text.replace('\x08', '')
        text = new
    return ''.join(ch for ch in text if ch in '\n\t' or ' ' <= ch <= '~')

if __name__ == '__main__':
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.write_text(clean(src.read_text(errors='ignore')))
    print(f'{src.name} -> {dst} ({dst.stat().st_size} bytes)')
