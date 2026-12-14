Discussion : Construire l'agent qui dit non · Checklist : n°3 · SHA : voir PR n°2 (tête = dernier commit de claude/auto-merge-v1)

- [x] Inventaire/réutilisation : règle 8 + idée merge-steward (gate = CI verte sur la tête exacte) ; rien copié, 0 jeton.
- [x] Rouge puis vert : 5 paires de commits (decision, relecture 1, allowlist, relecture 3) ; 82 tests, 0 échec (mesuré).
- [x] Mutations : keep, head, allowlist, suffixes docs : tests tombent.
- [x] Relectures : 4 tours. T1 REVISE (renames, head). T2 REVISE (denylist). T3 REVISE (pytest dans docs/, préfixes). T4 SHIP sur la tête exacte 1c08942.
- [ ] CI verte sur la tête finale : voir PR n°2.
- [ ] Fusion de la PR n°2 : manuelle (touche règles de fusion).
- [ ] PR de démo qui fusionne seule : après la fusion de n°2 (workflow_run ne tourne que depuis main).
- [ ] Allow auto-merge + check obligatoire sur main : proxy refuse (403 réglages). Un clic Simon : Settings > General > Allow auto-merge.

Alertes
- [ ] Réglages dépôt non modifiables par la session.
- [x] Contournements trouvés et corrigés (rename, head, denylist, docs exécutable).

Leçon : liste blanche exacte, jamais préfixes ni liste noire.

Avancement 3/6
