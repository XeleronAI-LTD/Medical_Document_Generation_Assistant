# Contrôles techniques HIPAA reliés aux exigences (N-09)

XeleronIA est conçu pour respecter les exigences techniques de HIPAA et du RGPD. Aucune déclaration de
conformité formelle n'est faite : aucun audit n'a eu lieu. Ce document relie chacun des cinq contrôles
techniques à des exigences du SRS, chacune couverte par des tests automatiques.

| Contrôle technique | Exigences | Mise en œuvre | Tests |
|---|---|---|---|
| Accès | F-02, F-25, N-04 | Rôle vérifié sur chaque route ; accès aux données uniquement par la couche filtrée par auteur ; un autre clinicien ne voit pas l'existence du document. | `test_f02_roles.py`, `test_f25_author_scope.py`, `test_review_jalon5.py::test_F25_*` |
| Audit | F-20, F-21, N-10 | Journal en ajout seul, garanti par les droits PostgreSQL ; événements de génération, revue, approbation, export, suppression ; audit sans donnée patient, conservé 1 an. | `test_f21_audit.py`, `test_review_jalon5.py::test_F20_*`, `test_export_jalon6.py` |
| Intégrité | F-14, F-16, F-17, F-21 | Versions immuables, verrou optimiste, document approuvé figé avec instantané des coordonnées de la clinique ; audit non modifiable. | `test_review_jalon5.py::test_F14_*`, `test_F16_*`, `test_F17_*` |
| Authentification | F-01, N-04 | OIDC (PKCE) avec TOTP obligatoire ; l'API vérifie la signature du jeton et le niveau `acr`. | `test_f01_authentication.py`, `scripts/mfa_login_check.py` (CI) |
| Transmission | N-05, N-06 | TLS et HSTS par Caddy ; jeton en mémoire, aucun cookie de session ; `/api/metrics` non exposé. | `test_n11_failure_cases.py::test_N05_*`, e2e `security.spec.ts` |

## Écarts connus (limites)

- **L-04** : la consultation d'un document n'est pas tracée par l'audit simple (seuls génération, revue,
  approbation, export et suppression le sont). Écart avec HIPAA, accepté au MVP.
- **L-04 (accès d'urgence)** : la procédure d'accès d'urgence est à documenter par l'exploitant et n'est pas
  développée au MVP. Procédure minimale proposée : l'administrateur de l'hôte lit la base avec le compte
  propriétaire, l'accès est consigné hors application, puis revu.
- **L-08** : la provenance n'est pas imprimée dans le PDF exporté ; elle est disponible en revue et dans le
  rapport de provenance séparé.
