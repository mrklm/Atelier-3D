"""Atelier 3D : fichiers et réglages, sans interface (testé dans tests/test_fichiers.py)."""
import copy
import filecmp
import json
import os
import shutil
from pathlib import Path

import themes

IGNORES = {'node_modules', '__pycache__', 'venv'}
MAXIMUM = 3000                      # fichiers STL listés au plus
TAILLE_MAX = 300 * 1024 * 1024      # octets
PLACES = ('gauche', 'droite', 'haut', 'bas')
DEFAUTS = {
    'dossier': None, 'plateau': [220, 220, 280], 'densite': 1.24,
    'panneaux': {'arbre': {'visible': True, 'place': 'gauche'}, 'terminal': {'visible': True, 'place': 'bas'}, 'agent': {'visible': False, 'place': 'droite'}},
    'outils': {'vues': True, 'coupe': True, 'mesure': True},        # boutons au-dessus de la pièce
    'theme': themes.DEFAUT, 'theme_aleatoire': False,
    'assemblage': False,        # cases à cocher dans la liste
}


class Refus(Exception):
    """Message destiné à l'utilisateur."""


def est_stl(chemin):
    return Path(chemin).suffix.lower() == '.stl'


def fiche(chemin, racine=None):
    s = os.stat(chemin)
    nom = str(Path(chemin).relative_to(racine)) if racine else str(chemin)
    return {'chemin': nom, 'taille': s.st_size, 'modif': s.st_mtime_ns // 1_000_000}


def lister(racine):
    """Tous les STL du dossier et de ses sous-dossiers, sans suivre les liens ni les dossiers cachés."""
    resultat = []
    for dossier, sous, noms in os.walk(racine):
        sous[:] = sorted(d for d in sous if not d.startswith('.') and d not in IGNORES)
        for n in sorted(noms):
            if est_stl(n) and not n.startswith('.'):
                try:
                    resultat.append(fiche(os.path.join(dossier, n), racine))
                except OSError:
                    continue        # supprimé entre-temps
                if len(resultat) >= MAXIMUM:
                    return resultat
    return resultat


def chemin_sur(racine, chemin, autorises=()):
    """Chemin réel d'un STL du dossier ouvert, ou d'un fichier choisi par l'utilisateur. Refuse tout le reste."""
    if not isinstance(chemin, str) or not est_stl(chemin):
        raise Refus('Seuls les fichiers STL peuvent être ouverts.')
    if chemin in autorises:
        reel = Path(chemin).resolve()
    else:
        if not racine:
            raise Refus('Aucun dossier n’est ouvert.')
        base = Path(racine).resolve()
        reel = (base / chemin).resolve()
        if not reel.is_relative_to(base):
            raise Refus('Ce fichier est en dehors du dossier ouvert.')
    if not reel.is_file():
        raise Refus('Ce fichier n’existe plus.')
    if reel.stat().st_size > TAILLE_MAX:
        raise Refus('Ce fichier est trop volumineux (300 Mo au maximum).')
    return reel


def exporter(sources, destination):
    """Copie des (fichier, nom relatif) dans un dossier, sans jamais écraser. Renvoie (copiés, déjà présents)."""
    copies = presents = 0
    for source, relatif in sources:
        voulu = cible = Path(destination) / relatif
        n = 1
        while cible.exists() and not (cible.is_file() and filecmp.cmp(source, cible, shallow=False)):
            n += 1
            cible = voulu.with_name(f'{voulu.stem} ({n}){voulu.suffix}')
        if cible.exists():
            presents += 1
            continue
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, cible)
        copies += 1
    return copies, presents


def valider(reglages):
    """Garde les valeurs correctes, remplace les autres par les valeurs d'origine."""
    r = copy.deepcopy(DEFAUTS)
    if not isinstance(reglages, dict):
        return r
    nombre = lambda v, a, b: isinstance(v, (int, float)) and not isinstance(v, bool) and a <= v <= b
    if isinstance(reglages.get('dossier'), str) and os.path.isdir(reglages['dossier']):
        r['dossier'] = reglages['dossier']
    p = reglages.get('plateau')
    if isinstance(p, list) and len(p) == 3 and all(nombre(v, 20, 2000) for v in p):
        r['plateau'] = p
    if nombre(reglages.get('densite'), 0.1, 20):
        r['densite'] = reglages['densite']
    objet = lambda v: v if isinstance(v, dict) else {}
    panneaux = objet(reglages.get('panneaux'))
    if 'panneaux' not in reglages:      # réglages de la version 0.1.0
        panneaux = {'terminal': {'visible': reglages.get('terminal'), 'place': reglages.get('position')}}
    for nom, panneau in r['panneaux'].items():
        voulu = objet(panneaux.get(nom))
        if isinstance(voulu.get('visible'), bool):
            panneau['visible'] = voulu['visible']
        if voulu.get('place') in PLACES:
            panneau['place'] = voulu['place']
    for nom in r['outils']:
        if isinstance(objet(reglages.get('outils')).get(nom), bool):
            r['outils'][nom] = reglages['outils'][nom]
    if isinstance(reglages.get('theme'), str) and reglages['theme'] in themes.THEMES:
        r['theme'] = reglages['theme']
    for nom in ('theme_aleatoire', 'assemblage'):
        if isinstance(reglages.get(nom), bool):
            r[nom] = reglages[nom]
    return r


def lire_reglages(fichier):
    try:
        return valider(json.loads(Path(fichier).read_text()))
    except (OSError, ValueError):
        return copy.deepcopy(DEFAUTS)


def ecrire_reglages(fichier, reglages):
    fichier = Path(fichier)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    tmp = fichier.with_suffix('.tmp')
    tmp.write_text(json.dumps(reglages, ensure_ascii=False, indent=1) + '\n')
    tmp.replace(fichier)
