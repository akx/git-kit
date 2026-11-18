from collections import namedtuple
from functools import reduce

import click

from gitkit.util.cli import croak, yorn
from gitkit.util.refs import get_main_branch
from gitkit.util.shell import get_lines, get_output, run
from gitkit.util.status import get_git_status


class AutofixupCommitInfo(
    namedtuple("_CommitInfo", ("commit", "author", "reldate", "subject")),
):
    @property
    def info(self):
        return " / ".join((self.author, self.reldate, self.subject))

    def __str__(self):
        return self.info


@click.command()
def autofixup():
    """
    Attempt to figure out a commit to fix up a set of changed files into.
    """
    changed, deleted = _autofixup_get_changed_files()

    afis_per_filename = [
        {afi.commit: afi for afi in get_file_autofixup_infos(filename)} for filename in changed
    ] + [
        {afi.commit: afi for afi in get_deleted_file_autofixup_infos(filename)}
        for filename in deleted
    ]

    # Reduce the list of commit->afi mappings to something that's common to all the changed files
    common_afis = reduce(
        lambda candidate_afis, file_afis: {
            commit: afi for (commit, afi) in candidate_afis.items() if commit in file_afis
        },
        afis_per_filename,
    )

    afis = list(common_afis.values())

    if not afis:
        return croak(
            f"Could not find any single commit that would have touched all of {changed + deleted}",
        )

    for i, log_line in enumerate(afis, 1):
        click.echo("".join((click.style(f"[{i:2d}] ", bold=True), log_line.info)))

    index = click.prompt(
        f"Choose a commit (1..{len(afis):d})",
        default=1,
        type=int,
        show_default=True,
    )
    afi = afis[index - 1]

    current_parent_commit = get_output(["git", "rev-parse", "HEAD"])

    if afi.commit == current_parent_commit:
        if yorn(
            f"Fixup onto {click.style(str(afi), bold=True)}? – looks like it's HEAD, so we can just amend. That okay?",
            default=True,
        ):
            run(["git", "commit", "--amend", "--no-edit"])
            return print("Amend done.")
        print("Okay, well, we can also fixup...")

    if yorn(f"Fixup onto {click.style(str(afi), bold=True)}?", default=True):
        run(["git", "commit", "--no-verify", "--fixup", afi.commit])
        main_branch = get_main_branch()
        return print(
            f"Fixup done. Remember to `git rebase -i {main_branch}` or whatever! :)",
        )
    print("No fixup.")


def _get_log_autofixup_infos(filename: str, *extra_args: str) -> list[AutofixupCommitInfo]:
    return [
        AutofixupCommitInfo(*log_line.split(";", 3))
        for log_line in get_lines(
            [
                "git",
                "log",
                *extra_args,
                "--format=format:%H;%an;%ar;%s",
                "--",
                f":/{filename}",
            ],
        )
    ]


def get_file_autofixup_infos(filename: str) -> list[AutofixupCommitInfo]:
    return _get_log_autofixup_infos(filename, "-n", "15")


def get_deleted_file_autofixup_infos(filename: str) -> list[AutofixupCommitInfo]:
    # For a deleted file, the only sensible fixup target is the commit that added it.
    adding = _get_log_autofixup_infos(filename, "-n", "1", "--diff-filter=A")
    if adding:
        later = get_output(
            ["git", "rev-list", "--count", f"{adding[0].commit}..HEAD", "--", f":/{filename}"],
        )
        if int(later or 0):
            click.secho(
                f"Note: {filename} was modified in {later} commit(s) after being added "
                f"in {adding[0].commit[:10]}; rebasing the fixup may conflict.",
                fg="yellow",
                err=True,
            )
    return adding


def _autofixup_get_changed_files() -> tuple[list[str], list[str]]:
    """
    Return (modified, deleted) lists of staged files (paths relative to repo root).
    """
    stati = get_git_status(["git", "status", "--porcelain"])
    changed = stati["M "] + stati["MM"] + stati["MD"]
    deleted = stati["D "]
    if not (changed or deleted):
        unstaged = stati[" M"] + stati[" D"]
        if len(unstaged) > 1:
            croak(
                "You haven't staged any changes I can deal with, "
                "but you have more than one unstaged file. I can't help you.",
            )
        if not unstaged:
            croak("Doesn't look like you have any changes autofixup can deal with.")
        if len(unstaged) == 1:
            if yorn(
                f"There's one unstaged change ({unstaged[0]}) -- "
                f"would you like to add that and then see if we can autofixup?",
            ):
                print("Okay!")
                run(["git", "add", "--", ":/" + unstaged[0]])
                if stati[" D"]:
                    deleted = unstaged
                else:
                    changed = unstaged
    return changed, deleted
