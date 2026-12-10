from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI
from fastapi.testclient import TestClient
from starlette.background import BackgroundTask
from starlette.background import BackgroundTasks as StarletteBackgroundTasks
from starlette.responses import Response


def test_injected_and_response_tasks_both_run_in_order():
    calls: list[str] = []
    app = FastAPI()

    @app.get("/")
    async def endpoint(tasks: BackgroundTasks):
        tasks.add_task(calls.append, "injected")
        return Response(
            content="ok",
            background=BackgroundTask(calls.append, "response"),
        )

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert calls == ["injected", "response"]


def test_multiple_injected_and_response_tasks_both_run():
    calls: list[str] = []
    app = FastAPI()

    @app.get("/")
    async def endpoint(tasks: BackgroundTasks):
        tasks.add_task(calls.append, "injected-a")
        tasks.add_task(calls.append, "injected-b")
        response_tasks = StarletteBackgroundTasks()
        response_tasks.add_task(calls.append, "response-a")
        response_tasks.add_task(calls.append, "response-b")
        return Response(content="ok", background=response_tasks)

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert calls == ["injected-a", "injected-b", "response-a", "response-b"]


def test_identical_background_task_runs_once():
    calls: list[str] = []
    task = BackgroundTask(calls.append, "once")
    app = FastAPI()

    @app.get("/")
    async def endpoint(tasks: BackgroundTasks):
        tasks.tasks.append(task)
        return Response(content="ok", background=task)

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert calls == ["once"]


def test_equivalent_background_tasks_run_once():
    calls: list[str] = []
    app = FastAPI()

    @app.get("/")
    async def endpoint(tasks: BackgroundTasks):
        tasks.add_task(calls.append, "once")
        return Response(
            content="ok",
            background=BackgroundTask(calls.append, "once"),
        )

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert calls == ["once"]


def test_frontend_injected_and_response_tasks_both_run(tmp_path: Path):
    calls: list[str] = []
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("app")

    def dependency(tasks: BackgroundTasks) -> None:
        tasks.add_task(calls.append, "injected")

    app = FastAPI(dependencies=[Depends(dependency)])

    app.frontend("/", directory=dist)
    original_get_response = app.router._frontend_routes.routes[
        0
    ].app.get_response_for_scope

    async def get_response_for_scope(scope):
        response = await original_get_response(scope)
        response.background = BackgroundTask(calls.append, "response")
        return response

    app.router._frontend_routes.routes[
        0
    ].app.get_response_for_scope = get_response_for_scope

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert calls == ["injected", "response"]
