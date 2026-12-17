# Rapport LaTeX — RAG ENSAM Université

Fichier source : `rapport.tex` (rapport complet en français, avec diagrammes TikZ,
tableaux, extraits de code, annexes et résultats d'évaluation).

## Compilation

Avec `pdflatex` (à lancer deux fois pour la table des matières et les références) :

```bash
cd Rapport
pdflatex rapport.tex
pdflatex rapport.tex
```

Avec `latexmk` :

```bash
latexmk -pdf rapport.tex
```

Le PDF produit sera `Rapport/rapport.pdf`.

## Dépendances LaTeX

Paquets standard TeX Live : `inputenc`, `fontenc`, `babel` (français), `lmodern`,
`geometry`, `graphicx`, `xcolor`, `booktabs`, `longtable`, `array`, `enumitem`,
`listings`, `caption`, `float`, `amsmath`, `amssymb`, `fancyhdr`, `tikz`
(bibliothèques `arrows.meta`, `positioning`, `shapes.geometric`, `fit`, `calc`),
`hyperref`.
