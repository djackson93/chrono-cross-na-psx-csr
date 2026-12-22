# Working together: how your changes reach everyone else

**The one thing to know:** everything you do in the editor is saved **on your
own computer only**. Closing and reopening the editor keeps your changes,
but that is just your local copy. Nobody else sees anything until you send
it in as a **pull request** (PR) and it is merged. Refreshing the page never
shares anything, and neither does someone else's refresh.

## What gets saved where

| What you did | Where it is saved | How to share it |
|---|---|---|
| Named a room | `csr/editor_patches.json` | [Way 1 or Way 2](#sending-your-changes-in) |
| Saved a patch, turned a skip off, left a character untouched, turned the CSR off for a room | `csr/editor_patches.json` | [Way 1 or Way 2](#sending-your-changes-in) |
| Labelled a character or script | `csr/labels.json` | [Way 2](#way-2-a-personal-branch-for-anything) |
| Locked a tested room (`python -m csr.lock`) | `csr/locked.json` | [Way 2](#way-2-a-personal-branch-for-anything) |
| Worked out what an opcode does | `csr/knowledge.json` | [CONTRIBUTING-FINDINGS.md](CONTRIBUTING-FINDINGS.md) |
| Edited `csr/hand_patches.py`, or any other code or doc, by hand | that file | [Way 2 only](#way-2-a-personal-branch-for-anything) |
| Room pictures, your disc path, your Lua folder | `csr/editor/room_pics/`, `csr/editor/config.json` | **Not shared** (they come from your disc or are only yours) |

When `csr/editor_patches.json` or `csr/labels.json` has changes that are not
on GitHub yet, the editor shows **"You have local changes not yet pushed"** in the top bar,
with an **Open PR on GitHub** button.

## Before every session: get the latest

Someone else may have added names or patches since you last worked. Update
first, or you can overwrite their work when you send yours in:

```
git checkout main
git pull
```

Then **restart the editor** (close its window and double-click `Scene Editor.bat` again) so it loads the new names and patches.

## Sending your changes in

### Way 1: the button (no git needed, for names and editor patches)

1. Make your changes in the editor. The notice and the **Open PR on GitHub**
   button appear at the top.
2. Click **Open PR on GitHub**. This copies your whole
   `csr/editor_patches.json` to the clipboard and opens that file in GitHub's
   editor.
3. Click in the text box, press **Ctrl+A**, then **Ctrl+V**. Your version
   replaces the old text.
4. Click **Commit changes...**, choose **Create a new branch for this commit
   and start a pull request**, write a short message (for example
   "Name maps 10-30") and click **Propose changes**.
5. On the next page click **Create pull request**.

This replaces the entire file, so step "get the latest" above matters. After
creating the PR, open its **Files changed** tab. If you see red lines
removing names or patches you did not make, someone else's work got
overwritten: close the PR, pull, restart the editor and try again.

If the paste comes out blank, the copy failed. Open
`http://127.0.0.1:8765/api/edits_raw`, copy that text yourself and paste it
instead.

### Way 2: a personal branch (for anything)

A **branch** is your own copy of the project's history where you can make
changes without touching `main`. Use this for code, docs, `hand_patches.py`,
or whenever you want to handle git yourself.

Make the branch **before** you start editing, so your commit only contains
your own work:

```
git checkout main
git pull
git checkout -b yourname/what-you-are-doing      # e.g. dj/name-maps-10-30
```

Work in the editor or in your files as usual. When you are done:

```
git add csr/editor_patches.json                  # plus any other files you changed
git commit -m "Name maps 10-30"
git push -u origin yourname/what-you-are-doing
```

GitHub then shows a **Compare & pull request** banner on the repo page. Click
it, describe what you changed, and click **Create pull request**.

After it is merged:

```
git checkout main
git pull
git branch -d yourname/what-you-are-doing
```

## Handmade patches

There are two ways to make one, and they travel differently:

- **In the editor** (select a range, **Save patch**, write a note): it goes
  into `csr/editor_patches.json` and is shared exactly like names, with Way 1
  or Way 2. The note you type is what everyone sees next to the patch, so
  make it say what the scene is and what you skipped.
- **By hand in `csr/hand_patches.py`** ([MANUAL-EDITS.md](MANUAL-EDITS.md)):
  this is a code file, so use Way 2.

Before you open the PR for a patch:

1. **Build & send** and test it in BizHawk, entering the room fresh (a
   savestate made inside the room keeps the old script). See
   [TESTING.md](TESTING.md).
2. In the PR description, say which room, what the scene does now, and how
   you tested it.

To stay out of each other's way, **one person works on a room at a time**.
If you are about to start a room, say so in an issue or in the group chat
first. Two people patching the same room usually means one of the PRs will
conflict.

## Opcode findings

Not a PR in the same sense: use **Share a finding** in the editor (it opens a
GitHub issue) or see [CONTRIBUTING-FINDINGS.md](CONTRIBUTING-FINDINGS.md).

## Quick checklist

- [ ] `git pull` and restart the editor before you start
- [ ] Tested in BizHawk (for patches); locked once approved, and
      `csr/locked.json` pushed with the patch
- [ ] Sent in with the button, or with a branch and PR
- [ ] Checked **Files changed** on the PR shows only your changes
- [ ] After it is merged: `git pull` again
