#!/usr/bin/env bash

set -euo pipefail

echo "Starting GitOps release preparation"

# Проверка идентификатора коммита
[[ "$GITHUB_SHA" =~ ^[0-9a-f]{40}$ ]]
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]

VERSION="sha-${GITHUB_SHA}"

# Настройка Git
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

# Проверка существования ветки GitOps
parents=()

remote=$(git ls-remote origin refs/heads/gitops)

if [[ -n "$remote" ]]; then

    git fetch --no-tags origin refs/heads/gitops

    previous=$(git rev-parse FETCH_HEAD)

    git show "$previous:release.txt" |
        grep -Ex '[0-9a-f]{40}' > /dev/null

    parents=(-p "$previous")

fi

# Защита от публикации устаревшей сборки
LATEST_SHA=$(git ls-remote origin refs/heads/main | cut -f1)

if [[ "$LATEST_SHA" != "$GITHUB_SHA" ]]; then
    echo "A newer commit exists in main"
    exit 1
fi

# Обновление версий образов
for ENVIRONMENT in staging production; do

    echo "Updating $ENVIRONMENT"

    FILE="kubernetes/$ENVIRONMENT/kustomization.yaml"

    test "$(grep -Ec '^    newTag: sha-[0-9a-f]{40}[[:space:]]*$' "$FILE")" = 2

    sed -Ei \
      "s/^    newTag: sha-[0-9a-f]{40}[[:space:]]*$/    newTag: $VERSION/" \
      "$FILE"

    # Проверка сборки Kubernetes-манифестов
    kubectl kustomize "kubernetes/$ENVIRONMENT" \
      > "$RUNNER_TEMP/$ENVIRONMENT.yaml"

    for COMPONENT in backend frontend; do

        grep -F \
          "image: ghcr.io/iilegol/credit-scoring-$COMPONENT:$VERSION" \
          "$RUNNER_TEMP/$ENVIRONMENT.yaml"

    done

    echo "$ENVIRONMENT configuration validated"

done

# Сохранение информации о версии
printf '%s\n' "$GITHUB_SHA" > release.txt

# Формирование отдельного Git-индекса
export GIT_INDEX_FILE="$RUNNER_TEMP/release.index"

git read-tree --empty

git add -f \
    release.txt \
    kubernetes/base \
    kubernetes/staging \
    kubernetes/production \
    kubernetes/monitoring

# Создание коммита GitOps
TREE=$(git write-tree)

COMMIT=$(git commit-tree "$TREE" "${parents[@]}" \
    -m "Deploy release $GITHUB_SHA")

# Публикация в отдельную ветку
git push origin "$COMMIT:refs/heads/gitops"

echo "GitOps release published successfully"

# Результат выполнения в GitHub Actions
echo "## GitOps release" >> "$GITHUB_STEP_SUMMARY"
echo "Version: $VERSION" >> "$GITHUB_STEP_SUMMARY"
echo "Branch: gitops" >> "$GITHUB_STEP_SUMMARY"
echo "Commit: $COMMIT" >> "$GITHUB_STEP_SUMMARY"