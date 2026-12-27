#!/usr/bin/python3
"""Atelier 3D : fenêtre Linux (GTK 3). La vue est une page web (dist/), le terminal est celui de GNOME (VTE).

La page n'accède à aucun fichier : elle demande tout ici, par le canal « atelier » (JSON) et l'adresse atelier://.
"""
import json
import mimetypes
import os
import random
import shlex
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('WebKit2', '4.1')
gi.require_version('Vte', '2.91')
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte, WebKit2  # noqa: E402

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import fichiers  # noqa: E402
import themes  # noqa: E402

PAGE = next((d for d in (ICI / 'dist', ICI.parent / 'dist') if d.is_dir()), ICI / 'dist')
REGLAGES = Path(GLib.get_user_config_dir()) / 'atelier-3d' / 'reglages.json'
ACCUEIL = 'atelier://app/index.html'
LIENS = ('https://www.april.org/', 'https://github.com/mrklm/Atelier-3D')     # ouverts dans le navigateur
PALETTE = ('#2b323a', '#f2777a', '#8fcf7f', '#f0c674', '#7cb7f0', '#cf9be6', '#6fd0d6', '#d5dae0',
           '#7b8794', '#ff9a9c', '#a9e39a', '#ffdb8f', '#9fcbf7', '#e0b8f2', '#92e3e8', '#ffffff')


def couleur(c):
    r = Gdk.RGBA()
    r.parse(c)
    return r


class Console(Gtk.ScrolledWindow):
    """Un terminal. Le shell démarre au premier affichage ; `commande` y est lancée d'abord (l'agent)."""

    def __init__(self, dossier, commande=None):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.dossier, self.commande = dossier, commande
        self.pid, self.lance, self.attente = None, False, ''
        self.vte = Vte.Terminal(scrollback_lines=10000, allow_hyperlink=False)
        self.vte.set_font(Pango.FontDescription('Monospace 11'))
        self.vte.connect('key-press-event', self.touche)
        self.vte.connect('child-exited', lambda *_a: self.demarrer())
        self.vte.show()
        self.add(self.vte)

    def colorer(self, p):
        self.vte.set_colors(couleur(p['sur-terminal']), couleur(p['terminal']), [couleur(c) for c in PALETTE])

    def demarrer(self):
        self.lance = True
        perso = str(Path.home() / '.local/bin')
        chemin = os.environ.get('PATH', '/usr/bin:/bin')
        env = [f'{k}={v}' for k, v in os.environ.items() if k != 'PATH']
        env.append('PATH=' + (chemin if perso in chemin.split(':') else perso + ':' + chemin))
        self.pid = None
        self.vte.spawn_async(Vte.PtyFlags.DEFAULT, self.dossier() or str(Path.home()),
                             [os.environ.get('SHELL') or '/bin/bash'], env, GLib.SpawnFlags.DEFAULT, None, None, -1, None, self.demarre)

    def demarre(self, _t, pid, erreur, *_a):
        self.pid = None if erreur else pid
        if self.pid and self.commande:
            self.vte.feed_child(f'{self.commande}\n'.encode())
        if self.pid and self.attente:
            self.vte.feed_child(self.attente.encode())
        self.attente = ''

    def libre(self):
        """Vrai si le terminal attend une commande (aucun programme en cours)."""
        pty = self.vte.get_pty()
        try:
            return bool(pty and self.pid and os.tcgetpgrp(pty.get_fd()) == self.pid)
        except OSError:
            return False

    def ecrire(self, texte):
        if self.pid:
            self.vte.feed_child(texte.encode())
        else:
            self.attente += texte
        self.vte.grab_focus()

    def touche(self, terminal, evenement):
        if evenement.state & Gdk.ModifierType.CONTROL_MASK and evenement.state & Gdk.ModifierType.SHIFT_MASK:
            lettre = Gdk.keyval_name(evenement.keyval).lower()
            if lettre == 'c':
                terminal.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if lettre == 'v':
                terminal.paste_clipboard()
                return True
        return False


class Atelier(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='fr.klm.Atelier3D', flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.fenetre = None
        self.autorises = set()          # fichiers choisis par l'utilisateur hors du dossier ouvert
        self.a_ouvrir = None
        self.reglages = fichiers.lire_reglages(REGLAGES)
        self.theme = random.choice(list(themes.THEMES)) if self.reglages['theme_aleatoire'] else self.reglages['theme']
        self.liste = []
        self.vue_liste = None           # dernière liste envoyée à la page

    # ---- Fenêtre
    def do_activate(self):
        if not self.fenetre:
            self.construire()
        self.fenetre.present()

    def do_open(self, liste, _n, _indice):
        chemins = [f.get_path() for f in liste if f.get_path() and fichiers.est_stl(f.get_path())]
        if chemins:
            self.a_ouvrir = os.path.realpath(chemins[0])
            self.autorises.add(self.a_ouvrir)
        neuve = self.fenetre is None
        self.do_activate()
        if chemins and not neuve:
            self.pousser('ouvrir', fichiers.fiche(self.a_ouvrir))

    def construire(self):
        self.fenetre = Gtk.ApplicationWindow(application=self, title='Atelier 3D', icon_name='atelier-3d')
        self.fenetre.set_default_size(1280, 760)
        self.fenetre.set_titlebar(self.creer_barre())
        self.vue = self.creer_vue()
        self.vue.set_size_request(480, 260)
        dossier = lambda: self.reglages['dossier']
        self.consoles = {'terminal': Console(dossier), 'agent': Console(dossier, 'claude')}
        # Une case par côté, autour de la vue. Deux panneaux du même côté s'y partagent la place.
        V, H = Gtk.Orientation.VERTICAL, Gtk.Orientation.HORIZONTAL
        self.cases = {c: Gtk.Paned(orientation=H if c in ('haut', 'bas') else V) for c in fichiers.PLACES}
        self.cadres = {c: Gtk.Paned(orientation=V if c in ('haut', 'bas') else H) for c in fichiers.PLACES}
        contenu = self.vue
        for cote in ('droite', 'gauche', 'bas', 'haut'):
            cadre, case = self.cadres[cote], self.cases[cote]
            avant = cote in ('gauche', 'haut')
            cadre.pack1(case if avant else contenu, not avant, False)
            cadre.pack2(contenu if avant else case, avant, False)
            contenu = cadre
        self.fenetre.add(contenu)
        self.style = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.colorer(self.theme)
        contenu.show_all()
        self.disposer()
        self.fenetre.show()
        self.liste = self.relever()
        GLib.timeout_add(1000, self.surveiller)

    def creer_barre(self):
        barre = Gtk.HeaderBar(show_close_button=True, custom_title=Gtk.Label())
        titre = Gtk.Label(label='Atelier 3D')
        titre.get_style_context().add_class('title')
        self.version = Gtk.Label()
        bouton = Gtk.Button(label='Paramètres')
        bouton.connect('clicked', lambda *_a: self.pousser('parametres'))
        barre.pack_start(titre)
        barre.pack_start(self.version)
        barre.pack_end(bouton)
        barre.show_all()
        return barre

    def colorer(self, nom):
        p = themes.palette(nom)
        self.style.load_from_data(f"""
            headerbar, headerbar:backdrop {{ background: {p['bloc']}; border-color: {p['trait']}; box-shadow: none; }}
            headerbar label, headerbar button {{ color: {p['encre']}; text-shadow: none; -gtk-icon-shadow: none; }}
            headerbar button.text-button {{ background: {p['champ']}; border-color: {p['trait']}; box-shadow: none; }}
            headerbar button.text-button label {{ color: {p['sur-champ']}; }}
            paned > separator {{ background: {p['trait']}; }}
        """.encode())
        for console in self.consoles.values():
            console.colorer(p)

    def disposer(self):
        """Range le terminal et l'agent dans leurs cases, d'après les réglages."""
        for console in self.consoles.values():
            if console.get_parent():
                console.get_parent().remove(console)
        for cote, case in self.cases.items():
            visibles = [c for n, c in self.consoles.items() if self.reglages['panneaux'][n] == {'visible': True, 'place': cote}]
            for console, ranger in zip(visibles, (case.pack1, case.pack2)):
                ranger(console, True, False)
                console.set_size_request(260 if len(visibles) == 2 or cote in ('gauche', 'droite') else -1, 120)
                console.show()
                if not console.lance:
                    console.demarrer()
            case.set_visible(bool(visibles))
        GLib.timeout_add(150, self.placer, ('haut', 'gauche'))      # une fois la fenêtre à sa taille réelle

    def placer(self, cotes):
        """Place de départ des séparateurs, de l'extérieur vers l'intérieur ; l'utilisateur peut ensuite les déplacer."""
        for cote in cotes:
            cadre, case = self.cadres[cote], self.cases[cote]
            if case.get_visible():
                vertical = cote in ('haut', 'bas')
                total = cadre.get_allocated_height() if vertical else cadre.get_allocated_width()
                taille = 240 if vertical else 440
                cadre.set_position(taille if cote in ('haut', 'gauche') else total - taille)
        if 'haut' in cotes:
            GLib.timeout_add(60, self.placer, ('bas', 'droite'))
        else:
            GLib.timeout_add(60, self.partager)
        return False

    def partager(self):
        for cote, case in self.cases.items():
            if case.get_visible() and case.get_child2():
                case.set_position((case.get_allocated_width() if cote in ('haut', 'bas') else case.get_allocated_height()) // 2)
        return False

    def creer_vue(self):
        contexte = WebKit2.WebContext.new_ephemeral()
        contexte.register_uri_scheme('atelier', self.servir)
        securite = contexte.get_security_manager()
        securite.register_uri_scheme_as_secure('atelier')
        securite.register_uri_scheme_as_cors_enabled('atelier')
        contenu = WebKit2.UserContentManager()
        contenu.connect('script-message-with-reply-received::atelier', self.message)
        contenu.register_script_message_handler_with_reply('atelier', None)
        vue = WebKit2.WebView(web_context=contexte, user_content_manager=contenu)
        r = vue.get_settings()
        r.set_enable_webgl(True)
        r.set_enable_developer_extras(bool(os.environ.get('ATELIER_DEV')))
        vue.connect('context-menu', lambda *_a: True)
        vue.connect('decide-policy', self.filtrer)
        vue.connect('web-process-terminated', lambda v, _r: v.load_uri(ACCUEIL))
        vue.load_uri(ACCUEIL)
        return vue

    def filtrer(self, _vue, decision, genre):
        if genre in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            adresse = decision.get_navigation_action().get_request().get_uri()
            if not adresse.startswith('atelier://app/'):
                if adresse in LIENS:
                    Gio.AppInfo.launch_default_for_uri(adresse, None)
                decision.ignore()
                return True
        return False

    # ---- atelier://app/... : la page et les STL autorisés, rien d'autre
    def servir(self, requete):
        try:
            adresse = urlparse(requete.get_uri())
            if adresse.path == '/_stl':
                chemin = fichiers.chemin_sur(self.reglages['dossier'], parse_qs(adresse.query).get('chemin', [''])[0], self.autorises)
                genre = 'model/stl'
            else:
                chemin = (PAGE / unquote(adresse.path).lstrip('/')).resolve()
                if not chemin.is_relative_to(PAGE.resolve()) or not chemin.is_file():
                    raise fichiers.Refus('Page introuvable.')
                genre = mimetypes.guess_type(chemin.name)[0] or 'application/octet-stream'
            requete.finish(Gio.File.new_for_path(str(chemin)).read(None), chemin.stat().st_size, genre)
        except (fichiers.Refus, OSError, GLib.Error) as e:
            requete.finish_error(GLib.Error.new_literal(Gio.io_error_quark(), str(e), Gio.IOErrorEnum.FAILED))

    # ---- Dialogue avec la page
    def etat(self):
        dossier = self.reglages['dossier']
        return {'dossier': dossier, 'nom': Path(dossier).name if dossier else None, 'fichiers': self.liste, 'reglages': self.reglages,
                'theme': {'nom': self.theme, 'palette': themes.palette(self.theme)}, 'themes': list(themes.THEMES)}

    def relever(self):
        return fichiers.lister(self.reglages['dossier']) if self.reglages['dossier'] else []

    def message(self, _contenu, valeur, reponse):
        try:
            demande = json.loads(valeur.to_string())
            action = getattr(self, 'op_' + str(demande.get('op')).replace('-', '_'), None)
            if not action:
                raise fichiers.Refus('Demande inconnue.')
            resultat = action(demande) or {}
        except fichiers.Refus as e:
            resultat = {'erreur': str(e)}
        except Exception as e:  # la page doit toujours recevoir une réponse
            print('Atelier 3D :', repr(e), file=sys.stderr)
            resultat = {'erreur': 'Une erreur inattendue est survenue.'}
        reponse.return_value(valeur.get_context().evaluate(json.dumps(json.dumps(resultat)), -1))
        return True

    def pousser(self, nom, donnees=None):
        script = f'window.atelier?.{nom}({json.dumps(donnees)})'
        self.vue.evaluate_javascript(script, -1, None, None, None, None)

    def surveiller(self):
        """La page est prévenue quand la liste a changé, puis n'a plus bougé pendant une seconde (écriture finie)."""
        nouvelle = self.relever()
        if nouvelle == self.liste and nouvelle != self.vue_liste and self.vue_liste is not None:
            self.vue_liste = nouvelle
            self.pousser('changement', self.etat())
        self.liste = nouvelle
        return True

    def op_etat(self, d):
        self.version.set_text(f'v{d.get("version", "")}')
        self.liste = self.vue_liste = self.relever()
        e = self.etat()
        if self.a_ouvrir:
            e['ouvrir'] = fichiers.fiche(self.a_ouvrir)
        return e

    def op_reglages(self, d):
        nouveaux = fichiers.valider({**self.reglages, **d.get('valeurs', {}), 'dossier': self.reglages['dossier']})
        bouge = any(nouveaux['panneaux'][n] != self.reglages['panneaux'][n] for n in self.consoles)
        self.reglages = nouveaux
        fichiers.ecrire_reglages(REGLAGES, nouveaux)
        if bouge:
            self.disposer()
        return self.etat()

    def op_theme(self, d):
        """Applique un thème sans l'enregistrer (aperçu dans les paramètres)."""
        if d.get('nom') not in themes.THEMES:
            raise fichiers.Refus('Ce thème n’existe pas.')
        self.theme = d['nom']
        self.colorer(self.theme)
        return self.etat()

    def op_exporter(self, d):
        etendue = d.get('etendue')
        if etendue == 'tout':
            noms = [f['chemin'] for f in self.liste]
        else:
            noms = [d.get('chemin')]
            self.trouver(d)
            if etendue == 'dossier':
                noms = [f['chemin'] for f in self.liste if Path(f['chemin']).parent == Path(noms[0]).parent]
        if not noms:
            raise fichiers.Refus('Aucune pièce à exporter.')
        # « tout » garde les sous-dossiers ; sinon les pièces vont directement dans le dossier choisi.
        sources = [(self.trouver({'chemin': n}), n if etendue == 'tout' else Path(n).name) for n in noms]
        choix = Gtk.FileChooserNative.new('Exporter vers le dossier', self.fenetre, Gtk.FileChooserAction.SELECT_FOLDER, 'Exporter', 'Annuler')
        if choix.run() != Gtk.ResponseType.ACCEPT:
            return {'annule': True}
        try:
            copies, presents = fichiers.exporter(sources, choix.get_filename())
        except OSError as e:
            print('Atelier 3D :', repr(e), file=sys.stderr)
            raise fichiers.Refus('L’export n’a pas pu être terminé : vérifiez la place libre et les droits du dossier.')
        return {'copies': copies, 'presents': presents, 'nom': Path(choix.get_filename()).name}

    def op_choisir_dossier(self, _d):
        choix = Gtk.FileChooserNative.new('Choisir le dossier des pièces', self.fenetre, Gtk.FileChooserAction.SELECT_FOLDER, 'Ouvrir', 'Annuler')
        if self.reglages['dossier']:
            choix.set_current_folder(self.reglages['dossier'])
        if choix.run() != Gtk.ResponseType.ACCEPT:
            return {'annule': True}
        self.reglages['dossier'] = choix.get_filename()
        fichiers.ecrire_reglages(REGLAGES, self.reglages)
        self.liste = self.vue_liste = self.relever()
        for console in self.consoles.values():
            if console.libre():
                console.ecrire(f'cd {shlex.quote(self.reglages["dossier"])}\n')
        return self.etat()

    def op_choisir_fichier(self, _d):
        choix = Gtk.FileChooserNative.new('Ouvrir un fichier STL', self.fenetre, Gtk.FileChooserAction.OPEN, 'Ouvrir', 'Annuler')
        filtre = Gtk.FileFilter()
        filtre.set_name('Fichiers STL')
        for m in ('*.stl', '*.STL', '*.Stl'):
            filtre.add_pattern(m)
        choix.add_filter(filtre)
        if choix.run() != Gtk.ResponseType.ACCEPT:
            return {'annule': True}
        chemin = os.path.realpath(choix.get_filename())
        self.autorises.add(chemin)
        return {'fichier': fichiers.fiche(chemin)}

    def trouver(self, d):
        return fichiers.chemin_sur(self.reglages['dossier'], d.get('chemin'), self.autorises)

    def op_trancheur(self, d):
        chemin = self.trouver(d)
        for app in Gio.AppInfo.get_all_for_type('model/stl'):
            if app.get_id() != 'atelier-3d.desktop':
                app.launch([Gio.File.new_for_path(str(chemin))], None)
                return {'nom': app.get_display_name()}
        raise fichiers.Refus('Aucun logiciel de découpe n’est associé aux fichiers STL.')

    def op_montrer(self, d):
        adresse = Gio.File.new_for_path(str(self.trouver(d))).get_uri()
        Gio.bus_get_sync(Gio.BusType.SESSION).call(
            'org.freedesktop.FileManager1', '/org/freedesktop/FileManager1', 'org.freedesktop.FileManager1', 'ShowItems',
            GLib.Variant('(ass)', ([adresse], '')), None, Gio.DBusCallFlags.NONE, 5000, None, None)

    def op_claude(self, _d):
        if not GLib.find_program_in_path('claude') and not (Path.home() / '.local/bin/claude').exists():
            raise fichiers.Refus('Claude Code n’est pas installé sur cet ordinateur.')
        agent = self.consoles['agent']
        if agent.libre():
            agent.ecrire('claude\n')
        self.montrer('agent')
        return self.etat()

    def op_citer(self, d):
        """Écrit le chemin de la pièce chez l'agent s'il est affiché, sinon dans le terminal, sans valider."""
        chemin = self.trouver(d)
        nom = 'agent' if self.reglages['panneaux']['agent']['visible'] else 'terminal'
        self.montrer(nom)
        self.consoles[nom].ecrire(shlex.quote(str(chemin)) + ' ')
        return self.etat()

    def montrer(self, nom):
        panneaux = self.reglages['panneaux']
        if not panneaux[nom]['visible']:
            self.op_reglages({'valeurs': {'panneaux': {**panneaux, nom: {**panneaux[nom], 'visible': True}}}})
        self.consoles[nom].vte.grab_focus()


if __name__ == '__main__':
    GLib.set_prgname('atelier-3d')
    GLib.set_application_name('Atelier 3D')
    sys.exit(Atelier().run(sys.argv))
