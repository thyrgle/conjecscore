import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from .db import User, create_db_and_tables, engine
from .main import app
from .problems.conway.score import conway_score
from .routers.problems.problems import (
    leaderboard_query,
    problem_registry,
    submit_score,
)

PUBLIC_PAGES = ["/", "/login", "/register", "/about", "/norm"]


def make_client() -> AsyncClient:
    # `https` is required so httpx sends back the `Secure` auth cookie.
    return AsyncClient(transport=ASGITransport(app=app), base_url="https://test")


@pytest.mark.anyio
@pytest.mark.parametrize("route", PUBLIC_PAGES)
async def test_simple_read_home(route):
    async with make_client() as ac:
        response = await ac.get(route)
    assert response.status_code == 200


@pytest.mark.anyio
async def test_simple_read_problems():
    async with make_client() as ac:
        response = await ac.get("/problems")
    assert response.status_code == 200


@pytest.mark.anyio
async def test_simple_read_users():
    await create_db_and_tables()
    async with make_client() as ac:
        response = await ac.get("/users")
    assert response.status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize("route", list(problem_registry.keys()))
async def test_problem_pages_load(route):
    async with make_client() as ac:
        response = await ac.get("/problems/" + route)
    assert response.status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize("route", list(problem_registry.keys()))
async def test_problem_scoreboards_load(route):
    async with make_client() as ac:
        response = await ac.get("/problems/" + route + "-scores")
    assert response.status_code == 200


@pytest.mark.anyio
async def test_unknown_page_renders_not_found():
    async with make_client() as ac:
        response = await ac.get("/this-page-does-not-exist")
    assert response.status_code == 200
    assert "404: Page Not Found" in response.text


@pytest.mark.anyio
async def test_me_requires_login():
    async with make_client() as ac:
        response = await ac.get("/me")
    assert response.status_code == 200
    assert "404: Page Not Found" in response.text


@pytest.mark.anyio
async def test_static_files_are_served():
    async with make_client() as ac:
        response = await ac.get("/static/output.css")
    assert response.status_code == 200


async def register_user(ac: AsyncClient, email: str, password: str, nickname: str):
    response = await ac.post(
        "/auth/register",
        json={"email": email, "password": password, "nickname": nickname},
    )
    assert response.status_code == 201
    return response


@pytest.mark.anyio
async def test_register_login_and_profile_flow():
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    password = "test_password"
    nickname = "tester"
    async with make_client() as ac:
        await register_user(ac, email, password, nickname)

        response = await ac.post(
            "/auth/jwt/login",
            data={"username": email, "password": password},
        )
        assert response.status_code == 204

        response = await ac.get("/me")
        assert response.status_code == 200
        assert nickname in response.text

        response = await ac.get("/logout")
        assert response.status_code == 307
        assert response.headers["location"] == "/problems"

        response = await ac.get("/me")
        assert "404: Page Not Found" in response.text


@pytest.mark.anyio
async def test_duplicate_registration_is_rejected():
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    async with make_client() as ac:
        await register_user(ac, email, "password_1", "tester_1")
        response = await ac.post(
            "/auth/register",
            json={"email": email, "password": "password_2", "nickname": "tester_2"},
        )
    assert response.status_code == 400


@pytest.mark.anyio
async def test_login_with_bad_credentials_fails():
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    async with make_client() as ac:
        await register_user(ac, email, "password_1", "tester_1")
        response = await ac.post(
            "/auth/jwt/login",
            data={"username": email, "password": "wrong_password"},
        )
    assert response.status_code == 400


@pytest.mark.anyio
async def test_submit_score_updates_leaderboard():
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    nickname = "score_submitter"
    async with make_client() as ac:
        await register_user(ac, email, "password_1", nickname)
        await ac.post(
            "/auth/jwt/login",
            data={"username": email, "password": "password_1"},
        )
        response = await ac.post(
            "/problems/collatz-submit",
            json={"submission": "100"},
        )
        assert response.status_code == 200

        response = await ac.get("/problems/collatz-scores")
        assert response.status_code == 200
        assert nickname in response.text


@pytest.mark.anyio
async def test_submit_requires_login():
    async with make_client() as ac:
        response = await ac.post(
            "/problems/collatz-submit",
            json={"submission": "27", "variant": "default"},
        )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_invalid_submissions_are_rejected(monkeypatch):
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    async with make_client() as ac:
        await register_user(ac, email, "password_1", "tester")
        await ac.post(
            "/auth/jwt/login",
            data={"username": email, "password": "password_1"},
        )

        async def submit(problem, submission):
            response = await ac.post(
                f"/problems/{problem}-submit", json={"submission": submission}
            )
            return response.status_code

        assert await submit("collatz", "x") == 400  # Not a number.
        assert await submit("collatz", "-1") == 400  # Rejected by the scorer.
        assert await submit("magicsos", "1,,2") == 400
        assert await submit("conway", "{") == 400
        assert await submit("conway", "{}") == 400
        assert await submit("collatz", "1" * 20_000_001) == 422

        # A problem's own `parse` replaces the default one.
        monkeypatch.setattr(
            "app.problems.collatz.score.parse", lambda s: len(s), raising=False
        )
        assert await submit("collatz", "x") == 200


def test_conway_graph_validation():
    def triangle(**changes):
        return {"0": [1, 2], "1": [0, 2], "2": [0, 1]} | changes

    assert conway_score(triangle(), 3) == 0
    # One edge: 0 and 1 share no neighbour, nor do the two other pairs.
    assert conway_score({"0": [1], "1": [0], "2": []}, 3) == 1 + 4 + 4
    for graph in [
        [],
        {"0": [1, 2], "1": [0, 2]},  # Missing vertex.
        triangle(**{"3": []}),  # Extra key.
        triangle(**{"0": None}),
        triangle(**{"0": ["1", "2"]}),
        triangle(**{"0": [1, 2, 3]}),
        triangle(**{"0": [-1, 1, 2]}),
        triangle(**{"0": [0, 1, 2]}),  # Self-loop.
        triangle(**{"0": [1]}),  # 2 lists 0, but not the other way around.
    ]:
        assert conway_score(graph, 3) is None, graph


@pytest.mark.anyio
async def test_variant_submission_uses_its_own_scorer_and_board(monkeypatch):
    async def fake_score(graph):
        return 424242

    # The real n = 6273 scorer is too slow for a test.
    monkeypatch.setattr("app.problems.conway.score.score6273", fake_score)
    await create_db_and_tables()
    email = f"{uuid.uuid4()}@example.com"
    nickname = f"variant_{uuid.uuid4().hex[:8]}"
    async with make_client() as ac:
        await register_user(ac, email, "password_1", nickname)
        await ac.post(
            "/auth/jwt/login",
            data={"username": email, "password": "password_1"},
        )
        response = await ac.post(
            "/problems/conway-submit",
            json={"submission": "{}", "variant": "6273"},
        )
        assert response.status_code == 200

        board = await ac.get("/problems/conway-scores?variant=6273")
        assert nickname in board.text
        assert "424242" in board.text
        default_board = await ac.get("/problems/conway-scores")
        assert nickname not in default_board.text
        # The profile only covers default variants.
        profile = await ac.get("/me")
        assert "424242" not in profile.text

        response = await ac.post(
            "/problems/conway-submit",
            json={"submission": "{}", "variant": "nope"},
        )
        assert response.status_code == 400


@pytest.mark.anyio
async def test_leaderboard_ties_go_to_earliest_submission():
    await create_db_and_tables()
    # A made-up problem so entries from other tests don't interfere.
    problem_info = {"order": "lowest", "db_entry": f"tie-{uuid.uuid4()}"}
    users = [
        User(id=uuid.uuid4(), email=f"{name}@example.com", nickname=name)
        for name in ("first", "second", "third")
    ]
    await submit_score(5, users[0], problem_info)
    await submit_score(5, users[1], problem_info)
    await submit_score(3, users[2], problem_info)
    # A worse score must not replace the entry or reset its date.
    await submit_score(9, users[0], problem_info)

    async with engine.connect() as conn:
        results = await conn.execute(leaderboard_query(problem_info, "default"))
        names = [row.account_name for row in results.all()]
    assert names == ["third", "first", "second"]

    # Improving to the same score as a rival now puts you behind them.
    await submit_score(3, users[0], problem_info)
    async with engine.connect() as conn:
        results = await conn.execute(leaderboard_query(problem_info, "default"))
        names = [row.account_name for row in results.all()]
    assert names == ["third", "first", "second"]

@pytest.mark.anyio
@pytest.mark.parametrize(
    "next_url, expected",
    [
        (None, "/problems"),
        ("/about", "/about"),
        ("/problems/collatz", "/problems/collatz"),
        ("/me", "/problems"),
        ("https://evil.com", "/problems"),
        ("//evil.com", "/problems"),
        (r"/\evil.com", "/problems"),
    ],
)
async def test_logout_redirects_to_next(next_url, expected):
    params = {} if next_url is None else {"next": next_url}
    async with make_client() as ac:
        response = await ac.get("/logout", params=params)
    assert response.status_code == 307
    assert response.headers["location"] == expected
