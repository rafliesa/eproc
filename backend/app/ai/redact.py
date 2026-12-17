"""Remove secrets and personal identifiers before text can leave the application."""

import re

PATTERNS = [
    (
        re.compile(r"-----BEGIN [^-]+-----.*?(?:-----END [^-]+-----|\Z)", re.S),
        "[rahasia]",
    ),
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*"), "[rahasia]"),
    (re.compile(r"\b(?:bearer|basic)\s+[\w.+/=~-]{8,}", re.I), "[rahasia]"),
    (
        re.compile(
            r"\b((?:[\w-]*(?:token|secret|password|passwd|api[_-]?key|session|cookie)"
            r"[\w-]*|kata sandi|sandi|sid|otp|pin))(\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;&<>]+)",
            re.I,
        ),
        r"\1\2[rahasia]",
    ),
    (re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp])[-_][\w-]{8,}"), "[rahasia]"),
    (re.compile(r"\bhttps?://[^\s\"'<>]+", re.I), "[tautan]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"\b\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}\b"), "[nomor identitas]"),
    (re.compile(r"\b\d{13,20}\b"), "[nomor identitas]"),
    (re.compile(r"(?<!\w)(?:\+62|62|0)[\s-]?8\d[\d\s-]{6,12}\d\b"), "[telepon]"),
    (
        re.compile(r"\b(?=[\w+/-]*\d)(?=[\w+/-]*[A-Za-z])[\w+/-]{32,}={0,2}"),
        "[rahasia]",
    ),
]


def redact(text: str) -> str:
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text
