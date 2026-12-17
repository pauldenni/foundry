---
name: release
description: Check a project is ready before it goes public or becomes hard to undo. Use before pushing a version tag, publishing a package, plugin or GitHub release, submitting to an app or plugin store, deploying to production, or running a production database migration. Also use when a store or reviewer rejects a release, to record the lesson.
---

# Release check

Find the thing that would embarrass the user after it ships.

1. **Read `.foundry/release.md`** if the project has one. Run every check in it. It holds
   lessons from earlier releases, so it outranks the generic list below.
2. **Check the basics:**
   - The working tree is clean and the release commit is what the user thinks it is.
   - Tests and the production build pass now, not earlier in the session.
   - Every place that states the version agrees, including the tag.
   - The changelog or release notes match what actually changed.
   - No secrets, debug output or stray files are in what ships.
3. **Check what this kind of project needs:**
   - **Obsidian plugin:** `manifest.json`, `package.json` and `versions.json` agree. The tag
     is the bare version with no `v`. Every Obsidian API used exists in `minAppVersion`:
     compare the `@since` tags in `node_modules/obsidian/obsidian.d.ts` with it, since
     reviewers reject mismatches. `main.js`, `manifest.json` and any `styles.css` are attached.
   - **iOS app:** the version and build number increased, it builds in Release, and new
     permissions have usage descriptions.
   - **Web app with a database:** migrations work with the currently deployed code, have a way
     back, and don't lock or rewrite large tables. New environment variables exist in production.
   - **Package:** inspect the packed contents, and confirm breaking changes bump the major version.
4. **Report** in a line or two: ready, or what blocks it. Fix anything clear and within the
   release. Ask before anything else.

A passing check is not permission to release. Go ahead only if the user asked for this
release.

## Learning from a rejection

When a release is rejected or breaks something, fix it, then add one checkable line to
`.foundry/release.md` so it can't happen twice. Write a check, not a story: "Every Obsidian
API used has `@since` at or below `minAppVersion`."
