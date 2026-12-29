import './style.css';
import { nombre, tient, type Mesures } from './maillage.ts';
import { demander, integre, lireStl, type Etat, type Fichier, type Reglages, type Theme } from './pont.ts';
import { TEINTES, Vue3D, type Vue } from './vue3d.ts';

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const creer = <K extends keyof HTMLElementTagNameMap>(nom: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...enfants: (Node | string)[]) => {
  const e = Object.assign(document.createElement(nom), props); e.append(...enfants); return e;
};

let etat: Etat = { dossier: null, nom: null, fichiers: [], reglages: {
  plateau: [220, 220, 280], densite: 1.24, theme: '', theme_aleatoire: false, assemblage: false, outils: { vues: true, coupe: true, mesure: true },
  panneaux: { arbre: { visible: true, place: 'gauche' }, terminal: { visible: false, place: 'bas' }, agent: { visible: false, place: 'droite' } },
} };
let ouvert: Fichier | null = null, mesures: Mesures | null = null, lecture = 0;
let assemblage: string[] | null = null;       // chemins des pièces cochées, ou null hors du mode « Assembler »
let assemble: { pieces: Mesures[]; taille: [number, number, number] } | null = null;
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
    b.classList.toggle('actif', !assemblage && f.chemin === ouvert?.chemin); b.classList.toggle('recent', recents.has(f.chemin));
    if (b.classList.contains('actif')) b.setAttribute('aria-current', 'true');
    if (!etat.reglages.assemblage) return b;
    const rang = assemblage?.indexOf(f.chemin) ?? -1;
    const puce = creer('button', { className: 'puce', textContent: rang < 0 ? '' : '✓', title: 'Ajouter à l’assemblage', onclick: () => cocher(f.chemin) });
    puce.setAttribute('role', 'checkbox'); puce.setAttribute('aria-checked', String(rang >= 0)); puce.setAttribute('aria-label', `Assembler ${nomDe(f.chemin)}`);
    if (rang >= 0) puce.style.background = TEINTES[rang % TEINTES.length];
    return creer('div', { className: 'rangee' }, puce, b);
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
  if (assemblage) finirAssemblage();
  const n = ++lecture;
  try {
    const contenu = await lireStl(f);
    if (n !== lecture) return;
    montrer(contenu, f, relu);
  } catch { if (n === lecture) avis(`« ${nomDe(f.chemin)} » n’a pas pu être lu.`); }
}

// ---- Assemblage
const lus = new Map<string, ArrayBuffer>();       // contenus déjà lus, par chemin et date
function finirAssemblage() { assemblage = assemble = null; lus.clear(); vue.ecarter(0); $<HTMLInputElement>('ecart').value = '0'; }
/** Plus rien de coché : retour à la pièce ouverte avant, si elle existe encore. */
function quitterAssemblage() {
  const avant = ouvert && connu(ouvert) && (ouvert.chemin.startsWith('/') || etat.fichiers.some((f) => f.chemin === ouvert!.chemin)) ? ouvert : null;
  if (avant) return void ouvrir(avant);
  if ($('regle').getAttribute('aria-pressed') === 'true') $('regle').click();
  lecture++; finirAssemblage(); ouvert = mesures = null; vue.fermer(); dessinerListe();
  $('fiche').hidden = $('outils').hidden = true; $('accueil').hidden = false; document.title = 'Atelier 3D';
}
function cocher(chemin: string) {
  const coches = assemblage ?? [];
  assemblage = coches.includes(chemin) ? coches.filter((c) => c !== chemin) : [...coches, chemin];
  actualiserAssemblage(false);
}
async function actualiserAssemblage(garderVue: boolean) {
  const n = ++lecture, choisis = assemblage!.map((c) => etat.fichiers.find((f) => f.chemin === c)).filter((f) => !!f);
  if (!choisis.length) return quitterAssemblage();
  assemblage = choisis.map((f) => f.chemin); dessinerListe();
  let courant = '';
  try {
    const contenus: ArrayBuffer[] = [];
    for (const f of choisis) {
      courant = f.chemin; const cle = `${f.modif} ${f.chemin}`;
      if (!lus.has(cle)) lus.set(cle, await lireStl(f));
      if (n !== lecture) return;
      contenus.push(lus.get(cle)!);
    }
    courant = '';
    assemble = vue.assembler(contenus, garderVue);
  } catch {
    if (n !== lecture) return;
    avis(courant ? `« ${nomDe(courant)} » n’a pas pu être lu.` : 'Une des pièces n’a pas pu être lue.');
    assemblage = assemblage!.slice(0, -1); actualiserAssemblage(garderVue);       // on retire la dernière cochée
    return;
  }
  $('accueil').hidden = true; $('fiche').hidden = false; $('outils').hidden = false; document.title = 'Assemblage – Atelier 3D';
  appliquerCoupe(); dessinerFiche();
}
$('ecart').oninput = () => { vue.ecarter(+$<HTMLInputElement>('ecart').value / 100); appliquerCoupe(); };

function montrer(contenu: ArrayBuffer, f: Fichier, relu: boolean) {
  mesures = vue.charger(contenu, relu); ouvert = f; recents.delete(f.chemin);
  $('accueil').hidden = true; $('fiche').hidden = false; $('outils').hidden = false;
  document.title = `${nomDe(f.chemin)} – Atelier 3D`;
  appliquerCoupe(); dessinerFiche(); dessinerListe();
}

const ligne = (nom: string, valeur: string, alerte = false) => creer('div', { className: alerte ? 'alerte' : '' }, creer('dt', { textContent: nom }), creer('dd', { textContent: valeur }));

function dessinerFiche() {
  $('actions').hidden = !!assemblage; $('ecarter').hidden = !assemblage || assemblage.length < 2;
  if (assemblage) {
    if (!assemble) return;
    const p = assemble.pieces, volume = p.reduce((v, m) => v + m.volume, 0) / 1000;
    $('titre').textContent = 'Assemblage'; $('titre').title = assemblage.join('\n');
    $('mesures').replaceChildren(
      ligne('Pièces', nombre(p.length)),
      ligne('Dimensions', assemble.taille.map((v) => nombre(v)).join(' × ') + ' mm'),
      ligne('Volume', `${nombre(volume)} cm³`),
      ligne('Poids plein', `${nombre(volume * etat.reglages.densite, 0)} g au maximum`),
    );
    return;
  }
  if (!mesures || !ouvert) return;
  const m = mesures, { plateau, densite } = etat.reglages, rentre = tient(m.taille, plateau), externe = !connu(ouvert);
  $('titre').textContent = nomDe(ouvert.chemin); $('titre').title = ouvert.chemin;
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
    if (assemblage) { if (neufs.some((f) => assemblage!.includes(f.chemin)) || assemblage.some((c) => !e.fichiers.some((f) => f.chemin === c))) actualiserAssemblage(true); }
    else if (courant) ouvrir(courant, true);
    else if (dernier && $<HTMLInputElement>('suivre').checked) ouvrir(dernier);
  } else { recents.clear(); replies.clear(); if (assemblage) { assemblage = []; actualiserAssemblage(false); } }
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
const ouvrirDossier = async () => { const e = await agir('choisir-dossier'); if (e) { changement(e); $('accueil-dossier').hidden = true; } };
const ouvrirFichier = async () => { const r = await agir('choisir-fichier') as unknown as { fichier: Fichier } | null; if (r) ouvrir(r.fichier); };
for (const b of document.querySelectorAll<HTMLButtonElement>('[data-action]')) b.onclick = () => { boite.close(); (b.dataset.action === 'choisir-dossier' ? ouvrirDossier : ouvrirFichier)(); };
$('recherche').oninput = dessinerListe;
$('trancheur').onclick = async () => { const r = await agir('trancheur', { chemin: ouvert!.chemin }) as unknown as { nom: string } | null; if (r) avis(`Ouverture dans ${r.nom}…`); };
$('montrer').onclick = () => agir('montrer', { chemin: ouvert!.chemin });
$('citer').onclick = () => agir('citer', { chemin: ouvert!.chemin }).then(adopter);
/** Applique les réglages reçus de la fenêtre. */
function adopter(e: Etat | null) {
  if (e) { etat.reglages = e.reglages; etat.theme = e.theme; }
  const { panneaux, outils, plateau } = etat.reglages;
  $('corps').dataset.arbre = panneaux.arbre.visible ? panneaux.arbre.place : 'non';
  for (const g of document.querySelectorAll<HTMLElement>('[data-outil]')) g.hidden = !outils[g.dataset.outil as keyof typeof outils];
  if (!outils.coupe && $<HTMLSelectElement>('axe').value) { $<HTMLSelectElement>('axe').value = ''; appliquerCoupe(); }       // sinon la coupe resterait sans bouton pour l'enlever
  if (!outils.mesure && $('regle').getAttribute('aria-pressed') === 'true') $('regle').click();
  if (!etat.reglages.assemblage && assemblage) quitterAssemblage();
  colorer(etat.theme); vue.reglerPlateau(plateau); dessinerFiche(); dessinerListe();
}

function colorer(theme?: Theme) {
  if (!theme) return;
  for (const [nom, valeur] of Object.entries(theme.palette)) document.documentElement.style.setProperty(`--${nom}`, valeur);
  document.documentElement.style.colorScheme = theme.palette.schema;
  vue.colorer(theme.palette);
}

// ---- Paramètres
const champ = (id: string) => $<HTMLInputElement>(id), choix = (id: string) => $<HTMLSelectElement>(id);
const boite = $<HTMLDialogElement>('parametres'), cotes = ['px', 'py', 'pz'].map(champ);
const PANNEAUX = ['arbre', 'terminal', 'agent'] as const, OUTILS = ['vues', 'coupe', 'mesure'] as const;
let themeAvant = '';

function parametres() {
  if (boite.open) return;
  const r = etat.reglages;
  for (const n of PANNEAUX) { champ(`${n}-visible`).checked = r.panneaux[n].visible; choix(`${n}-place`).value = r.panneaux[n].place; }
  for (const n of OUTILS) champ(`outil-${n}`).checked = r.outils[n];
  champ('assemblage').checked = r.assemblage;
  choix('theme').replaceChildren(...(etat.themes ?? []).map((t) => creer('option', { value: t, textContent: t })));
  choix('theme').value = themeAvant = etat.theme?.nom ?? '';
  champ(r.theme_aleatoire ? 'theme-aleatoire' : 'theme-garde').checked = true;
  cotes.forEach((c, i) => { c.value = String(r.plateau[i]); }); champ('densite').value = String(r.densite);
  const externe = !ouvert || !etat.fichiers.some((f) => f.chemin === ouvert!.chemin);
  choix('etendue').options[0].disabled = !ouvert || !connu(ouvert); choix('etendue').options[1].disabled = externe;
  choix('etendue').value = ouvert && connu(ouvert) ? 'piece' : 'tout';
  for (const s of boite.querySelectorAll('details')) s.open = false;
  resumer(); boite.showModal(); boite.scrollTop = 0;
}

// Rappelle à droite de chaque titre le choix en cours, visible même section repliée.
function resumer() {
  const ecrire = (nom: string, texte: string) => { $(`etat-${nom}`).textContent = texte; };
  const coches = (noms: [string, string][]) => noms.filter(([id]) => champ(id).checked).map(([, nom]) => nom).join(', ') || 'aucun';
  ecrire('panneaux', coches([['arbre-visible', 'pièces'], ['terminal-visible', 'terminal'], ['agent-visible', 'agent']]));
  ecrire('outils', coches([['outil-vues', 'vues'], ['outil-coupe', 'coupe'], ['outil-mesure', 'mesure']]));
  ecrire('assemblage', champ('assemblage').checked ? 'activé' : 'désactivé');
  ecrire('theme', champ('theme-aleatoire').checked ? 'aléatoire' : choix('theme').value);
  ecrire('fichiers', etat.nom ?? '');
  ecrire('impression', `${cotes.map((c) => c.value || '?').join(' × ')} mm`);
  ecrire('propos', `v${__VERSION__}`);
}
$('formulaire').addEventListener('input', resumer);

const essayer = async (nom: string) => { const e = await agir('theme', { nom }); if (e) { etat.theme = e.theme; colorer(e.theme); vue.reglerPlateau(etat.reglages.plateau); } };
choix('theme').onchange = () => essayer(choix('theme').value);
$('annuler').onclick = () => boite.close();
let enregistre = false;
boite.onclose = () => { if (!enregistre && themeAvant && etat.theme?.nom !== themeAvant) essayer(themeAvant); enregistre = false; };
// Une valeur refusée dans une section repliée serait invisible : on déplie sa section.
$('formulaire').addEventListener('invalid', (e) => { (e.target as HTMLElement).closest('details')!.open = true; }, true);
$('formulaire').onsubmit = async (ev) => {
  ev.preventDefault();
  const valeurs: Reglages = {
    plateau: cotes.map((c) => +c.value) as Reglages['plateau'], densite: +champ('densite').value,
    panneaux: Object.fromEntries(PANNEAUX.map((n) => [n, { visible: champ(`${n}-visible`).checked, place: choix(`${n}-place`).value }])) as Reglages['panneaux'],
    outils: Object.fromEntries(OUTILS.map((n) => [n, champ(`outil-${n}`).checked])) as Reglages['outils'],
    theme: choix('theme').value, theme_aleatoire: champ('theme-aleatoire').checked, assemblage: champ('assemblage').checked,
  };
  const e = await agir('reglages', { valeurs });
  if (!e) return;
  enregistre = true; boite.close(); adopter(e);
};
$('exporter').onclick = async () => {
  const r = await agir('exporter', { etendue: choix('etendue').value, chemin: ouvert?.chemin }) as unknown as { copies: number; presents: number; nom: string } | null;
  if (!r) return;
  boite.close();
  avis(`${nombre(r.copies)} fichier${r.copies > 1 ? 's' : ''} exporté${r.copies > 1 ? 's' : ''} vers « ${r.nom} »${r.presents ? `, ${nombre(r.presents)} déjà à jour` : ''}.`);
};

// ---- Glisser-déposer
addEventListener('dragover', (e) => { e.preventDefault(); document.body.classList.add('depot'); });
addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('depot'); });
addEventListener('drop', async (e) => {
  e.preventDefault(); document.body.classList.remove('depot');
  const f = [...(e.dataTransfer?.files ?? [])].find((x) => /\.stl$/i.test(x.name));
  if (!f) return avis('Déposez un fichier STL.');
  lecture++; if (assemblage) finirAssemblage();
  try { montrer(await f.arrayBuffer(), { chemin: f.name, taille: f.size, modif: 0 }, false); } catch { avis(`« ${f.name} » n’a pas pu être lu.`); }
});

window.atelier = { changement, ouvrir: (f) => { ouvrir(f); }, parametres };
$('version').textContent = `v${__VERSION__}`; $('barre').hidden = integre;       // la fenêtre Linux a sa propre barre de titre
declare const __VERSION__: string;

(async () => {
  if (integre) { const e = await agir('etat', { version: __VERSION__ }); if (e) { etat = e; if (e.ouvrir) ouvrir(e.ouvrir); } }
  else for (const b of document.querySelectorAll<HTMLButtonElement>('[data-action]')) b.disabled = true;
  $('accueil-dossier').hidden = !!etat.dossier;
  adopter(null);
})();
