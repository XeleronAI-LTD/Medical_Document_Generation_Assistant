# ADR 0024 – Pipeline final : évaluation IA, DEV et PROD-démo

## Décision
- `evaluation.yml` : un seul job, trois entrées (manuelle, planifiée la nuit sans effet bloquant,
  appel par `deploy-prod-demo`). Le déploiement PROD-démo dépend de ce job : évaluation d'abord, puis
  approbation de l'environnement `prod-demo`, puis SSH.
- DEV : automatique sur `main` quand `DEV_DEPLOY_ENABLED=true` (hôte P13, toujours en attente).
- Quota Gemini : 6 cas, une génération chacun (deux appels au plus avec F-12), un run à la fois
  (`concurrency`), jamais sur pull request ; l'évaluation nocturne consomme donc au plus une douzaine
  d'appels par nuit.
- Le job `smoke` exécute les tests Playwright (`e2e/`) contre la pile Compose.
