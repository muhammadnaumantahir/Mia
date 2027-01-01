import re


def redact(text):
    text = re.sub(
        r"(?is)-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|$)",
        "[private key]",
        text,
    )
    text = re.sub(
        r"(?im)\b(?:authorization|password|passwd|api[_ -]?key|access[_ -]?token|"
        r"secret|cookie|bearer)\b[\x22' :=]+[^\r\n]+",
        "[redacted]",
        text,
    )
    return re.sub(r"\b(?:sk-|gh[pousr]_|github_pat_|AIza|eyJ)[\w.\-]{12,}", "[redacted]", text)
