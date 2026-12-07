#!/usr/bin/env bash
# One-shot: create a fresh GitHub repo (only you as contributor) and deploy Vercel.
set -euo pipefail
cd "$(dirname "$0")"

export GIT_AUTHOR_NAME='Gor Arutiunian'
export GIT_AUTHOR_EMAIL='210405040+GorArutiunian@users.noreply.github.com'
export GIT_COMMITTER_NAME='Gor Arutiunian'
export GIT_COMMITTER_EMAIL='210405040+GorArutiunian@users.noreply.github.com'

DESC='CS246 Light Up (Akari) CSP solvers, interactive app, experiments, and final report'
HOME_URL='https://akari-csp-project.vercel.app'

echo "1) Log in to GitHub CLI (browser will open)..."
gh auth login -h github.com -p https -w

echo "2) Creating public repo GorArutiunian/akari-csp-project ..."
git branch -M main
git remote remove origin 2>/dev/null || true
gh repo create GorArutiunian/akari-csp-project \
  --public \
  --description "$DESC" \
  --homepage "$HOME_URL" \
  --source=. \
  --remote=origin \
  --push

git remote set-url origin git@github.com:GorArutiunian/akari-csp-project.git

echo "3) Contributors (should be only GorArutiunian):"
gh api repos/GorArutiunian/akari-csp-project/contributors --jq '.[].login'

echo "4) Deploying to Vercel..."
vercel --prod --yes

echo
echo "Done."
echo "GitHub: https://github.com/GorArutiunian/akari-csp-project"
echo "Live:   $HOME_URL"
