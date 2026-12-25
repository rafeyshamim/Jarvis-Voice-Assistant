#!/bin/sh
# Copy docs/wiki to the GitHub wiki.
# First time only: open https://github.com/rafeyshamim/Jarvis-Voice-Assistant/wiki
# and save any first page, because GitHub creates the wiki repository only then.
set -eu

wiki=https://github.com/rafeyshamim/Jarvis-Voice-Assistant.wiki.git
source=$(cd "$(dirname "$0")/wiki" && pwd)
name=$(git -C "$source" config user.name)
email=$(git -C "$source" config user.email)
work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT

if ! git clone --quiet "$wiki" "$work/wiki"; then
    echo "The wiki does not exist yet. Open this page, save a first page, then run me again:"
    echo "https://github.com/rafeyshamim/Jarvis-Voice-Assistant/wiki"
    exit 1
fi
cp "$source"/*.md "$work/wiki/"
# Wiki links have no .md at the end.
for page in "$work"/wiki/*.md; do
    sed -E 's/\]\(([A-Za-z-]+)\.md\)/](\1)/g' "$source/${page##*/}" > "$page"
done
cd "$work/wiki"
git add -A
if git diff --cached --quiet; then
    echo "The wiki is already up to date."
    exit 0
fi
git -c user.name="$name" -c user.email="$email" commit --quiet -m "Update wiki"
git push --quiet
echo "Wiki published."
