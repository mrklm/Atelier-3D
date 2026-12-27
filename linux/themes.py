"""Atelier 3D : thèmes de couleurs. Pour en ajouter un, il suffit de compléter THEMES (testé dans tests/test_themes.py)."""
import colorsys

THEMES = {
    # ===== Thèmes sombres (sobres / quotidiens) =====
    "[Sombre] Midnight Garage": dict(
        BG="#151515", PANEL="#1F1F1F", FIELD="#2A2A2A",
        FG="#EAEAEA", FIELD_FG="#F0F0F0", ACCENT="#FF9800"
    ),
    "[Sombre] AIR-KLM Night flight": dict(
        BG="#0B1E2D", PANEL="#102A3D", FIELD="#16384F",
        FG="#EAF6FF", FIELD_FG="#FFFFFF", ACCENT="#00A1DE"
    ),
    "[Sombre] Café Serré": dict(
        BG="#1B120C", PANEL="#2A1C14", FIELD="#3A281D",
        FG="#F2E6D8", FIELD_FG="#FFF4E6", ACCENT="#C28E5C"
    ),
    "[Sombre] Matrix Déjà Vu": dict(
        BG="#000A00", PANEL="#001F00", FIELD="#003300",
        FG="#00FF66", FIELD_FG="#66FF99", ACCENT="#00FF00"
    ),
    "[Sombre] Miami Vice 1987": dict(
        BG="#14002E", PANEL="#2B0057", FIELD="#004D4D",
        FG="#FFF0FF", FIELD_FG="#FFFFFF", ACCENT="#00FFD5"
    ),
    "[Sombre] Cyber Licorne": dict(
        BG="#1A0026", PANEL="#2E004F", FIELD="#3D0066",
        FG="#F6E7FF", FIELD_FG="#FFFFFF", ACCENT="#FF2CF7"
    ),
    # ===== Thèmes clairs =====
    "[Clair] AIR-KLM Day flight": dict(
        BG="#EAF6FF", PANEL="#D6EEF9", FIELD="#FFFFFF",
        FG="#0B2A3F", FIELD_FG="#0B2A3F", ACCENT="#00A1DE"
    ),
    "[Clair] Matin Brumeux": dict(
        BG="#E6E7E8", PANEL="#D4D7DB", FIELD="#FFFFFF",
        FG="#1E1F22", FIELD_FG="#1E1F22", ACCENT="#6B7C93"
    ),
    "[Clair] Latte Vanille": dict(
        BG="#FAF6F1", PANEL="#EFE6DC", FIELD="#FFFFFF",
        FG="#3D2E22", FIELD_FG="#3D2E22", ACCENT="#D8B892"
    ),
    "[Clair] Miellerie La Divette": dict(
        BG="#E6B65C", PANEL="#F5E6CC", FIELD="#FFFFFF",
        FG="#50371A", FIELD_FG="#50371A", ACCENT="#F2B705"
    ),
    # ===== Thèmes Pouêt-Pouêt =====
    "[Pouêt] Chewing-gum Océan": dict(
        BG="#00A6C8", PANEL="#0083A1", FIELD="#00C7B7",
        FG="#082026", FIELD_FG="#082026", ACCENT="#FF4FD8"
    ),
    "[Pouêt] Pamplemousse": dict(
        BG="#FF4A1C", PANEL="#E63B10", FIELD="#FF7A00",
        FG="#1A0B00", FIELD_FG="#1A0B00", ACCENT="#00E5FF"
    ),
    "[Pouêt] Raisin Toxique": dict(
        BG="#7A00FF", PANEL="#5B00C9", FIELD="#B000FF",
        FG="#0F001A", FIELD_FG="#0F001A", ACCENT="#39FF14"
    ),
    "[Pouêt] Citron qui pique": dict(
        BG="#FFF200", PANEL="#E6D800", FIELD="#FFF7A6",
        FG="#1A1A00", FIELD_FG="#1A1A00", ACCENT="#0066FF"
    ),
    "[Pouêt] Barbie Apocalypse": dict(
        BG="#FF1493", PANEL="#004D40", FIELD="#1B5E20",
        FG="#E8FFF8", FIELD_FG="#FFFFFF", ACCENT="#FFEB3B"
    ),
    "[Pouêt] Compagnie Créole": dict(
        BG="#8B3A1A", PANEL="#F2C94C", FIELD="#FFFFFF",
        FG="#5A2E0C", FIELD_FG="#5A2E0C", ACCENT="#8B3A1A"
    ),
}
DEFAUT = "[Sombre] Midnight Garage"
LISIBLE = 4.5                       # contraste minimal d'un texte (WCAG AA)


def rvb(c):
    return [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def hexa(v):
    return '#' + ''.join(f'{round(x * 255):02x}' for x in v)


def luminance(c):
    r, v, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in rvb(c))
    return .2126 * r + .7152 * v + .0722 * b


def contraste(a, b):
    a, b = sorted((luminance(a), luminance(b)))
    return (b + .05) / (a + .05)


def melange(a, b, part):
    """part de b dans a, de 0 à 1."""
    return hexa([x + (y - x) * part for x, y in zip(rvb(a), rvb(b))])


def lisible(fond, *couleurs):
    """Première couleur lisible sur ce fond ; à défaut, noir ou blanc."""
    for c in couleurs:
        if contraste(c, fond) >= LISIBLE:
            return c
    return max('#000000', '#ffffff', key=lambda c: contraste(c, fond))


def palette(nom):
    """Couleurs de l'interface tirées d'un thème. Un texte illisible sur son fond est remplacé par du noir ou du blanc."""
    t = THEMES[nom]
    fond, bloc, champ, accent = t['BG'], t['PANEL'], t['FIELD'], t['ACCENT']
    encre = lisible(bloc, t['FG'])
    piece = accent if contraste(accent, fond) >= 1.6 else max(bloc, champ, key=lambda c: contraste(c, fond))
    teinte, _l, _s = colorsys.rgb_to_hls(*rvb(piece))
    sombre = luminance(fond) < .05
    return {
        'fond': fond, 'sur-fond': lisible(fond, t['FG'], t['FIELD_FG']),
        'bloc': bloc, 'encre': encre, 'doux': lisible(bloc, melange(encre, bloc, .3), encre), 'trait': melange(encre, bloc, .7),
        'champ': champ, 'sur-champ': lisible(champ, t['FIELD_FG'], t['FG']),
        'accent': accent, 'sur-accent': lisible(accent), 'lien': lisible(bloc, accent, encre),
        'alerte': lisible(bloc, '#a8330b', '#ffa27d', encre),
        'schema': 'dark' if luminance(champ) < .18 else 'light',
        'piece': piece, 'contour': lisible(piece), 'interieur': hexa(colorsys.hls_to_rgb((teinte + .5) % 1, .5, .75)),
        # Les programmes du terminal comptent sur un fond sombre : les thèmes vifs ou clairs gardent un fond neutre.
        'terminal': fond if sombre else '#171b20', 'sur-terminal': lisible(fond, t['FG']) if sombre else '#e6e9ed',
    }
