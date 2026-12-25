# Security policy

BETH Mod Manager unpacks archives downloaded from the internet and places files in
your game folder, so we take reports about it seriously.

## Supported versions

The app has no numbered releases yet. Fixes go into the `main` branch, and the
README's [Updating the app](README.md#updating-the-app) section shows how to get them.
Only the latest `main` is supported.

## Reporting a vulnerability

**Please don't open a public issue for a security problem.** Report it privately:

1. Go to this repository's page on GitHub.
2. Open the **Security** tab and choose **Report a vulnerability**.
3. Describe the problem, how to reproduce it (a small example mod archive helps), and
   what an attacker could do with it.

Only the maintainers can read these reports.

Examples of what we want to hear about:

* a mod archive, FOMOD installer or plugin file that makes the app write, link, change
  or delete anything outside the game's folder and the app's own folders;
* anything that makes the app change or delete a file it didn't create;
* a way to run commands through a mod's file names, a Lutris config or the link check;
* problems in `install.sh`.

## What happens next

* We aim to reply within 7 days.
* We'll tell you whether we can reproduce the problem and when a fix is likely.
* We fix confirmed problems in private, then publish the fix and credit you if you
  wish.
* Please give us 90 days, or until a fix is out, before you talk about it publicly.
