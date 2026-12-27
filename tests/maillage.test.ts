import assert from 'node:assert/strict';
import test from 'node:test';
import { mesurer, tient } from '../src/maillage.ts';

const S = [[0, 0, 0], [10, 0, 0], [10, 20, 0], [0, 20, 0], [0, 0, 5], [10, 0, 5], [10, 20, 5], [0, 20, 5]];
const F = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]];
const pave = (d = 0) => F.flatMap((f) => f.flatMap((i) => S[i].map((v) => v + d)));

test('pavé : dimensions, volume, surface, fermé', () => {
  for (const d of [0, -37.5]) {
    const m = mesurer(pave(d));
    assert.deepEqual(m.taille, [10, 20, 5]); assert.ok(Math.abs(m.volume - 1000) < 1e-6); assert.ok(Math.abs(m.surface - 700) < 1e-6); assert.equal(m.ouvertes, 0); assert.equal(m.triangles, 12);
  }
});
test('un triangle manquant laisse trois arêtes ouvertes', () => assert.equal(mesurer(pave().slice(9)).ouvertes, 3));
test('plateau', () => { assert.ok(tient([10, 200, 5], [220, 100, 50])); assert.ok(!tient([230, 10, 5], [220, 220, 250])); assert.ok(!tient([10, 10, 260], [220, 220, 250])); });
