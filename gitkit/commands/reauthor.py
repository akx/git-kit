import os
import subprocess
from email.utils import parseaddr
from shlex import quote

import click

from gitkit.util.refs import get_main_branch
from gitkit.util.shell import get_output


@click.command()
@click.argument("identity")
@click.option(
    "--base",
    help="Rewrite commits after this ref. Defaults to the merge base with origin's main branch.",
)
def reauthor(identity, base):
    """Set the author and committer of the current branch's commits, keeping their dates."""
    name, email = parseaddr(identity)
    if not (name and email):
        raise click.UsageError(f"Identity must look like 'Name <email>', not {identity!r}")
    if not base:
        base = get_output(["git", "merge-base", "HEAD", f"origin/{get_main_branch()}"])
    # The committer date is set from each commit's author date, so the author date stays.
    amend = (
        'GIT_COMMITTER_DATE="$(git log -1 --format=%aD)" '
        "git commit --amend --allow-empty --no-edit --quiet --no-verify "
        f"--author={quote(f'{name} <{email}>')}"
    )
    env = {**os.environ, "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}
    subprocess.run(["git", "rebase", "--quiet", base, "--exec", amend], env=env, check=True)
    count = int(get_output(["git", "rev-list", "--count", f"{base}..HEAD"]))
    click.echo(f"{count} commit{'' if count == 1 else 's'} rewritten.")
