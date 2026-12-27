import './style.css';
import { nombre, tient, type Mesures } from './maillage.ts';
import { demander, integre, lireStl, type Etat, type Fichier, type Reglages } from './pont.ts';
import { Vue3D, type Vue } from './vue3d.ts';

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const creer = <K extends keyof HTMLElementTagNameMap>(nom: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...enfants: (Node | string)[]) => {
  const e = Object.assign(document.createElement(nom), props); e.append(...enfants); return e;
};

let etat: Etat = { dossier: null, nom: null, fichiers: [], reglages: { plateau: [220, 220, 280], densite: 1.24, terminal: true, position: 'bas' } };
let ouvert: Fichier | null = null, mesures: Mesures | null = null, lecture = 0;
const recents = new Set<string>(), replies = new Set<string>();
const vue = new Vue3D($('scene'));

// ---- Messages
let minuterie = 0;
function avis(texte: string) {
  $('avis').textContent = texte; $('avis').hidden = false;
  clearTimeout(minuterie); minuterie = window.setTimeout(() => { $('avis').hidden = true; }, 6000);
}

// ---- Fichiers
const nomDe = (c: string) => c.slice(c.lastIndexOf('/') + 1), dossierDe = (c: string) => c.slice(0, Math.max(0, c.lastIndexOf('/')));
const poids = (o: number) => o < 1e6 ? `${nombre(o / 1e3, 0)} ko` : `${nombre(o / 1e6)} Mo`;
const sansAccents = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

function dessinerListe() {
  $('dossier').textContent = etat.nom ?? 'Aucun dossier ouvert'; $('dossier').title = etat.dossier ?? '';
  const cherche = sansAccents($<HTMLInputElement>('recherche').value.trim());
  const choisis = etat.fichiers.filter((f) => sansAccents(f.chemin).includes(cherche));
  const groupes = new Map<string, Fichier[]>();
  for (const f of choisis) { const d = dossierDe(f.chemin); if (!groupes.has(d)) groupes.set(d, []); groupes.get(d)!.push(f); }
  const bouton = (f: Fichier) => {
    const b = creer('button', { className: 'fichier', title: `${f.chemin}\n${new Date(f.modif).toLocaleString('fr-FR')}`, onclick: () => ouvrir(f) },
      creer('span', { textContent: nomDe(f.chemin).replace(/\.stl$/i, '') }), creer('small', { textContent: poids(f.taille) }));
    b.classList.toggle('actif', f.chemin === ouvert?.chemin); b.classList.toggle('recent', recents.has(f.chemin));
    if (f.chemin === ouvert?.chemin) b.setAttribute('aria-current', 'true');
    return b;
  };
  const y = $('liste').scrollTop;
  $('liste').replaceChildren(...[...groupes].sort(([a], [b]) => a.localeCompare(b, 'fr', { numeric: true })).map(([d, fs]) => {
    if (!d) return creer('div', {}, ...fs.map(bouton));
    const bloc = creer('details', { open: !!cherche || !replies.has(d) }, creer('summary', { textContent: d, title: d }), ...fs.map(bouton));
    bloc.ontoggle = () => { if (!cherche) bloc.open ? replies.delete(d) : replies.add(d); };
    return bloc;
  }));
  if (!choisis.length) $('liste').append(creer('p', { className: 'vide', textContent: !etat.dossier ? 'Choisissez le dossier qui contient vos pièces.' : cherche ? 'Aucun fichier ne correspond.' : 'Aucun fichier STL dans ce dossier.' }));
  $('liste').scrollTop = y;
}

async function ouvrir(f: Fichier, relu = false) {
  const n = ++lecture;
  try {
    const contenu = await lireStl(f);
    if (n !== lecture) return;
    montrer(contenu, f, relu);
  } catch { if (n === lecture) avis(`« ${nomDe(f.chemin)} » n’a pas pu être lu.`); }
}

function montrer(contenu: ArrayBuffer, f: Fichier, relu: boolean) {
  mesures = vue.charger(contenu, relu); ouvert = f; recents.delete(f.chemin);
  $('accueil').hidden = true; $('fiche').hidden = false; $('outils').hidden = false;
  document.title = `${nomDe(f.chemin)} – Atelier 3D`;
  appliquerCoupe(); dessinerFiche(); dessinerListe();
}

function dessinerFiche() {
  if (!mesures || !ouvert) return;
  const m = mesures, { plateau, densite } = etat.reglages, rentre = tient(m.taille, plateau), externe = !connu(ouvert);
  $('titre').textContent = nomDe(ouvert.chemin); $('titre').title = ouvert.chemin;
  const ligne = (nom: string, valeur: string, alerte = false) => creer('div', { className: alerte ? 'alerte' : '' }, creer('dt', { textContent: nom }), creer('dd', { textContent: valeur }));
  $('mesures').replaceChildren(
    ligne('Dimensions', m.taille.map((v) => nombre(v)).join(' × ') + ' mm'),
    ligne('Volume', `${nombre(m.volume / 1000)} cm³`),
    ligne('Poids plein', `${nombre(m.volume / 1000 * densite, 0)} g au maximum`),
    ligne('Triangles', nombre(m.triangles, 0)),
    ligne('Plateau', rentre ? 'La pièce tient' : `Trop grande pour ${plateau.map((v) => nombre(v)).join(' × ')} mm`, !rentre),
    ligne('Maillage', m.ouvertes === null ? 'Non contrôlé (pièce très détaillée)' : m.ouvertes ? `${nombre(m.ouvertes, 0)} arêtes ouvertes` : 'Fermé', !!m.ouvertes),
  );
  for (const id of ['trancheur', 'montrer', 'citer']) $<HTMLButtonElement>(id).disabled = !integre || externe;
}
/** Vrai si le fichier est connu de l'application (faux pour un fichier déposé dans la page). */
const connu = (f: Fichier) => f.modif > 0;

function changement(e: Etat) {
  const avant = new Map(etat.fichiers.map((f) => [f.chemin, f.modif])), memeDossier = e.dossier === etat.dossier;
  etat = e;
  if (memeDossier) {
    const neufs = e.fichiers.filter((f) => avant.get(f.chemin) !== f.modif);
    neufs.forEach((f) => recents.add(f.chemin));
    const courant = ouvert && neufs.find((f) => f.chemin === ouvert!.chemin);
    const dernier = neufs.reduce<Fichier | null>((a, f) => !a || f.modif > a.modif ? f : a, null);
    if (courant) ouvrir(courant, true);
    else if (dernier && $<HTMLInputElement>('suivre').checked) ouvrir(dernier);
  } else { recents.clear(); replies.clear(); }
  dessinerListe();
}

async function agir(op: string, valeurs: object = {}): Promise<Etat | null> {
  const r = await demander(op, valeurs);
  if (r.erreur) { avis(r.erreur); return null; }
  return r.annule ? null : r;
}

// ---- Coupe et vues
function appliquerCoupe() {
  const axe = $<HTMLSelectElement>('axe').value as '' | 'x' | 'y' | 'z', curseur = $<HTMLInputElement>('position');
  curseur.hidden = $('coupe-mm').hidden = !axe;
  const mm = vue.couper(axe || null, +curseur.value / 1000);
  $('coupe-mm').textContent = `${nombre(mm)} mm`;
}

for (const b of document.querySelectorAll<HTMLButtonElement>('[data-vue]')) b.onclick = () => vue.vue(b.dataset.vue as Vue);
$('axe').onchange = $('position').oninput = appliquerCoupe;
$('contours').onchange = () => vue.contours($<HTMLInputElement>('contours').checked);
$('grille').onchange = () => vue.montrerPlateau($<HTMLInputElement>('grille').checked);
$('regle').onclick = () => {
  const oui = $('regle').getAttribute('aria-pressed') !== 'true';
  $('regle').setAttribute('aria-pressed', String(oui)); vue.mesurerPoints(oui); $('distance').hidden = !oui;
};
vue.onDistance = (mm) => { $('distance').textContent = mm === null ? 'Cliquez sur deux points de la pièce.' : `Distance : ${nombre(mm, 2)} mm`; };

// ---- Actions
$('ouvrir-dossier').onclick = $('accueil-dossier').onclick = async () => { const e = await agir('choisir-dossier'); if (e) changement(e); };
$('ouvrir-fichier').onclick = async () => { const r = await agir('choisir-fichier') as unknown as { fichier: Fichier } | null; if (r) ouvrir(r.fichier); };
$('recherche').oninput = dessinerListe;
$('trancheur').onclick = async () => { const r = await agir('trancheur', { chemin: ouvert!.chemin }) as unknown as { nom: string } | null; if (r) avis(`Ouverture dans ${r.nom}…`); };
$('montrer').onclick = () => agir('montrer', { chemin: ouvert!.chemin });
$('citer').onclick = () => agir('citer', { chemin: ouvert!.chemin }).then(majTerminal);
$('claude').onclick = () => agir('claude').then(majTerminal);
$('terminal').onclick = () => agir('reglages', { valeurs: { terminal: !etat.reglages.terminal } }).then(majTerminal);
function majTerminal(e: Etat | null) { if (e?.reglages) etat.reglages = e.reglages; $('terminal').setAttribute('aria-pressed', String(etat.reglages.terminal)); }

// ---- Réglages
const boite = $<HTMLDialogElement>('reglages'), champs = ['px', 'py', 'pz'].map((i) => $<HTMLInputElement>(i));
$('ouvrir-reglages').onclick = () => {
  champs.forEach((c, i) => { c.value = String(etat.reglages.plateau[i]); });
  $<HTMLInputElement>('densite').value = String(etat.reglages.densite); $<HTMLSelectElement>('place').value = etat.reglages.position;
  boite.showModal();
};
$('annuler').onclick = () => boite.close();
$('formulaire').onsubmit = async (ev) => {
  ev.preventDefault();
  const valeurs: Partial<Reglages> = { plateau: champs.map((c) => +c.value) as Reglages['plateau'], densite: +$<HTMLInputElement>('densite').value, position: $<HTMLSelectElement>('place').value as Reglages['position'] };
  const e = await agir('reglages', { valeurs });
  if (!e) return;
  etat.reglages = e.reglages; vue.reglerPlateau(etat.reglages.plateau); dessinerFiche(); boite.close();
};

// ---- Glisser-déposer
addEventListener('dragover', (e) => { e.preventDefault(); document.body.classList.add('depot'); });
addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('depot'); });
addEventListener('drop', async (e) => {
  e.preventDefault(); document.body.classList.remove('depot');
  const f = [...(e.dataTransfer?.files ?? [])].find((x) => /\.stl$/i.test(x.name));
  if (!f) return avis('Déposez un fichier STL.');
  lecture++;
  try { montrer(await f.arrayBuffer(), { chemin: f.name, taille: f.size, modif: 0 }, false); } catch { avis(`« ${f.name} » n’a pas pu être lu.`); }
});

window.atelier = { changement, ouvrir: (f) => { ouvrir(f); } };
$('version').textContent = `Version ${__VERSION__}`;
declare const __VERSION__: string;

(async () => {
  if (integre) { const e = await agir('etat'); if (e) { etat = e; if (e.ouvrir) ouvrir(e.ouvrir); } }
  else for (const id of ['ouvrir-dossier', 'ouvrir-fichier', 'accueil-dossier', 'claude', 'terminal', 'ouvrir-reglages']) $<HTMLButtonElement>(id).disabled = true;
  $('accueil-dossier').hidden = !!etat.dossier;
  vue.reglerPlateau(etat.reglages.plateau); majTerminal(null); dessinerListe();
})();
