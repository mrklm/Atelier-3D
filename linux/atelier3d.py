#!/usr/bin/python3
"""Atelier 3D : fenêtre Linux (GTK 3). La vue est une page web (dist/), le terminal est celui de GNOME (VTE).

La page n'accède à aucun fichier : elle demande tout ici, par le canal « atelier » (JSON) et l'adresse atelier://.
"""
import json
import mimetypes
import os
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

PAGE = next((d for d in (ICI / 'dist', ICI.parent / 'dist') if d.is_dir()), ICI / 'dist')
REGLAGES = Path(GLib.get_user_config_dir()) / 'atelier-3d' / 'reglages.json'
ACCUEIL = 'atelier://app/index.html'
LIENS = ('https://www.april.org/', 'https://github.com/mrklm/Atelier-3D')     # ouverts dans le navigateur
PALETTE = ('#2b323a', '#f2777a', '#8fcf7f', '#f0c674', '#7cb7f0', '#cf9be6', '#6fd0d6', '#d5dae0',
           '#7b8794', '#ff9a9c', '#a9e39a', '#ffdb8f', '#9fcbf7', '#e0b8f2', '#92e3e8', '#ffffff')


class Atelier(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='fr.klm.Atelier3D', flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.fenetre = None
        self.autorises = set()          # fichiers choisis par l'utilisateur hors du dossier ouvert
        self.a_ouvrir = None
        self.reglages = fichiers.lire_reglages(REGLAGES)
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
        self.panneaux = Gtk.Paned()
        self.fenetre.add(self.panneaux)
        self.vue = self.creer_vue()
        self.terminal = self.creer_terminal()
        self.cadre = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.cadre.add(self.terminal)
        self.panneaux.pack1(self.vue, True, False)
        self.panneaux.pack2(self.cadre, False, False)
        self.vue.set_size_request(480, 260)
        self.panneaux.show_all()
        self.disposer()
        self.fenetre.show()
        self.liste = self.relever()
        GLib.timeout_add(1000, self.surveiller)

    def disposer(self):
        bas = self.reglages['position'] == 'bas'
        self.panneaux.set_orientation(Gtk.Orientation.VERTICAL if bas else Gtk.Orientation.HORIZONTAL)
        self.cadre.set_size_request(-1 if bas else 380, 200 if bas else -1)
        self.cadre.set_visible(self.reglages['terminal'])
        GLib.timeout_add(150, self.placer)      # une fois la fenêtre à sa taille réelle

    def placer(self):
        """Place de départ du séparateur ; l'utilisateur peut ensuite le déplacer."""
        bas = self.reglages['position'] == 'bas'
        total = self.panneaux.get_allocated_height() if bas else self.panneaux.get_allocated_width()
        self.panneaux.set_position(total - (240 if bas else 480))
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
        return {'dossier': dossier, 'nom': Path(dossier).name if dossier else None, 'fichiers': self.liste, 'reglages': self.reglages}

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

    def pousser(self, nom, donnees):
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

    def op_etat(self, _d):
        self.liste = self.vue_liste = self.relever()
        e = self.etat()
        if self.a_ouvrir:
            e['ouvrir'] = fichiers.fiche(self.a_ouvrir)
        return e

    def op_reglages(self, d):
        nouveaux = fichiers.valider({**self.reglages, **d.get('valeurs', {}), 'dossier': self.reglages['dossier']})
        bouge = any(nouveaux[k] != self.reglages[k] for k in ('terminal', 'position'))
        self.reglages = nouveaux
        fichiers.ecrire_reglages(REGLAGES, nouveaux)
        if bouge:
            self.disposer()
        return self.etat()

    def op_choisir_dossier(self, _d):
        choix = Gtk.FileChooserNative.new('Choisir le dossier des pièces', self.fenetre, Gtk.FileChooserAction.SELECT_FOLDER, 'Ouvrir', 'Annuler')
        if self.reglages['dossier']:
            choix.set_current_folder(self.reglages['dossier'])
        if choix.run() != Gtk.ResponseType.ACCEPT:
            return {'annule': True}
        self.reglages['dossier'] = choix.get_filename()
        fichiers.ecrire_reglages(REGLAGES, self.reglages)
        self.liste = self.vue_liste = self.relever()
        if self.libre():
            self.ecrire(f'cd {shlex.quote(self.reglages["dossier"])}\n')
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
        self.montrer_terminal()
        if self.libre():
            if not GLib.find_program_in_path('claude') and not (Path.home() / '.local/bin/claude').exists():
                raise fichiers.Refus('Claude Code n’est pas installé sur cet ordinateur.')
            self.ecrire('claude\n')
        return self.etat()

    def op_citer(self, d):
        """Écrit le chemin de la pièce dans le terminal, sans valider."""
        chemin = self.trouver(d)
        self.montrer_terminal()
        self.ecrire(shlex.quote(str(chemin)) + ' ')
        return self.etat()

    # ---- Terminal
    def creer_terminal(self):
        t = Vte.Terminal(scrollback_lines=10000, allow_hyperlink=False)
        t.set_font(Pango.FontDescription('Monospace 11'))
        couleur = lambda c: (lambda r: (r.parse(c), r)[1])(Gdk.RGBA())
        t.set_colors(couleur('#e6e9ed'), couleur('#171b20'), [couleur(c) for c in PALETTE])
        t.connect('key-press-event', self.touche)
        t.connect('child-exited', lambda *_a: self.demarrer_terminal())
        self.pid = None
        self.terminal = t
        self.demarrer_terminal()
        return t

    def demarrer_terminal(self):
        perso = str(Path.home() / '.local/bin')
        chemin = os.environ.get('PATH', '/usr/bin:/bin')
        env = [f'{k}={v}' for k, v in os.environ.items() if k != 'PATH']
        env.append('PATH=' + (chemin if perso in chemin.split(':') else perso + ':' + chemin))
        self.pid = None
        self.terminal.spawn_async(Vte.PtyFlags.DEFAULT, self.reglages['dossier'] or str(Path.home()),
                                  [os.environ.get('SHELL') or '/bin/bash'], env, GLib.SpawnFlags.DEFAULT, None, None, -1, None, self.demarre)

    def demarre(self, _t, pid, erreur, *_a):
        self.pid = None if erreur else pid

    def libre(self):
        """Vrai si le terminal attend une commande (aucun programme en cours)."""
        pty = self.terminal.get_pty()
        try:
            return bool(pty and self.pid and os.tcgetpgrp(pty.get_fd()) == self.pid)
        except OSError:
            return False

    def ecrire(self, texte):
        self.terminal.feed_child(texte.encode())
        self.terminal.grab_focus()

    def montrer_terminal(self):
        if not self.reglages['terminal']:
            self.op_reglages({'valeurs': {'terminal': True}})
        self.terminal.grab_focus()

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


if __name__ == '__main__':
    GLib.set_prgname('atelier-3d')
    GLib.set_application_name('Atelier 3D')
    sys.exit(Atelier().run(sys.argv))
