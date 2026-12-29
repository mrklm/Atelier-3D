// Dialogue avec la fenêtre Linux (linux/atelier3d.py). Dans un simple navigateur, seul le glisser-déposer fonctionne.
export interface Fichier { chemin: string; taille: number; modif: number }
export type Place = 'gauche' | 'droite' | 'haut' | 'bas';
export interface Panneau { visible: boolean; place: Place }
export interface Reglages {
  plateau: [number, number, number]; densite: number;
  panneaux: Record<'arbre' | 'terminal' | 'agent', Panneau>;
  outils: Record<'vues' | 'coupe' | 'mesure', boolean>;
  theme: string; theme_aleatoire: boolean;
  assemblage: boolean;      // cases à cocher dans la liste
}
export interface Theme { nom: string; palette: Record<string, string> }
export interface Etat { dossier: string | null; nom: string | null; fichiers: Fichier[]; reglages: Reglages; theme?: Theme; themes?: string[]; ouvrir?: Fichier }
type Reponse<T> = T & { erreur?: string; annule?: boolean };

interface Canal { postMessage(texte: string): Promise<string> }
declare global {
  interface Window { webkit?: { messageHandlers?: { atelier?: Canal } }; atelier?: { changement(e: Etat): void; ouvrir(f: Fichier): void; parametres(): void } }
}

const canal = window.webkit?.messageHandlers?.atelier;
export const integre = !!canal;

export async function demander<T = Etat>(op: string, valeurs: object = {}): Promise<Reponse<T>> {
  if (!canal) return { erreur: 'Cette action demande l’application Atelier 3D.' } as Reponse<T>;
  try { return JSON.parse(await canal.postMessage(JSON.stringify({ op, ...valeurs }))); }
  catch { return { erreur: 'L’application ne répond pas.' } as Reponse<T>; }
}

export async function lireStl(f: Fichier): Promise<ArrayBuffer> {
  const r = await fetch(`/_stl?chemin=${encodeURIComponent(f.chemin)}&v=${f.modif}`);
  if (!r.ok && r.status !== 0) throw new Error('lecture');
  return r.arrayBuffer();
}
