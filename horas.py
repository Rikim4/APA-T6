"""
Autor: Ricard Mula Cañameras
Descripción: Función normalizaHoras() para detectar y normalizar expresiones
             horarias en castellano al formato estándar HH:MM.
"""

import re


# ---------------------------------------------------------------------------
# Expresión regular maestra (orden: más específico primero)
# \b asegura que no capturamos subcadenas de números más largos
# ---------------------------------------------------------------------------

RE_MASTER = re.compile(
    # 1) NNhMMm / NNh seguido de momento del día  →  "7h de la mañana"
    r'(?P<hm_momento>'
        r'\b\d{1,2}h(?:\d{1,2}m)?'
        r'\s+de\s+la\s+(?:mañana|tarde|noche|madrugada)\b'
    r')'
    r'|'
    # 2) Número (1-12) + fracción opcional + momento del día
    r'(?P<num_momento>'
        r'\b(?:1[0-2]|[1-9])\b'
        r'(?:\s+(?:y cuarto|y media|menos cuarto))?'
        r'\s+de\s+la\s+(?:mañana|tarde|noche|madrugada)\b'
    r')'
    r'|'
    # 3) Número (1-12) + fracción opcional + mediodía
    r'(?P<num_mediodia>'
        r'\b(?:1[0-2]|[1-9])\b'
        r'(?:\s+(?:y cuarto|y media|menos cuarto))?'
        r'\s+del?\s+mediodía\b'
    r')'
    r'|'
    # 4) Número (1-12) + fracción sin momento  →  "5 menos cuarto", "8 en punto"
    r'(?P<fraccion>'
        r'\b(?:1[0-2]|[1-9])\b'
        r'\s+(?:en punto|y cuarto|y media|menos cuarto)\b'
    r')'
    r'|'
    # 5) NNhMMm o NNh  (sin momento del día)
    r'(?P<hm>'
        r'\b\d{1,2}h(?:\d{1,2}m)?\b'
    r')'
    r'|'
    # 6) HH:MM
    r'(?P<colon>'
        r'\b\d{1,2}:\d{1,2}\b'
    r')',
    re.UNICODE
)


# ---------------------------------------------------------------------------
# Funciones auxiliares
# ---------------------------------------------------------------------------

def _hora_valida_momento(hora, momento):
    """Devuelve True si la hora (1-12) es compatible con el momento del día."""
    rangos = {
        'mañana':    lambda h: 4 <= h <= 12,
        'mediodía':  lambda h: h == 12 or 1 <= h <= 3,
        'tarde':     lambda h: 3 <= h <= 7,
        'noche':     lambda h: (8 <= h <= 12) or (1 <= h <= 4),
        'madrugada': lambda h: 1 <= h <= 6,
    }
    return rangos[momento](hora)


def _fraccion_a_minutos(fraccion):
    tabla = {'y cuarto': 15, 'y media': 30, 'menos cuarto': -15, 'en punto': 0}
    return tabla.get(fraccion, 0)


def _a_24h_momento(hora_12, momento):
    """Convierte hora de reloj 12h + momento → hora en 24h."""
    h = hora_12
    if momento == 'tarde':
        # 12 de la tarde = 12:00, resto suman 12
        if h != 12:
            h += 12
    elif momento == 'noche':
        # 12 de la noche = medianoche = 00:00; resto suman 12
        if h == 12:
            h = 0
        else:
            h += 12
    elif momento == 'mañana':
        # 12 de la mañana = 00:00
        if h == 12:
            h = 0
    elif momento == 'mediodía':
        if h != 12:
            h += 12
    elif momento == 'madrugada':
        if h == 12:
            h = 0
    return h


def _fmt(hh, mm):
    return f'{hh:02d}:{mm:02d}'


def _apply_fraccion(hh, fraccion):
    mm = _fraccion_a_minutos(fraccion) if fraccion else 0
    if mm < 0:
        hh -= 1
        mm += 60
    return hh, mm


# ---------------------------------------------------------------------------
# Función de sustitución
# ---------------------------------------------------------------------------

def _normaliza_match(m):
    texto = m.group(0)

    # 6) HH:MM
    if m.group('colon'):
        partes = texto.split(':')
        hh, mm_str = int(partes[0]), partes[1]
        mm = int(mm_str)
        if len(mm_str) != 2:
            return texto
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return _fmt(hh, mm)
        return texto

    # 5) NNhMMm / NNh
    if m.group('hm'):
        m2 = re.fullmatch(r'(\d{1,2})h(?:(\d{1,2})m)?', texto)
        hh = int(m2.group(1))
        mm = int(m2.group(2)) if m2.group(2) else 0
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return _fmt(hh, mm)
        return texto

    # 1) NNhMMm seguido de momento del día
    if m.group('hm_momento'):
        m2 = re.fullmatch(
            r'(\d{1,2})h(?:(\d{1,2})m)?\s+de\s+la\s+(mañana|tarde|noche|madrugada)',
            texto
        )
        hh_raw = int(m2.group(1))
        mm_raw = int(m2.group(2)) if m2.group(2) else 0
        momento = m2.group(3)
        if not (1 <= hh_raw <= 12):
            return texto
        if not _hora_valida_momento(hh_raw, momento):
            return texto
        if not (0 <= mm_raw <= 59):
            return texto
        hh = _a_24h_momento(hh_raw, momento)
        return _fmt(hh, mm_raw)

    # 2) Número + fracción opcional + momento del día
    if m.group('num_momento'):
        m2 = re.fullmatch(
            r'(1[0-2]|[1-9])'
            r'(?:\s+(y cuarto|y media|menos cuarto))?'
            r'\s+de\s+la\s+(mañana|tarde|noche|madrugada)',
            texto
        )
        hora = int(m2.group(1))
        fraccion = m2.group(2)
        momento = m2.group(3)
        if not _hora_valida_momento(hora, momento):
            return texto
        hh = _a_24h_momento(hora, momento)
        hh, mm = _apply_fraccion(hh, fraccion)
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return _fmt(hh, mm)
        return texto

    # 3) Número + fracción opcional + mediodía
    if m.group('num_mediodia'):
        m2 = re.fullmatch(
            r'(1[0-2]|[1-9])'
            r'(?:\s+(y cuarto|y media|menos cuarto))?'
            r'\s+del?\s+mediodía',
            texto
        )
        hora = int(m2.group(1))
        fraccion = m2.group(2)
        if not _hora_valida_momento(hora, 'mediodía'):
            return texto
        hh = _a_24h_momento(hora, 'mediodía')
        hh, mm = _apply_fraccion(hh, fraccion)
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return _fmt(hh, mm)
        return texto

    # 4) Número + fracción sin momento del día (reloj 12h → 00:00–11:59)
    if m.group('fraccion'):
        m2 = re.fullmatch(
            r'(1[0-2]|[1-9])\s+(en punto|y cuarto|y media|menos cuarto)',
            texto
        )
        hora = int(m2.group(1))
        fraccion = m2.group(2)
        hh = hora % 12
        hh, mm = _apply_fraccion(hh, fraccion)
        if 0 <= hh <= 11 and 0 <= mm <= 59:
            return _fmt(hh, mm)
        return texto

    return texto


# ---------------------------------------------------------------------------
# Función pública
# ---------------------------------------------------------------------------

def normalizaHoras(ficText, ficNorm):
    """
    Lee el fichero de texto ficText, detecta expresiones horarias en castellano
    y escribe ficNorm con éstas normalizadas al formato HH:MM (dos dígitos cada
    campo). Las expresiones incorrectas o ambiguas se dejan tal cual.
    """
    with open(ficText, encoding='utf-8') as fin, \
         open(ficNorm, 'w', encoding='utf-8') as fout:
        for linea in fin:
            nueva = RE_MASTER.sub(_normaliza_match, linea)
            fout.write(nueva)


if __name__ == '__main__':
    normalizaHoras('horas.txt', 'horas_norm.txt')
    with open('horas_norm.txt', encoding='utf-8') as f:
        print(f.read())
