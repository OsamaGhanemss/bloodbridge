#!/usr/bin/env sh
# Repository settings of PMP 14.2. Run once by the repository owner, after `gh auth login`.
#   sh ops/github_setup.sh <github-username> [<github-username> ...]
# Invites the given people with write access and protects main.
set -eu
REPO=OsamaGhanemss/bloodbridge

for PERSON in "$@"; do
  gh api -X PUT "repos/$REPO/collaborators/$PERSON" -f permission=push --silent
  echo "Invited $PERSON (they must accept the e-mail)"
done

gh api -X PUT "repos/$REPO/branches/main/protection" --input - --silent <<'JSON'
{
  "required_status_checks": {"strict": true, "contexts": ["backend", "frontend", "compose-validate"]},
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 1},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
echo "main is protected: pull request, 1 approval and green CI are required"
