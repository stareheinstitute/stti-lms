"""Who may manage categories, what counts as the same name, and that filtering
never shows a course the viewer could not already see."""

from datetime import datetime

import pytest
from fastapi import HTTPException

from src.db.courses.courses import Course
from src.db.users import AnonymousUser
from src.services.categories import categories as service
from src.services.courses.courses import get_courses_orgslug


async def test_category_name_is_unique_ignoring_case_and_spaces(db, org, admin_user):
    await service.create_category(db, admin_user.id, org.id, "Data Science")

    with pytest.raises(HTTPException) as duplicate:
        await service.create_category(db, admin_user.id, org.id, "  data   SCIENCE ")

    assert duplicate.value.status_code == 409


async def test_only_admin_manages_categories(db, org, regular_user):
    with pytest.raises(HTTPException) as refused:
        await service.create_category(db, regular_user.id, org.id, "Languages")

    assert refused.value.status_code == 403


async def test_used_category_archives_and_unused_one_is_deleted(
    db, org, admin_user, course, mock_request, bypass_rbac
):
    used = await service.create_category(db, admin_user.id, org.id, "Mathematics")
    unused = await service.create_category(db, admin_user.id, org.id, "Accounting")
    await service.set_categories(mock_request, db, admin_user, course.course_uuid, [used.id])

    used_was_archived = await service.remove_category(db, admin_user.id, used.id)
    unused_was_archived = await service.remove_category(db, admin_user.id, unused.id)

    assert (used_was_archived, unused_was_archived) == (True, False)
    assert await service.list_categories(db, org.id) == []
    assert [c.name for c in await service.list_categories(db, org.id, include_archived=True)] == ["Mathematics"]


async def test_filter_matches_any_selected_and_respects_course_access(
    db, org, admin_user, course, mock_request, bypass_rbac
):
    private = Course(
        id=2, name="Private Course", description="", public=False, published=False,
        open_to_contributors=False, org_id=org.id, course_uuid="course_private",
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    )
    db.add(private)
    await db.commit()
    maths = await service.create_category(db, admin_user.id, org.id, "Mathematics")
    ai = await service.create_category(db, admin_user.id, org.id, "AI")
    await service.set_categories(mock_request, db, admin_user, course.course_uuid, [maths.id])
    await service.set_categories(mock_request, db, admin_user, "course_private", [ai.id])

    found = await get_courses_orgslug(
        mock_request, AnonymousUser(), org.slug, db, category_ids=[maths.id, ai.id]
    )
    none_for_ai = await get_courses_orgslug(
        mock_request, AnonymousUser(), org.slug, db, category_ids=[ai.id]
    )

    assert [c.course_uuid for c in found] == [course.course_uuid]
    assert none_for_ai == []
