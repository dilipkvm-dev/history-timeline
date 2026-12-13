# Turning on branch protection for `main` (from a phone browser)

Branch protection makes GitHub refuse to merge a pull request into `main` until the CI
check ("Backend tests") has passed. It also stops anyone pushing straight to `main`.

**Before you start:** the CI check must have run at least once (for example on the `t9-ci`
pull request). GitHub only lets you pick a check it has already seen.

You need to be the owner (or an admin) of the repository.

## Steps

1. Open <https://github.com/dilipkvm-dev/history-timeline> in your phone's browser and
   sign in.
2. GitHub's phone layout hides the **Settings** tab. Open the browser menu (⋮ in Chrome,
   **aA** or the share menu in Safari) and choose **Request Desktop Site** / **Desktop site**.
   The page reloads in the desktop layout; zoom in with two fingers where needed.
   (Shortcut: go straight to
   <https://github.com/dilipkvm-dev/history-timeline/settings/branches> with desktop site on.)
3. Tap **Settings** (the gear icon in the row of tabs under the repository name; you may
   need to scroll that row sideways).
4. In the left-hand menu, under **Code and automation**, tap **Branches**.
5. Tap **Add classic branch protection rule**. (If you only see **Add branch ruleset**, see
   "If GitHub shows rulesets" below.)
6. In **Branch name pattern**, type `main`.
7. Tick **Require a pull request before merging**.
   - A sub-option **Require approvals** appears, ticked, set to 1. As you are the only
     person on the project, **untick Require approvals**, otherwise you could never merge
     your own pull requests (GitHub doesn't let you approve your own).
8. Tick **Require status checks to pass before merging**.
   - Tick **Require branches to be up to date before merging**.
   - In the search box that appears, type `Backend tests` and tap it in the list so it is
     added under "Status checks that are required".
9. Optional but recommended: tick **Do not allow bypassing the above settings**, so the
   rules apply to admins (you) too.
10. Scroll to the bottom and tap **Create**. GitHub may ask for your password or a
    two-factor code.
11. Switch your browser back to the mobile site if you like (same menu as step 2).

## How to check it worked

- Open any open pull request. Near the bottom, the merge box should list **Backend tests**
  as a required check. While it is running or has failed, the **Merge pull request** button
  is greyed out and says merging is blocked.
- **Settings → Branches** now shows a rule for `main`.

## If GitHub shows rulesets instead

Newer accounts sometimes only offer **rulesets**. They do the same job:

1. **Settings → Rules → Rulesets → New ruleset → New branch ruleset**.
2. **Ruleset name:** `protect main`. **Enforcement status:** **Active**.
3. **Target branches → Add target → Include default branch**.
4. Tick **Require a pull request before merging** (set required approvals to 0).
5. Tick **Require status checks to pass**, then **Add checks**, type `Backend tests` and
   select it. Also tick **Require branches to be up to date before merging**.
6. Leave **Block force pushes** and **Restrict deletions** ticked.
7. Tap **Create**.
