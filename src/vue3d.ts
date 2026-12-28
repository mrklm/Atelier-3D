import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { mesurer, type Mesures } from './maillage.ts';

export type Vue = 'iso' | 'face' | 'dessus' | 'dessous' | 'droite' | 'arriere';
const DIRECTIONS: Record<Vue, [number, number, number]> = {
  iso: [-.75, -1, .75], face: [0, -1, 0], arriere: [0, 1, 0], droite: [1, 0, 0], dessus: [0, -.001, 1], dessous: [0, -.001, -1],
};
/** Couleurs des pièces d'un assemblage, dans l'ordre. */
export const TEINTES = ['#4c9bd4', '#e8a33b', '#5fb878', '#d4617f', '#9a7fd6', '#3fb8b0', '#c9c14a', '#b98563'];
const LIMITE_CONTOURS = 250_000;     // triangles

/** Scène en millimètres, Z vers le haut. L'image n'est recalculée que si quelque chose change. */
export class Vue3D {
  onDistance: (mm: number | null) => void = () => {};
  private rendu = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(35, 1, .1, 10000);
  private orbite: OrbitControls;
  private plan = new THREE.Plane(new THREE.Vector3(-1, 0, 0), 0);
  private matiere = new THREE.MeshStandardMaterial({ color: 0x4c9bd4, roughness: .62, metalness: .05 });
  private interieur = new THREE.MeshBasicMaterial({ color: 0xe8743b, side: THREE.BackSide });
  private trait = new THREE.LineBasicMaterial({ color: 0x10202c, transparent: true, opacity: .55 });
  private grille = 0x9aa5b0;
  private repereCouleur = 0xffffff;
  private piece = new THREE.Group();
  private plateau = new THREE.Group();
  private repere = new THREE.Group();
  private teintes: THREE.MeshStandardMaterial[] = [];     // une par pièce d'un assemblage
  private taille = new THREE.Vector3(50, 50, 50);
  private ecart = 0;
  private points: THREE.Vector3[] = [];
  private mesure = false;
  private prevu = false;
  private cadre: HTMLElement;

  constructor(cadre: HTMLElement) {
    this.cadre = cadre;
    this.rendu.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.rendu.localClippingEnabled = true;
    cadre.append(this.rendu.domElement);
    this.camera.up.set(0, 0, 1);
    this.orbite = new OrbitControls(this.camera, this.rendu.domElement);
    this.orbite.addEventListener('change', () => this.dessiner());
    const soleil = new THREE.DirectionalLight(0xffffff, 2.1); soleil.position.set(-.5, .8, 1);
    this.camera.add(soleil); this.scene.add(this.camera, new THREE.HemisphereLight(0xffffff, 0x8794a3, 1.5), this.piece, this.plateau, this.repere);
    new ResizeObserver(() => this.redimensionner()).observe(cadre);
    let depart = [0, 0];
    this.rendu.domElement.addEventListener('pointerdown', (e) => { depart = [e.clientX, e.clientY]; });
    this.rendu.domElement.addEventListener('pointerup', (e) => {
      if (this.mesure && e.button === 0 && Math.hypot(e.clientX - depart[0], e.clientY - depart[1]) < 5) this.pointer(e);
    });
    this.redimensionner(); this.vue('iso');
  }

  /** Affiche un STL, centré sur le plateau. Lève une erreur si le contenu n'est pas un STL lisible. */
  charger(contenu: ArrayBuffer, garderVue: boolean): Mesures { return this.poser([contenu], false, garderVue)[0]; }

  /** Affiche plusieurs STL à leur place les uns par rapport aux autres, chacun avec sa couleur (TEINTES). */
  assembler(contenus: ArrayBuffer[], garderVue: boolean): { pieces: Mesures[]; taille: [number, number, number] } {
    return { pieces: this.poser(contenus, true, garderVue), taille: this.taille.toArray() };
  }

  private poser(contenus: ArrayBuffer[], assemblage: boolean, garderVue: boolean): Mesures[] {
    const lus = contenus.map((contenu) => {
      const g = new STLLoader().parse(contenu), p = g.getAttribute('position');
      if (!p || p.count < 3) throw new Error('vide');
      const m = mesurer(p.array);
      if (!m.taille.every(Number.isFinite)) throw new Error('valeurs');
      return { g, m };
    });
    const boite = new THREE.Box3();
    for (const { m } of lus) { const bas = new THREE.Vector3(...m.min); boite.expandByPoint(bas).expandByPoint(bas.clone().add(new THREE.Vector3(...m.taille))); }
    const centre = boite.getCenter(new THREE.Vector3()), contours = lus.reduce((n, { m }) => n + m.triangles, 0) <= LIMITE_CONTOURS;
    this.vider(this.piece); this.effacerMesure();
    this.teintes.forEach((t) => t.dispose());
    this.teintes = !assemblage ? [] : lus.map((_l, i) => { const t = this.matiere.clone(); t.color.set(TEINTES[i % TEINTES.length]); return t; });
    lus.forEach(({ g, m }, i) => {
      g.translate(-centre.x, -centre.y, -boite.min.z); g.computeVertexNormals();
      const groupe = new THREE.Group();
      groupe.userData.centre = new THREE.Vector3(...m.min).addScaledVector(new THREE.Vector3(...m.taille), .5).sub(new THREE.Vector3(centre.x, centre.y, boite.min.z));
      groupe.add(new THREE.Mesh(g, this.teintes[i] ?? this.matiere), new THREE.Mesh(g, this.interieur));
      if (contours) groupe.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 28), this.trait));
      this.piece.add(groupe);
    });
    boite.getSize(this.taille);
    if (!assemblage) this.ecart = 0;
    this.placer();
    if (!garderVue) this.vue('iso');
    this.dessiner();
    return lus.map(({ m }) => m);
  }

  /** Écarte les pièces d'un assemblage : 0 (montées) à 1. */
  ecarter(part: number) { this.ecart = part; this.effacerMesure(); this.placer(); this.dessiner(); }

  /** Chaque pièce s'éloigne du centre ; rien ne passe sous le plateau. */
  private placer() { for (const g of this.piece.children) g.position.copy(g.userData.centre as THREE.Vector3).multiplyScalar(this.ecart); }

  /** Encombrement, pièces écartées comprises. */
  private etendue() { return this.taille.clone().multiplyScalar(1 + this.ecart); }

  fermer() { this.vider(this.piece); this.effacerMesure(); this.dessiner(); }

  /** Couleurs du thème (voir linux/themes.py). Le plateau est redessiné à part, par reglerPlateau. */
  colorer(p: Record<string, string>) {
    this.matiere.color.set(p.piece); this.interieur.color.set(p.interieur); this.trait.color.set(p.contour);
    this.grille = new THREE.Color(p['sur-fond']).getHex(); this.repereCouleur = new THREE.Color(p.contour).getHex();
    this.effacerMesure(); this.dessiner();
  }

  contours(oui: boolean) { this.trait.visible = oui; this.dessiner(); }

  reglerPlateau([x, y]: readonly number[]) {
    this.vider(this.plateau);
    const lignes = (pas: number, opacite: number) => {
      const s: number[] = [];
      for (let i = -Math.floor(x / 2 / pas); i * pas <= x / 2; i++) s.push(i * pas, -y / 2, 0, i * pas, y / 2, 0);
      for (let i = -Math.floor(y / 2 / pas); i * pas <= y / 2; i++) s.push(-x / 2, i * pas, 0, x / 2, i * pas, 0);
      s.push(-x / 2, -y / 2, 0, x / 2, -y / 2, 0, x / 2, -y / 2, 0, x / 2, y / 2, 0, x / 2, y / 2, 0, -x / 2, y / 2, 0, -x / 2, y / 2, 0, -x / 2, -y / 2, 0);
      const g = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(s, 3));
      this.plateau.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: this.grille, transparent: true, opacity: opacite })));
    };
    lignes(10, .22); lignes(50, .5);
    this.plateau.position.z = -.05;
    this.dessiner();
  }

  montrerPlateau(oui: boolean) { this.plateau.visible = oui; this.dessiner(); }

  vue(v: Vue) {
    const taille = this.etendue(), rayon = Math.max(taille.length() / 2, 2), c = new THREE.Vector3(0, 0, taille.z / 2);
    const angle = THREE.MathUtils.degToRad(this.camera.fov / 2), d = 1.12 * rayon / Math.sin(Math.atan(Math.tan(angle) * Math.min(1, this.camera.aspect)));
    this.orbite.target.copy(c);
    this.camera.position.copy(c).addScaledVector(new THREE.Vector3(...DIRECTIONS[v]).normalize(), d);
    this.camera.near = Math.max(rayon / 100, .05); this.camera.far = d * 6 + 2000; this.camera.updateProjectionMatrix();
    this.orbite.update(); this.dessiner();
  }

  /** axe : null pour la pièce entière ; part : 0 à 1. Renvoie la position de la coupe en mm depuis le bord. */
  couper(axe: 'x' | 'y' | 'z' | null, part = .5): number {
    const plans = axe ? [this.plan] : [];
    for (const m of [this.matiere, this.interieur, this.trait, ...this.teintes]) if ((m.clippingPlanes?.length ?? 0) !== plans.length) { m.clippingPlanes = plans; m.needsUpdate = true; }
    let mm = 0; const taille = this.etendue();
    if (axe) {
      mm = part * taille[axe];
      this.plan.normal.set(0, 0, 0)[axe] = axe === 'y' ? 1 : -1;       // on garde le côté opposé à celui qu'on regarde
      const depart = axe === 'z' ? 0 : -taille[axe] / 2;
      this.plan.constant = axe === 'y' ? -(depart + mm) : depart + mm;
    }
    this.dessiner(); return mm;
  }

  mesurerPoints(oui: boolean) { this.mesure = oui; this.cadre.classList.toggle('viseur', oui); this.effacerMesure(); this.dessiner(); }

  private pointer(e: PointerEvent) {
    const r = this.rendu.domElement.getBoundingClientRect(), rayon = new THREE.Raycaster(), solides = this.piece.children.map((g) => g.children[0]);
    rayon.setFromCamera(new THREE.Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), this.camera);
    const coupe = this.matiere.clippingPlanes?.[0];
    const touche = rayon.intersectObjects(solides, false).find((t) => !coupe || coupe.distanceToPoint(t.point) >= 0);
    if (!touche) return;
    if (this.points.length === 2) this.effacerMesure();
    this.points.push(this.accrocher(touche, r));
    const bille = new THREE.Mesh(new THREE.SphereGeometry(Math.max(this.taille.length() / 160, .15), 16, 12), new THREE.MeshBasicMaterial({ color: this.repereCouleur, depthTest: false }));
    bille.position.copy(this.points.at(-1)!); bille.renderOrder = 2; this.repere.add(bille);
    if (this.points.length === 2) {
      const g = new THREE.BufferGeometry().setFromPoints(this.points), l = new THREE.Line(g, new THREE.LineBasicMaterial({ color: this.repereCouleur, depthTest: false }));
      l.renderOrder = 2; this.repere.add(l); this.onDistance(this.points[0].distanceTo(this.points[1]));
    } else this.onDistance(null);
    this.dessiner();
  }

  /** Le point s'aimante au sommet du triangle s'il est à moins de 9 pixels. */
  private accrocher(t: THREE.Intersection, r: DOMRect): THREE.Vector3 {
    const p = ((t.object as THREE.Mesh).geometry as THREE.BufferGeometry).getAttribute('position'), f = t.face!;
    const ecran = (v: THREE.Vector3) => { const q = v.clone().project(this.camera); return new THREE.Vector2(q.x * r.width / 2, q.y * r.height / 2); };
    let mieux = t.point.clone(), ecart = 9; const ici = ecran(t.point);
    for (const i of [f.a, f.b, f.c]) { const v = new THREE.Vector3().fromBufferAttribute(p, i).applyMatrix4(t.object.matrixWorld), d = ecran(v).distanceTo(ici); if (d < ecart) { ecart = d; mieux = v; } }
    return mieux;
  }

  private effacerMesure() { this.points = []; this.vider(this.repere); this.onDistance(null); }

  private vider(g: THREE.Group) {
    g.traverse((o) => {
      (o as THREE.Mesh).geometry?.dispose();
      const m = (o as THREE.Mesh).material as THREE.Material; if (g !== this.piece) m?.dispose();
    });
    g.clear();
  }

  private redimensionner() {
    const l = this.cadre.clientWidth || 1, h = this.cadre.clientHeight || 1;
    this.rendu.setSize(l, h); this.camera.aspect = l / h; this.camera.updateProjectionMatrix(); this.dessiner();
  }

  private dessiner() {
    if (this.prevu) return;
    this.prevu = true; requestAnimationFrame(() => { this.prevu = false; this.rendu.render(this.scene, this.camera); });
  }
}
