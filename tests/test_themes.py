import re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'linux'))
import themes as t


class Themes(unittest.TestCase):
    def test_textes_lisibles(self):
        for nom in t.THEMES:
            p = t.palette(nom)
            for texte, fond in (('sur-fond', 'fond'), ('encre', 'bloc'), ('doux', 'bloc'), ('lien', 'bloc'), ('alerte', 'bloc'), ('sur-champ', 'champ'), ('sur-accent', 'accent'), ('sur-terminal', 'terminal')):
                self.assertGreaterEqual(t.contraste(p[texte], p[fond]), 4.5, (nom, texte))
            self.assertGreaterEqual(t.contraste(p['piece'], p['fond']), 1.5, nom)
            for cle, v in p.items():
                if cle != 'schema': self.assertRegex(v, re.compile('^#[0-9a-f]{6}$', re.I), (nom, cle))

    def test_defaut(self): self.assertIn(t.DEFAUT, t.THEMES)


if __name__ == '__main__': unittest.main()
