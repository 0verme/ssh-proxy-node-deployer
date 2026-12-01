# Loading a complete revision

Choose the repository and revision with the operator. Resolve a branch or tag once to its full 40-character commit. Record that commit and the package root for the life of the task. The commands below take place on the operator's device, outside the VPS. Git and Python 3.9+ are required for the local verifier. Use a new, empty destination on the same filesystem as the intended installation.

```sh
SOURCE=https://github.com/0verme/ssh-proxy-node-deployer.git
PIN=$(git ls-remote --exit-code "$SOURCE" refs/heads/main | cut -f1)
git -c core.autocrlf=false clone --no-checkout "$SOURCE" candidate
git -C candidate checkout --detach "$PIN"
python3 -IB candidate/tools/check_package.py "$PIN"
```

Each command must succeed before continuing. For a reviewed release or commit, supply its trusted full commit as PIN instead. A pin establishes byte identity with the chosen source. Review source provenance before executing bundled code. For an untrusted or locally modified installation, use a separate known-good verifier or verify the checkout against the trusted Git tree before executing it.

- **Temporary execution.** Give the agent the absolute path to the verified checkout's SKILL.md. Resolve Markdown links relative to the containing file and run helper commands relative to the checkout root. Leave this checkout at the selected commit for the whole task. An additional session may use a different checkout.
- **Persistent discovery.** Use a platform that supports complete local Skill folders. Move the verified candidate directory as a unit to an unused `<platform skill root>/ssh-proxy-node-deployer`. Keep its Git metadata. Verify again at the installed path, refresh the platform's skill inventory and check that its resolved entry points there. Record the platform, path and commit. A copy into a fixture skill root proves the file layout only. If the platform imports only the Markdown body, use temporary reading.
- **Update.** Prepare and verify the new commit in another directory. End or retain separate old-version sessions before switching the installed path. Check the installed tree using the old pin and `git status --porcelain --untracked-files=all`; inspect local or ignored files and preserve user edits. If Git flags a legacy mixed-line-ending LICENSE or SVG, compare its raw bytes with the old commit and keep the original folder regardless. With the platform idle, move the entire old folder to a new backup path outside discovery, then move the verified new folder into the vacant slot. Use same-filesystem directory renames, avoiding merge/copy-over. Verify at the final path and refresh discovery. If the switch is interrupted or verification fails, move the failed candidate aside and restore the old directory to the empty slot. Never update individual files in an active session.
- **Read-only chat or web reader.** Use the immutable GitHub tree at `https://github.com/0verme/ssh-proxy-node-deployer/tree/<full-commit>`. For each relative reference open its path at the same commit. A missing file or unverifiable revision blocks that topic. Explain the plan from the available material and mark execution NOT RUN. A reader fetching only SKILL.md has not installed a Skill or verified the host.
- **Execution capability.** The Linux host helpers need the probes listed in [helper-usage.md](helper-usage.md). Private publication is implemented for Linux and macOS. Run local-generation steps only on a device with verified privacy and filesystem support. A cloud runner needs its own direct SSH path, authentication and safe output. A Windows reader or a Muse UI session has no implied access to local aliases, a secure TTY, native private I/O or persistent discovery.
