#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="search-engine-microservice"
GITHUB_USER="YOUR_GITHUB_USERNAME"
REPO_NAME="search-engine-microservice"
REMOTE_URL="https://github.com/${GITHUB_USER}/${REPO_NAME}.git"
# Or SSH: REMOTE_URL="git@github.com:${GITHUB_USER}/${REPO_NAME}.git"

# 1. Create folder structure and empty files first
mkdir -p "${PROJECT_DIR}/logs" "${PROJECT_DIR}/tests"
: > "${PROJECT_DIR}/.gitignore"
: > "${PROJECT_DIR}/service.py"
: > "${PROJECT_DIR}/candidate_a_precomputed_keys.py"
: > "${PROJECT_DIR}/candidate_b_inverted_index.py"
: > "${PROJECT_DIR}/benchmark.py"
: > "${PROJECT_DIR}/DECISION.md"
: > "${PROJECT_DIR}/logs/.gitkeep"
: > "${PROJECT_DIR}/tests/test_search_engines.py"

# 2. Add minimal .gitignore so logs/pycache don't pollute commits
cat <<'EOF' > "${PROJECT_DIR}/.gitignore"
__pycache__/
*.py[cod]
.pytest_cache/
logs/*.log
EOF

# 3. Initialize Git repo and push initial empty-file structure to GitHub
cd "${PROJECT_DIR}"
git init -b main
git add .
git commit -m "Initialize search-engine-microservice file structure"

if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "${REMOTE_URL}"
fi

git push -u origin main