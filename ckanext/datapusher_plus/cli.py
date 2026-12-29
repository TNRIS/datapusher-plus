# encoding: utf-8
# flake8: noqa: E501

from __future__ import annotations

import logging
from typing import cast

import click

import ckan.model as model
import ckan.plugins.toolkit as tk
import ckanext.datastore.backend as datastore_backend
from ckan.cli import error_shout
import ckanext.twdh_schema.helpers as twdh_schema_helpers

if tk.check_ckan_version("2.10"):
    from ckan.types import Context

log = logging.getLogger(__name__)

question = (
    "Data in any datastore resource that isn't in their source files "
    "(e.g. data added using the datastore API) will be permanently "
    "lost. Are you sure you want to proceed?"
)
requires_confirmation = click.option(
    "--yes", "-y", is_flag=True, help="Always answer yes to questions"
)


def confirm(yes: bool):
    if yes:
        return
    click.confirm(question, abort=True)


@click.group(short_help="Datapusher Plus commands")
def datapusher_plus():
    """
    Datapusher Plus commands

    """


# @datapusher_plus.command()
# def init_db():
#     """Initialise the Datapusher Plus tables."""
#     init_tables()
#     print("Datapusher Plus tables created")


@datapusher_plus.command()
@requires_confirmation
def resubmit(yes: bool):
    """Resubmit updated datastore resources."""
    confirm(yes)

    resource_ids = datastore_backend.get_all_resources_ids_in_datastore()
    resource_ids = [
        resource_id for resource_id in resource_ids
        if not should_skip_resubmit(resource_id)
    ]
    _submit(resource_ids)


@datapusher_plus.command()
@click.argument("package", required=False)
@requires_confirmation
def submit(package: str, yes: bool):
    """Submits resources from package.

    If no package ID/name specified, submits all resources from all
    packages.
    """
    confirm(yes)

    if not package:
        ids = tk.get_action("package_list")(
            cast(Context, {"model": model, "ignore_auth": True}), {}
        )
    else:
        ids = [package]

    for id in ids:
        package_show = tk.get_action("package_show")
        try:
            pkg = package_show(
                cast(Context, {"model": model, "ignore_auth": True}), {"id": id}
            )
        except Exception as e:
            error_shout(e)
            error_shout("Package '{}' was not found".format(package))
            raise click.Abort()
        if not pkg["resources"]:
            continue
        resource_ids = [r["id"] for r in pkg["resources"]]
        _submit(resource_ids)


def _submit(resources: list[str]):
    click.echo("Submitting {} datastore resources".format(len(resources)))
    user = tk.get_action("get_site_user")(
        cast(Context, {"model": model, "ignore_auth": True}), {}
    )
    datapusher_submit = tk.get_action("datapusher_submit")
    for id in resources:
        click.echo("Submitting {}...".format(id), nl=False)
        data_dict = {
            "resource_id": id,
            "ignore_hash": True,
        }
        if datapusher_submit({"user": user["name"]}, data_dict):
            click.echo("OK")
        else:
            click.echo("Fail")

def should_skip_resubmit(resource_id):
    """Skip resources belonging to inactive organizations."""

    resource = model.Resource.get(resource_id)

    if resource is None:
        return True

    package = model.Package.get(resource.package_id)

    if package is None:
        return True

    if package.state == model.State.DELETED:
        return True

    if twdh_schema_helpers.is_organization_inactive(package.owner_org):

        log.info(
            "Skipping DataPusher+ resubmit for resource %s: "
            "organization %s is inactive",
            resource_id,
            package.owner_org
        )

        return True

    return False

def get_commands():
    return [datapusher_plus]
