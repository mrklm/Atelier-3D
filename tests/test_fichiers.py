import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'linux'))
import fichiers as f


class Fichiers(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name) / 'pieces'; self.d.mkdir()
        for n in ('a.stl', 'sous/B.STL', '.cache/c.stl', 'node_modules/d.stl', 'e.txt', '.f.stl'):
            (self.d / n).parent.mkdir(exist_ok=True); (self.d / n).write_text('x')
        (self.d.parent / 'secret.stl').write_text('x')

    def tearDown(self): self.t.cleanup()

    def test_liste(self):
        self.assertEqual([x['chemin'] for x in f.lister(self.d)], ['a.stl', 'sous/B.STL'])

    def test_chemins_refuses(self):
        os.symlink(self.d.parent / 'secret.stl', self.d / 'lien.stl')
        for c in ('../secret.stl', 'lien.stl', str(self.d.parent / 'secret.stl'), 'e.txt', '/etc/passwd', 'absent.stl', None, ''):
            with self.assertRaises(f.Refus, msg=c): f.chemin_sur(self.d, c)
        with self.assertRaises(f.Refus): f.chemin_sur(None, 'a.stl')

    def test_chemins_acceptes(self):
        self.assertEqual(f.chemin_sur(self.d, 'sous/B.STL').name, 'B.STL')
        s = str(self.d.parent / 'secret.stl')
        self.assertEqual(f.chemin_sur(self.d, s, {s}).name, 'secret.stl')

    def test_reglages(self):
        r = Path(self.t.name) / 'x' / 'r.json'
        self.assertEqual(f.lire_reglages(r), f.DEFAUTS)
        f.ecrire_reglages(r, {**f.DEFAUTS, 'dossier': str(self.d), 'densite': 1.27})
        self.assertEqual((f.lire_reglages(r)['dossier'], f.lire_reglages(r)['densite']), (str(self.d), 1.27))
        r.write_text('{abîmé'); self.assertEqual(f.lire_reglages(r), f.DEFAUTS)
        self.assertEqual(f.valider({'plateau': [1, 2], 'densite': True, 'position': 'x', 'terminal': 1, 'dossier': '/absent'}), f.DEFAUTS)


    def test_panneaux_et_themes(self):
        v = f.valider({'terminal': False, 'position': 'droite'})        # version 0.1.0
        self.assertEqual(v['panneaux'], {**f.DEFAUTS['panneaux'], 'terminal': {'visible': False, 'place': 'droite'}})
        self.assertEqual(f.valider(v), v)
        v = f.valider({'panneaux': {'arbre': {'visible': False, 'place': 'haut'}, 'agent': {'place': 'dehors'}, 'terminal': 3}, 'outils': {'coupe': False, 'vues': 1}, 'theme': '[Pouêt] Pamplemousse', 'theme_aleatoire': True, 'assemblage': True})
        self.assertIs(v['assemblage'], True)
        self.assertEqual(v['panneaux'], {**f.DEFAUTS['panneaux'], 'arbre': {'visible': False, 'place': 'haut'}})
        self.assertEqual((v['outils'], v['theme'], v['theme_aleatoire']), ({'vues': True, 'coupe': False, 'mesure': True}, '[Pouêt] Pamplemousse', True))
        self.assertEqual(f.valider({'panneaux': None, 'outils': [], 'theme': []}), f.DEFAUTS)

    def test_exporter(self):
        sources, sortie = [(self.d / 'a.stl', 'a.stl'), (self.d / 'sous/B.STL', 'sous/B.STL')], self.d.parent / 'sortie'
        sortie.mkdir(); self.assertEqual(f.exporter(sources, sortie), (2, 0)); self.assertEqual(f.exporter(sources, sortie), (0, 2))
        (self.d / 'a.stl').write_text('nouveau'); self.assertEqual(f.exporter(sources, sortie), (1, 1))
        self.assertEqual(((sortie / 'a.stl').read_text(), (sortie / 'a (2).stl').read_text()), ('x', 'nouveau'))


if __name__ == '__main__': unittest.main()
