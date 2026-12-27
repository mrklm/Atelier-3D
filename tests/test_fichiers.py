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


if __name__ == '__main__': unittest.main()
