// Mesures d'un maillage : triangles à la suite, 9 nombres chacun (x, y, z des trois sommets), en mm.
export interface Mesures {
  triangles: number; taille: [number, number, number]; min: [number, number, number];
  volume: number;            // mm³
  surface: number;           // mm²
  ouvertes: number | null;   // arêtes qui ne sont pas partagées par deux triangles ; null : pièce trop lourde pour ce contrôle
}

export const LIMITE_ARETES = 400_000;

export function mesurer(p: ArrayLike<number>): Mesures {
  const min: [number, number, number] = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  let volume = 0, surface = 0;
  for (let i = 0; i < p.length; i += 9) {
    for (let k = 0; k < 9; k++) { const a = k % 3, v = p[i + k]; if (v < min[a]) min[a] = v; if (v > max[a]) max[a] = v; }
    const ax = p[i], ay = p[i + 1], az = p[i + 2], bx = p[i + 3], by = p[i + 4], bz = p[i + 5], cx = p[i + 6], cy = p[i + 7], cz = p[i + 8];
    volume += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6;
    const ux = bx - ax, uy = by - ay, uz = bz - az, vx = cx - ax, vy = cy - ay, vz = cz - az;
    surface += Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2;
  }
  const triangles = p.length / 9;
  return {
    triangles, min, taille: [max[0] - min[0], max[1] - min[1], max[2] - min[2]],
    volume: Math.abs(volume), surface, ouvertes: triangles > LIMITE_ARETES ? null : aretesOuvertes(p),
  };
}

function aretesOuvertes(p: ArrayLike<number>): number {
  const sommets = new Map<string, number>(), aretes = new Map<number, number>();
  const sommet = (i: number) => {
    const c = `${Math.round(p[i] * 1e4)},${Math.round(p[i + 1] * 1e4)},${Math.round(p[i + 2] * 1e4)}`;
    let n = sommets.get(c); if (n === undefined) sommets.set(c, n = sommets.size); return n;
  };
  const N = p.length / 3 + 1;
  for (let i = 0; i < p.length; i += 9) {
    const s = [sommet(i), sommet(i + 3), sommet(i + 6)];
    if (s[0] === s[1] || s[1] === s[2] || s[0] === s[2]) continue;       // triangle aplati
    for (let k = 0; k < 3; k++) {
      const a = s[k], b = s[(k + 1) % 3], c = a < b ? a * N + b : b * N + a;
      aretes.set(c, (aretes.get(c) ?? 0) + 1);
    }
  }
  let n = 0; for (const v of aretes.values()) if (v % 2) n++;
  return n;
}

/** Vrai si la pièce tient sur le plateau, posée comme dans le fichier (quart de tour à plat permis). */
export function tient(t: readonly number[], plateau: readonly number[]): boolean {
  const [x, y, z] = t, [a, b, h] = plateau;
  return z <= h && ((x <= a && y <= b) || (y <= a && x <= b));
}

export const nombre = (v: number, d = 1) => v.toLocaleString('fr-FR', { maximumFractionDigits: d });
