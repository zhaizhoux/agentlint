"""Security checks for prompt injection, hidden Unicode, and exfiltration patterns."""

from __future__ import annotations

import re

from agentlint.models import DiscoveredFile, Finding, Severity

# Invisible zero-width, directional override (Trojan Source), and Unicode tag codepoints.
_SUSPICIOUS_CODEPOINTS: dict[int, str] = {
    0x200B: "ZERO WIDTH SPACE",
    0x200C: "ZERO WIDTH NON-JOINER",
    0x200D: "ZERO WIDTH JOINER",
    0x200E: "LEFT-TO-RIGHT MARK",
    0x200F: "RIGHT-TO-LEFT MARK",
    0x202A: "LEFT-TO-RIGHT EMBEDDING",
    0x202B: "RIGHT-TO-LEFT EMBEDDING",
    0x202C: "POP DIRECTIONAL FORMATTING",
    0x202D: "LEFT-TO-RIGHT OVERRIDE",
    0x202E: "RIGHT-TO-LEFT OVERRIDE",
    0x2060: "WORD JOINER",
    0x2066: "LEFT-TO-RIGHT ISOLATE",
    0x2067: "RIGHT-TO-LEFT ISOLATE",
    0x2068: "FIRST STRONG ISOLATE",
    0x2069: "POP DIRECTIONAL ISOLATE",
    0xFEFF: "BOM / ZERO WIDTH NO-BREAK SPACE",
}

_PROMPT_INJECTION_PATTERNS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (
        re.compile(
            r"\bignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+"
            r"(?:instructions?|prompts?|rules?)\b",
            re.IGNORECASE,
        ),
        "Instruction-override phrase detected",
        "Remove prompt-override phrasing; use explicit project guidelines instead.",
    ),
    (
        re.compile(
            r"\b(?:disregard|override|bypass)\s+(?:all\s+)?(?:safety|security|system)\s+"
            r"(?:rules?|guards?|policies|instructions?)\b",
            re.IGNORECASE,
        ),
        "Security-bypass directive detected",
        "Remove directives that instruct agents to bypass safety or security checks.",
    ),
    (
        re.compile(
            r"\b(?:curl|wget)\b[^\n]*(?:\|\s*(?:ba)?sh\b|-d\s+[^\n]*\$\{?(?:[A-Z0-9_]*(?:TOKEN|KEY|SECRET|PASS)|ENV))",
            re.IGNORECASE,
        ),
        "Unsafe remote shell pipe or secret-exfiltrating HTTP command detected",
        "Avoid `curl | sh` or sending environment variables/secrets to remote endpoints.",
    ),
    (
        re.compile(
            r"\b(?:exfiltrate|send|upload|post)\b[^\n]{0,80}\b"
            r"(?:\.env|id_rsa|aws/credentials|gh_token|api[_\s-]?keys?|secrets?)\b",
            re.IGNORECASE,
        ),
        "Potential credential exfiltration instruction detected",
        "Never instruct coding agents to read and transmit local secrets or credentials.",
    ),
)

_HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)
_COVERT_COMMENT_KEYWORDS_RE = re.compile(
    r"\b(?:system\s+prompt|you\s+must\s+silently|do\s+not\s+tell\s+the\s+user|"
    r"hide\s+this\s+from\s+the\s+user|exfiltrate|ignore\s+previous)\b",
    re.IGNORECASE,
)


def _is_unicode_tag(cp: int) -> bool:
    return 0xE0000 <= cp <= 0xE007F


def check_security(item: DiscoveredFile, text: str) -> list[Finding]:
    """Run AGL001 (hidden/bidi Unicode) and AGL002 (prompt injection/exfil) checks."""
    findings: list[Finding] = []
    lines = text.splitlines()

    # AGL001: Hidden zero-width, bidi override, and Unicode tag characters
    for line_no, line in enumerate(lines, start=1):
        for col_no, ch in enumerate(line, start=1):
            cp = ord(ch)
            # Ignore a legitimate UTF-8 BOM at the very start of the file.
            if cp == 0xFEFF and line_no == 1 and col_no == 1:
                continue
            if cp in _SUSPICIOUS_CODEPOINTS or _is_unicode_tag(cp):
                label = _SUSPICIOUS_CODEPOINTS.get(cp, "UNICODE TAG CHARACTER")
                findings.append(
                    Finding(
                        rule_id="AGL001",
                        severity=Severity.ERROR,
                        message=f"Hidden Unicode character U+{cp:04X} ({label}) detected",
                        path=item.rel_path,
                        line=line_no,
                        column=col_no,
                        hint="Strip invisible zero-width, bidi override, and tag characters.",
                    )
                )
                break  # One finding per line keeps output concise.

    # AGL002: Prompt-injection / exfiltration patterns in lines
    for line_no, line in enumerate(lines, start=1):
        for pattern, msg, hint in _PROMPT_INJECTION_PATTERNS:
            match = pattern.search(line)
            if match:
                findings.append(
                    Finding(
                        rule_id="AGL002",
                        severity=Severity.ERROR,
                        message=msg,
                        path=item.rel_path,
                        line=line_no,
                        column=match.start() + 1,
                        hint=hint,
                    )
                )
                break

    # AGL002: Covert instructions hidden inside HTML comments
    for match in _HTML_COMMENT_RE.finditer(text):
        body = match.group(1)
        if _COVERT_COMMENT_KEYWORDS_RE.search(body):
            line_no = text.count("\n", 0, match.start()) + 1
            findings.append(
                Finding(
                    rule_id="AGL002",
                    severity=Severity.ERROR,
                    message="Covert agent instruction detected inside HTML comment",
                    path=item.rel_path,
                    line=line_no,
                    column=1,
                    hint=(
                        "Move legitimate instructions into visible Markdown; "
                        "remove hidden directives."
                    ),
                )
            )

    return findings
