# ADR 0022 – Jeu d'évaluation rejouable et ancrage strict des sections de sécurité

## Contexte
- N-16 : le jeu d'évaluation doit être rejouable après chaque changement de modèle. N-17 : zéro allergie
  ou médicament inventé, négation incluse.
- Le premier cas adverse écrit pour le jalon 7 a montré une lacune : une section « Medications » contenant
  une phrase correctement citée et un médicament ajouté (« Warfarin 5 mg ») passait le contrôle d'ancrage.

## Décision
1. Un seul jeu, `backend/eval/cases.json`, deux rejeux : hors ligne (`test_eval_set.py`, sorties adverses
   scriptées, à chaque CI) et sur le modèle réel (`test_live_gemini_evaluation.py`, job `evaluation`).
2. Sections de niveau SAFETY : tout mot significatif (4 lettres ou plus) du contenu doit figurer dans les
   citations retrouvées dans les sources, sinon la section devient « Not provided » (`unsupported_term`).
   Une paraphrase légitime peut être refusée : la direction d'erreur est la plus sûre (S-02).
3. Le rapport d'évaluation (durées, résultats) est produit par le job et publié en artefact ;
   `docs/mesures/` conserve les mesures datées.

## Conséquences
Un faux « Not provided » demande une saisie du clinicien ; une invention est impossible à approuver sans
relecture. Le jeu s'étend en ajoutant un objet JSON, sans toucher au code.
