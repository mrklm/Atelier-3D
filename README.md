# Atelier 3D

Visionneuse de fichiers STL pour l'impression 3D, avec un terminal intégré. Application Linux (GTK 3), interface en français.

## Fonctions

- Navigation dans un dossier de pièces et ses sous-dossiers, recherche, glisser-déposer.
- Vue 3D en millimètres : vues prédéfinies, coupe, mesure entre deux points, plateau de l'imprimante.
- Assemblage de plusieurs pièces dessinées dans le même repère, avec un curseur pour les écarter.
- Dimensions, volume, poids plein, contrôle du maillage et de la place sur le plateau.
- Mise à jour automatique dès qu'un fichier STL est créé ou modifié.
- Terminal et agent ([Claude Code](https://claude.com/claude-code), s'il est installé) dans la fenêtre. L'arborescence et ces deux panneaux se placent à gauche, à droite, en haut ou en bas.
- Export des fichiers STL vers un dossier : la pièce affichée, celles de son dossier, ou toutes.
- 16 thèmes de couleurs, fixes ou tirés au hasard au démarrage. Pour en ajouter : `linux/themes.py`.
- Ouverture de la pièce dans le logiciel de découpe associé aux fichiers STL (Cura, par exemple).

## Installation (Ubuntu 24.04)

```bash
sudo apt install python3-gi gir1.2-webkit2-4.1 gir1.2-vte-2.91
./linux/installer.sh
```

Node.js 22 ou plus récent est nécessaire pour construire l'interface. Relancez le script pour mettre à jour, ou ajoutez `--retirer` pour désinstaller.

## Développement

```bash
npm install
npm test
npm run build && python3 linux/atelier3d.py
```

- `src/` : interface en TypeScript ([three.js](https://threejs.org), licence MIT).
- `linux/` : fenêtre, terminal et accès aux fichiers, en Python.

La page n'accède pas directement au disque : la fenêtre ne lui transmet que les fichiers STL du dossier ouvert, ou ceux choisis par l'utilisateur.

## Licence

Le code d'Atelier 3D est placé sous licence **GNU GPL v3.0 uniquement** (GPL-3.0-only) : voir le fichier [`LICENSE`](./LICENSE). Les dépendances tierces conservent leurs licences respectives.

### 💡 Pourquoi ce projet est-il sous licence libre ?

Ce projet s'inscrit dans la philosophie du logiciel libre, promue par des associations comme [April](https://www.april.org/).

Le partage des connaissances et des outils est essentiel pour une société numérique plus juste et transparente.
