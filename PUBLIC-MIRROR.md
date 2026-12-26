# Publication boundary

This repository has its own Git history. Each update contains a reviewed, explicit list of reusable files. The publisher checks for credentials, encrypted values, internal identifiers, network addresses, links and changes since review. A second job rebuilds the snapshot and checks its SHA-256 digest before a fast-forward push.

The mirror does not receive live application overlays, operator playbooks, deployment credentials, inventory or source commit messages. It is not a deployment source. Keep local changes in a fork. A future snapshot can remove files from the mirror.

Report suspected leaks privately to the maintainers and rotate affected credentials. Removing a file cannot remove an earlier public commit.
