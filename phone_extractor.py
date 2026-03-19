import re
import pandas as pd
import numpy as np

# GCC country definitions: code, local prefix (0X),
# normalization rules, and validation patterns
GCC_COUNTRIES = {
    'UAE': {
        'code': '971',
        'local_mobile_prefix': '05',
        'patterns': [
            r'^\+9715\d{8}$',        # Mobile: +971 5X XXXXXXX
            r'^\+971[2-9]\d{7}$',    # Landline: +971 2/3/4/6/7/8/9 XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_gulf_local(s, '971', '0', 9),
    },
    'Saudi Arabia': {
        'code': '966',
        'local_mobile_prefix': '05',
        'patterns': [
            r'^\+9665\d{8}$',        # Mobile: +966 5X XXXXXXX
            r'^\+966[1-49]\d{7}$',   # Landline: +966 1X/2X/3X/4X XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_gulf_local(s, '966', '0', 9),
    },
    'Qatar': {
        'code': '974',
        'local_mobile_prefix': None,
        'patterns': [
            r'^\+974[3-79]\d{7}$',   # Mobile: +974 3/5/6/7/9 XXXXXXX
            r'^\+9744\d{7}$',        # Landline: +974 4X XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_flat_local(s, '974', 8),
    },
    'Bahrain': {
        'code': '973',
        'local_mobile_prefix': None,
        'patterns': [
            r'^\+973[136]\d{7}$',    # Mobile: +973 3/6 XXXXXXX, also 1 for some
            r'^\+973[17]\d{7}$',     # Landline: +973 1/7 XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_flat_local(s, '973', 8),
    },
    'Kuwait': {
        'code': '965',
        'local_mobile_prefix': None,
        'patterns': [
            r'^\+965[569]\d{7}$',    # Mobile: +965 5/6/9 XXXXXXX
            r'^\+9652\d{7}$',        # Landline: +965 2X XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_flat_local(s, '965', 8),
    },
    'Oman': {
        'code': '968',
        'local_mobile_prefix': None,
        'patterns': [
            r'^\+968[79]\d{7}$',     # Mobile: +968 7/9 XXXXXXX
            r'^\+9682\d{7}$',        # Landline: +968 2X XXXXXXX
        ],
        'normalize_local': lambda s: _normalize_flat_local(s, '968', 8),
    },
}

# Combined pattern to detect any GCC country code at start
_ALL_CODES = '|'.join(c['code'] for c in GCC_COUNTRIES.values())
_GCC_CODE_RE = re.compile(r'^\+?(' + _ALL_CODES + r')\d')


def _normalize_gulf_local(s, country_code, local_zero, expected_local_len):
    """For countries where local numbers start with 0 (UAE, Saudi)."""
    # 05XXXXXXXX → +country_code + 5XXXXXXXX
    if re.match(r'^0\d{' + str(expected_local_len - 1) + r'}$', s):
        return '+' + country_code + s[1:]
    # 5XXXXXXXX (no leading 0) → +country_code + 5XXXXXXXX
    if re.match(r'^[1-9]\d{' + str(expected_local_len - 2) + r'}$', s):
        return '+' + country_code + s
    return s


def _normalize_flat_local(s, country_code, digits):
    """For countries with flat 8-digit numbers (Qatar, Bahrain, Kuwait, Oman)."""
    if re.match(r'^\d{' + str(digits) + r'}$', s):
        return '+' + country_code + s
    return s


def convert_scientific_notation(value):
    try:
        if isinstance(value, float) or re.match(r'^\d+(\.\d+)?[eE][+-]?\d+$', str(value)):
            return str(int(float(value)))
    except Exception:
        pass
    return str(value)


def split_ranges(segment):
    """Expand abbreviated number ranges like 971/50/51."""
    base, *ranges = segment.split('/')
    nums = []
    if not ranges:
        return [segment]
    m = re.match(r'(.*?)(\d{1,2})$', base)
    if m:
        prefix = m.group(1)
        headnum = m.group(2)
        for r in ranges:
            r = r.strip(')')
            if len(r) == len(headnum):
                nums.append(prefix + r)
            else:
                nums.append(prefix + r.zfill(len(headnum)))
        nums.insert(0, base)
        return nums
    return [segment]


def _strip_country_code(s, country_code):
    """Remove country code prefix and return digits, or None if not matching."""
    s = re.sub(r'^\+?0*' + country_code, '', s)
    return s


def _detect_country(s):
    """Return country name if number matches a known GCC pattern, else None."""
    for country, info in GCC_COUNTRIES.items():
        for pat in info['patterns']:
            if re.match(pat, s):
                return country
    return None


def clean_and_extract(text, selected_countries=None):
    """
    Extract and normalize GCC phone numbers from a text value.
    selected_countries: list of country names to filter for, or None for all GCC.
    Returns list of (number, country) tuples.
    """
    numbers = []
    if pd.isna(text):
        return []
    if isinstance(text, (float, int)):
        text = convert_scientific_notation(text)
    text = str(text).strip(',"\' ')
    if not text or text.lower() in ('nan', 'none'):
        return []

    # ── Split on common separators ──────────────────────────────────────────
    for sep in [',', ' AND ', ' and ', '+', '|', '\n', ';']:
        parts = re.split(rf"\s*{re.escape(sep)}\s*", text)
        if len(parts) > 1:
            subparts = []
            for part in parts:
                if '/' in part:
                    for r in part.split('/'):
                        subparts.append(r)
                else:
                    subparts.append(part)
            text_parts = subparts
            break
    else:
        text_parts = [text]

    # ── Expand slash ranges ──────────────────────────────────────────────────
    final_parts = []
    for seg in text_parts:
        if re.search(r'\d/\d', seg):
            final_parts.extend(split_ranges(seg))
        elif '/' in seg:
            final_parts.extend(seg.split('/'))
        else:
            final_parts.append(seg)

    # ── Clean and validate each segment ─────────────────────────────────────
    for item in final_parts:
        s = item.strip(" \t\r\n,;:'\"()[]")
        s = str(s).replace('\t', ' ')
        s = re.sub(r'[()]', '', s)
        s = re.sub(r'ext.*$', '', s, flags=re.I)
        s = re.sub(r'fax.*$', '', s, flags=re.I)
        s = re.sub(r'[\sA-Za-z]+$', '', s)
        s = re.sub(r'[A-Za-np-wyzA-NP-WYZ]', '', s)  # keep digits, +, common separators
        s = s.replace('o', '0').replace('O', '0')

        # Handle swapped local-code patterns (e.g. "12345678-055")
        swap_match = re.match(r'(\d+)[-\s](0[4-9]\d{1,2})', s)
        if swap_match:
            main, code = swap_match.group(1), swap_match.group(2)
            s = code + main

        # Normalise separators inside number
        s = re.sub(r'[-\s]', '', s)
        s = re.sub(r'\|', '', s)

        # Normalise country-code prefix variants
        # 00971 / 00966 / 00973 / 00974 / 00965 / 00968 → +CODE
        for info in GCC_COUNTRIES.values():
            code = info['code']
            s = re.sub(r'^(00+' + code + r')', '+' + code, s)
            s = re.sub(r'^(?:\+)?' + code + r'(?:\+)?' + code, '+' + code, s)

        # Strip leading + from pure digit removal before re-adding
        if s.startswith('+'):
            s = '+' + re.sub(r'[^\d]', '', s[1:])
        else:
            s = re.sub(r'[^\d]', '', s)

        # ── Country-code already present ─────────────────────────────────────
        matched_country = None
        if s.startswith('+'):
            matched_country = _detect_country(s)
        else:
            # ── Try to infer country code ────────────────────────────────────
            # Check if digits start with a known country code
            for country, info in GCC_COUNTRIES.items():
                code = info['code']
                # e.g. "9715XXXXXXXX" without leading +
                candidate = '+' + s if re.match(r'^' + code + r'\d', s) else None
                if candidate:
                    mc = _detect_country(candidate)
                    if mc:
                        s = candidate
                        matched_country = mc
                        break

            if not matched_country:
                # Try country-specific local normalization
                countries_to_try = (
                    [GCC_COUNTRIES[c] for c in selected_countries]
                    if selected_countries else list(GCC_COUNTRIES.values())
                )
                for info in countries_to_try:
                    candidate = info['normalize_local'](s)
                    if candidate != s:
                        mc = _detect_country(candidate)
                        if mc:
                            s = candidate
                            matched_country = mc
                            break

        if not matched_country:
            continue

        # Filter by selected countries
        if selected_countries and matched_country not in selected_countries:
            continue

        numbers.append((s, matched_country))

    return numbers


def extract_gcc_phone_numbers(file_path, selected_countries=None):
    """
    Read all sheets from an Excel file and extract GCC phone numbers.
    selected_countries: list of country names, or None for all GCC.
    Returns a deduplicated, sorted DataFrame with columns [Phone Number, Country].
    """
    xls = pd.ExcelFile(file_path)
    seen = {}  # number → country
    for sheet in xls.sheet_names:
        df = pd.read_excel(xls, sheet, dtype=str)
        arr = df.values.flatten()
        for val in arr:
            results = clean_and_extract(val, selected_countries)
            for num, country in results:
                if num not in seen:
                    seen[num] = country

    if not seen:
        return pd.DataFrame(columns=['Phone Number', 'Country'])

    rows = sorted(seen.items(), key=lambda x: (x[1], x[0]))
    return pd.DataFrame(rows, columns=['Phone Number', 'Country'])
