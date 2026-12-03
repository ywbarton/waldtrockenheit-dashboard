#!/usr/bin/env bash
# Publication robuste des fichiers generes par un workflow (runner auto-heberge).
#
# Usage : bash scripts/ci_commit_push.sh "message de commit" chemin1 [chemin2 ...]
#
# Pourquoi pas "commit local + git rebase -X theirs" : le dossier de travail du
# runner persiste entre les runs. Un commit local reste (push echoue, run
# interrompu) ou un index residuel pouvait etre rejoue plus tard par-dessus
# des fichiers plus recents, avec -X theirs qui donnait raison a la version
# perimee (cas du 03.12.2026 : historique Waldbrand, analyse d'harmonisation et
# page ecrases par un etat du 21-30.11).
#
# Ici, a CHAQUE tentative :
#   1. fetch + `git reset --mixed origin/main` : HEAD et index repartent de
#      l'etat distant le plus recent, les fichiers generes restent sur le disque
#      (aucun commit local ni fichier deja indexe ne survit) ;
#   2. seuls les chemins passes en arguments (ceux que CE workflow possede) sont
#      ajoutes, puis commites et pousses (fast-forward uniquement, jamais force).
# Si le push est refuse (quelqu'un a pousse entre-temps), on recommence a l'etape 1.
set -u

msg="$1"; shift
paths=("$@")

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"

for i in 1 2 3 4 5; do
  git fetch origin main || { echo "fetch echoue (tentative $i)"; sleep 5; continue; }
  git reset --mixed origin/main > /dev/null
  git add -- "${paths[@]}"
  if git diff --cached --quiet; then
    echo "Rien a publier."
    exit 0
  fi
  git commit -q -m "$msg"
  if git push origin HEAD:main; then
    echo "Push reussi (tentative $i)."
    exit 0
  fi
  echo "Tentative $i echouee -- nouvel essai."
  sleep $((RANDOM % 10 + 5))
done
echo "Publication impossible apres 5 tentatives." >&2
exit 1
