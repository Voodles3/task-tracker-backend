from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from tests.helpers import (
    assert_task_shape,
    create_completed_task,
    get_tasks_from_response,
)


async def _seed_query_param_tasks(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Completed high",
            "description": "done and high priority",
            "priority": "HIGH",
            "due_date": "2026-01-01T00:00:00Z",
        },
    )
    await client.patch("/api/v1/tasks/1", json={"completed": True})
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Open low",
            "description": "open with low priority",
            "priority": "LOW",
            "due_date": "2026-02-01T00:00:00Z",
        },
    )
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Open high later",
            "description": "open and high priority with later due date",
            "priority": "HIGH",
            "due_date": "2026-03-01T00:00:00Z",
        },
    )


async def _seed_sort_query_param_tasks(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Beta task",
            "description": "low priority with later due date",
            "priority": "LOW",
            "due_date": "2026-03-01T00:00:00Z",
        },
    )
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Alpha task",
            "description": "urgent priority with no due date",
            "priority": "URGENT",
        },
    )
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Charlie task",
            "description": "high priority with earlier due date",
            "priority": "HIGH",
            "due_date": "2026-01-01T00:00:00Z",
        },
    )


@pytest.mark.anyio
async def test_get_all_tasks_starts_empty(client: AsyncClient) -> None:
    response = await client.get("/api/v1/tasks/")

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "count": 0,
        "limit": 50,
        "offset": 0,
        "tasks": [],
    }


@pytest.mark.anyio
async def test_create_and_get_task_in_memory(client: AsyncClient) -> None:
    create_response = await client.post(
        "/api/v1/tasks/",
        json={"title": "Write tests", "description": "Cover current endpoints"},
    )

    assert create_response.status_code == 201
    created_task = create_response.json()
    assert_task_shape(
        created_task,
        expected_id=1,
        expected_title="Write tests",
        expected_description="Cover current endpoints",
    )

    get_response = await client.get("/api/v1/tasks/1")

    assert get_response.status_code == 200
    assert get_response.json() == created_task


@pytest.mark.anyio
async def test_get_all_tasks_returns_created_tasks(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tasks/", json={"title": "First task", "description": "one"}
    )
    await client.post(
        "/api/v1/tasks/", json={"title": "Second task", "description": "two"}
    )

    response = await client.get("/api/v1/tasks/")

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert len(tasks) == 2
    assert_task_shape(
        tasks[0],
        expected_id=2,
        expected_title="Second task",
        expected_description="two",
    )
    assert_task_shape(
        tasks[1],
        expected_id=1,
        expected_title="First task",
        expected_description="one",
    )


@pytest.mark.anyio
async def test_get_all_tasks_filters_by_completed_query_param(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)

    response = await client.get("/api/v1/tasks/", params={"completed": "true"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert len(tasks) == 1
    assert tasks[0]["id"] == 1
    assert tasks[0]["title"] == "Completed high"
    assert tasks[0]["completed"] is True


@pytest.mark.anyio
async def test_get_all_tasks_filters_by_priority_query_param(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)

    response = await client.get("/api/v1/tasks/", params={"priority": "HIGH"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3, 1]
    assert [task["priority"] for task in tasks] == ["HIGH", "HIGH"]


@pytest.mark.anyio
async def test_get_all_tasks_filters_by_due_before_query_param(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)

    response = await client.get(
        "/api/v1/tasks/",
        params={"due_before": "2026-02-15T00:00:00Z"},
    )

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [2, 1]
    assert [task["title"] for task in tasks] == ["Open low", "Completed high"]


@pytest.mark.anyio
async def test_get_all_tasks_filters_by_due_after_query_param(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)

    response = await client.get(
        "/api/v1/tasks/",
        params={"due_after": "2026-02-15T00:00:00Z"},
    )

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3]
    assert [task["title"] for task in tasks] == ["Open high later"]


@pytest.mark.anyio
async def test_get_all_tasks_excludes_tasks_without_due_date_when_due_filter_is_used(
    client: AsyncClient,
) -> None:
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "No due date",
            "description": "should not pass due-date filters",
            "priority": "MEDIUM",
        },
    )
    await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Has due date",
            "description": "should pass due-date filters",
            "priority": "MEDIUM",
            "due_date": "2026-04-01T00:00:00Z",
        },
    )

    response = await client.get(
        "/api/v1/tasks/",
        params={"due_after": "2026-01-01T00:00:00Z"},
    )

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [2]
    assert [task["title"] for task in tasks] == ["Has due date"]


@pytest.mark.anyio
async def test_get_all_tasks_filters_title_by_query(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)
    response = await client.get("/api/v1/tasks/", params={"q": "high laTe"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3]


@pytest.mark.anyio
async def test_get_all_tasks_not_filtered_with_blank_query(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)
    response = await client.get("/api/v1/tasks/", params={"q": "   "})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3, 2, 1]


@pytest.mark.anyio
async def test_get_all_tasks_filters_description_by_query(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)
    response = await client.get("/api/v1/tasks/", params={"q": "And"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3, 1]

    response2 = await client.get("/api/v1/tasks/", params={"q": "lOW pRi"})

    assert response2.status_code == 200
    tasks = get_tasks_from_response(response2.json())
    assert [task["id"] for task in tasks] == [2]


@pytest.mark.anyio
async def test_get_all_tasks_rejects_invalid_priority_query_param(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/v1/tasks/", params={"priority": "INVALID"})

    assert response.status_code == 422
    assert response.json()["detail"]


@pytest.mark.anyio
async def test_get_all_tasks_applies_multiple_query_params_together(
    client: AsyncClient,
) -> None:
    await _seed_query_param_tasks(client)

    response = await client.get(
        "/api/v1/tasks/",
        params={
            "completed": "false",
            "priority": "HIGH",
            "due_after": "2026-02-15T00:00:00Z",
        },
    )

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert len(tasks) == 1
    assert tasks[0]["id"] == 3
    assert tasks[0]["title"] == "Open high later"
    assert tasks[0]["completed"] is False
    assert tasks[0]["priority"] == "HIGH"


@pytest.mark.anyio
async def test_get_all_tasks_sorts_by_created_at_desc_by_default_and_accepts_asc_order(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    default_response = await client.get("/api/v1/tasks/")
    asc_response = await client.get("/api/v1/tasks/", params={"order": "asc"})

    assert default_response.status_code == 200
    default_tasks = get_tasks_from_response(default_response.json())
    assert [task["id"] for task in default_tasks] == [3, 2, 1]

    assert asc_response.status_code == 200
    asc_tasks = get_tasks_from_response(asc_response.json())
    assert [task["id"] for task in asc_tasks] == [1, 2, 3]


@pytest.mark.anyio
async def test_get_all_tasks_sorts_by_priority_using_priority_rank(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    response = await client.get("/api/v1/tasks/", params={"sort_by": "priority"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["priority"] for task in tasks] == ["URGENT", "HIGH", "LOW"]
    assert [task["id"] for task in tasks] == [2, 3, 1]


@pytest.mark.anyio
async def test_get_all_tasks_sorts_by_due_date_with_missing_due_dates_last(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    response = await client.get("/api/v1/tasks/", params={"sort_by": "due_date"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert [task["id"] for task in tasks] == [3, 1, 2]
    assert [task["due_date"] for task in tasks] == [
        "2026-01-01T00:00:00Z",
        "2026-03-01T00:00:00Z",
        None,
    ]


@pytest.mark.anyio
async def test_get_all_tasks_sorts_by_title_and_accepts_desc_order(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    asc_response = await client.get("/api/v1/tasks/", params={"sort_by": "title"})
    desc_response = await client.get(
        "/api/v1/tasks/",
        params={"sort_by": "title", "order": "desc"},
    )

    assert asc_response.status_code == 200
    asc_tasks = get_tasks_from_response(asc_response.json())
    assert [task["title"] for task in asc_tasks] == [
        "Alpha task",
        "Beta task",
        "Charlie task",
    ]

    assert desc_response.status_code == 200
    desc_tasks = get_tasks_from_response(desc_response.json())
    assert [task["title"] for task in desc_tasks] == [
        "Charlie task",
        "Beta task",
        "Alpha task",
    ]


@pytest.mark.anyio
async def test_get_all_tasks_sorts_by_updated_at_desc_by_default(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)
    await client.patch("/api/v1/tasks/1", json={"description": "recently updated"})

    response = await client.get("/api/v1/tasks/", params={"sort_by": "updated_at"})

    assert response.status_code == 200
    tasks = get_tasks_from_response(response.json())
    assert tasks[0]["id"] == 1


@pytest.mark.anyio
async def test_get_all_tasks_paginates_after_sorting(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    response = await client.get(
        "/api/v1/tasks/",
        params={"limit": "2", "offset": "1"},
    )

    assert response.status_code == 200
    payload = response.json()
    tasks = get_tasks_from_response(payload)
    assert payload["total"] == 3
    assert payload["count"] == 2
    assert payload["limit"] == 2
    assert payload["offset"] == 1
    assert [task["id"] for task in tasks] == [2, 1]


@pytest.mark.anyio
async def test_get_all_tasks_returns_empty_page_when_offset_exceeds_total(
    client: AsyncClient,
) -> None:
    await _seed_sort_query_param_tasks(client)

    response = await client.get("/api/v1/tasks/", params={"offset": "10"})

    assert response.status_code == 200
    payload = response.json()
    tasks = get_tasks_from_response(payload)
    assert payload["total"] == 3
    assert payload["count"] == 0
    assert payload["limit"] == 50
    assert payload["offset"] == 10
    assert tasks == []


@pytest.mark.anyio
async def test_get_all_tasks_rejects_invalid_pagination_query_params(
    client: AsyncClient,
) -> None:
    invalid_limit_response = await client.get(
        "/api/v1/tasks/",
        params={"limit": "0"},
    )
    too_large_limit_response = await client.get(
        "/api/v1/tasks/",
        params={"limit": "101"},
    )
    invalid_offset_response = await client.get(
        "/api/v1/tasks/",
        params={"offset": "-1"},
    )

    assert invalid_limit_response.status_code == 422
    assert invalid_limit_response.json()["detail"]
    assert too_large_limit_response.status_code == 422
    assert too_large_limit_response.json()["detail"]
    assert invalid_offset_response.status_code == 422
    assert invalid_offset_response.json()["detail"]


@pytest.mark.anyio
async def test_get_all_tasks_rejects_invalid_sort_query_params(
    client: AsyncClient,
) -> None:
    invalid_sort_response = await client.get(
        "/api/v1/tasks/",
        params={"sort_by": "id"},
    )
    invalid_order_response = await client.get(
        "/api/v1/tasks/",
        params={"order": "newest"},
    )

    assert invalid_sort_response.status_code == 422
    assert invalid_sort_response.json()["detail"]
    assert invalid_order_response.status_code == 422
    assert invalid_order_response.json()["detail"]


@pytest.mark.anyio
async def test_update_task_in_memory(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tasks/", json={"title": "Initial title", "description": "Initial"}
    )

    update_response = await client.patch(
        "/api/v1/tasks/1", json={"description": "Updated"}
    )

    assert update_response.status_code == 200
    updated_task = update_response.json()
    assert_task_shape(
        updated_task,
        expected_id=1,
        expected_title="Initial title",
        expected_description="Updated",
    )

    get_response = await client.get("/api/v1/tasks/1")

    assert get_response.status_code == 200
    fetched_task = get_response.json()
    assert fetched_task["description"] == "Updated"
    assert fetched_task["updated_at"] == updated_task["updated_at"]


@pytest.mark.anyio
async def test_complete_and_reopen_task_updates_completed_at(
    client: AsyncClient,
) -> None:
    create_response = await client.post(
        "/api/v1/tasks/",
        json={"title": "Checklist item", "description": "toggle me"},
    )

    assert create_response.status_code == 201
    assert_task_shape(
        create_response.json(),
        expected_id=1,
        expected_title="Checklist item",
        expected_description="toggle me",
    )

    complete_response = await client.patch("/api/v1/tasks/1", json={"completed": True})

    assert complete_response.status_code == 200
    completed_task = complete_response.json()
    assert completed_task["completed"] is True
    assert completed_task["completed_at"] is not None
    assert completed_task["updated_at"] >= completed_task["created_at"]

    reopen_response = await client.patch("/api/v1/tasks/1", json={"completed": False})

    assert reopen_response.status_code == 200
    reopened_task = reopen_response.json()
    assert reopened_task["completed"] is False
    assert reopened_task["completed_at"] is None
    assert reopened_task["updated_at"] >= completed_task["updated_at"]


@pytest.mark.anyio
async def test_updating_completed_does_not_clear_existing_due_date(
    client: AsyncClient,
) -> None:
    create_response = await client.post(
        "/api/v1/tasks/",
        json={
            "title": "Preserve due date",
            "description": "toggle completion only",
            "due_date": "2026-05-01T00:00:00Z",
        },
    )

    assert create_response.status_code == 201
    created_task = create_response.json()
    assert created_task["due_date"] == "2026-05-01T00:00:00Z"

    complete_response = await client.patch("/api/v1/tasks/1", json={"completed": True})

    assert complete_response.status_code == 200
    completed_task = complete_response.json()
    assert completed_task["due_date"] == "2026-05-01T00:00:00Z"

    reopen_response = await client.patch("/api/v1/tasks/1", json={"completed": False})

    assert reopen_response.status_code == 200
    reopened_task = reopen_response.json()
    assert reopened_task["due_date"] == "2026-05-01T00:00:00Z"


@pytest.mark.anyio
async def test_delete_task_in_memory(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tasks/", json={"title": "Disposable", "description": None}
    )

    delete_response = await client.delete("/api/v1/tasks/1")

    assert delete_response.status_code == 204
    assert delete_response.content == b""

    get_response = await client.get("/api/v1/tasks/1")

    assert get_response.status_code == 404
    assert get_response.json() == {"detail": "Task with id 1 not found"}


@pytest.mark.anyio
async def test_delete_all_tasks_in_memory(client: AsyncClient) -> None:
    await client.post("/api/v1/tasks/", json={"title": "First", "description": "one"})
    await client.post("/api/v1/tasks/", json={"title": "Second", "description": "two"})

    delete_response = await client.delete("/api/v1/tasks/")

    assert delete_response.status_code == 204
    assert delete_response.content == b""

    list_response = await client.get("/api/v1/tasks/")

    assert list_response.status_code == 200
    assert list_response.json() == {
        "total": 0,
        "count": 0,
        "limit": 50,
        "offset": 0,
        "tasks": [],
    }


@pytest.mark.anyio
async def test_get_task_returns_not_found_for_missing_id(client: AsyncClient) -> None:
    response = await client.get("/api/v1/tasks/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task with id 999 not found"}


@pytest.mark.anyio
async def test_update_task_returns_not_found_for_missing_id(
    client: AsyncClient,
) -> None:
    response = await client.patch("/api/v1/tasks/999", json={"title": "Missing"})

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Cannot update task with id 999: task not found"
    }


@pytest.mark.anyio
async def test_delete_task_returns_not_found_for_missing_id(
    client: AsyncClient,
) -> None:
    response = await client.delete("/api/v1/tasks/999")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Cannot delete task with id 999: task not found"
    }


@pytest.mark.anyio
async def test_get_task_stats_empty(client: AsyncClient) -> None:
    response = await client.get("/api/v1/tasks/stats")

    assert response.status_code == 200
    assert response.json() == {"total": 0, "completed": 0, "pending": 0, "overdue": 0}


@pytest.mark.anyio
async def test_get_task_stats_mixed(client: AsyncClient) -> None:
    now = datetime.now(UTC)
    past = (now - timedelta(days=1)).isoformat()
    future = (now + timedelta(days=1)).isoformat()
    await client.post(
        "/api/v1/tasks/",
        json={"title": "Overdue task", "due_date": past},
    )
    await client.post(
        "/api/v1/tasks/", json={"title": "Overdue task #2", "due_date": past}
    )
    await client.post(
        "/api/v1/tasks/",
        json={"title": "Pending task", "due_date": future},
    )
    await client.post(
        "/api/v1/tasks/",
        json={"title": "No due date, pending", "due_date": None},
    )

    await create_completed_task(client, "Completed, due in the past", past)
    await create_completed_task(client, "Completed, no due date")

    response = await client.get("/api/v1/tasks/stats")

    assert response.status_code == 200
    assert response.json() == {"total": 6, "completed": 2, "pending": 4, "overdue": 2}
