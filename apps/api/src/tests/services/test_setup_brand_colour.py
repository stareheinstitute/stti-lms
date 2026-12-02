from sqlmodel import select

from src.db.organization_config import OrganizationConfig
from src.db.organizations import OrganizationCreate
from src.services.setup.setup import install_create_organization


async def test_a_new_organisation_starts_with_starehe_cobalt(db):
    requested = OrganizationCreate(
        name="STTI Hub", description="STTI Hub", slug="stti", email="",
        logo_image="", thumbnail_image="", about="", label="",
    )

    organisation = await install_create_organization(requested, db)

    saved = (
        await db.execute(select(OrganizationConfig).where(OrganizationConfig.org_id == organisation.id))
    ).scalars().first()
    assert saved.config["customization"]["general"]["color"] == "#0056d2"
