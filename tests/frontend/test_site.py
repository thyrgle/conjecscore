import json
import time
import uuid
from pathlib import Path

from playwright.sync_api import Page, expect

from app.problems.conway.score import conway_score


def register_and_login(page: Page, base_url: str) -> tuple[str, str]:
    """Register a fresh account and log in through the UI."""
    nickname = "e2e_" + uuid.uuid4().hex[:8]
    email = f"{uuid.uuid4()}@example.com"
    password = "test_password_123"

    page.goto(base_url + "/register")
    page.fill("#email", email)
    page.fill("#nickname", nickname)
    page.fill("#password", password)
    page.click("#submit")
    page.wait_for_url("**/login")

    page.fill("#email", email)
    page.fill("#password", password)
    page.click("#submit")
    page.wait_for_url("**/problems")
    return nickname, email


def test_homepage_loads(page: Page, base_url: str):
    page.goto(base_url + "/")
    expect(page).to_have_title("conjecscore")
    expect(page.get_by_role("heading", level=1)).to_have_text("conjecscore")
    expect(page.get_by_text("Mathematical competitions for solving the unsolved.")).to_be_visible()
    expect(page.get_by_role("link", name="Problems")).to_be_visible()
    expect(page.get_by_role("link", name="About")).to_be_visible()
    expect(page.get_by_role("link", name="Login")).to_be_visible()
    expect(page.get_by_role("link", name="Sign up")).to_be_visible()


def test_navigation_from_home_to_problem_page(page: Page, base_url: str):
    page.goto(base_url + "/")
    page.get_by_role("link", name="Problems").click()
    page.wait_for_url("**/problems")
    expect(page.get_by_role("heading", name="Problems")).to_be_visible()
    expect(page.get_by_role("heading", name="Collatz Orbits")).to_be_visible()

    page.get_by_role("heading", name="Collatz Orbits").click()
    page.wait_for_url("**/problems/collatz")
    expect(page).to_have_title("Collatz Orbits")
    expect(page.get_by_role("heading", name="Leaderboard")).to_be_visible()
    expect(page.locator("#submission")).to_be_visible()


def test_login_with_bad_credentials_shows_error(page: Page, base_url: str):
    page.goto(base_url + "/login")
    page.fill("#email", "nobody@example.com")
    page.fill("#password", "wrong_password")
    page.click("#submit")
    expect(page.locator("#loginstatus")).to_have_text(
        "Invalid username or password."
    )


def test_register_login_profile_and_logout_flow(page: Page, base_url: str):
    nickname, _ = register_and_login(page, base_url)

    expect(page.get_by_role("link", name=nickname)).to_be_visible()
    expect(page.get_by_role("link", name="Logout")).to_be_visible()

    page.goto(base_url + "/me")
    expect(page).to_have_title(nickname)
    expect(page.get_by_role("heading", name=nickname)).to_be_visible()
    expect(page.get_by_text("Cumulative Score")).to_be_visible()
    expect(page.get_by_text("What is this?")).to_be_visible()

    page.get_by_role("link", name="Logout").click()
    page.wait_for_url("**/problems")
    expect(page.get_by_role("link", name="Login")).to_be_visible()
    expect(page.get_by_role("link", name="Sign up")).to_be_visible()


def test_submit_score_updates_leaderboard(page: Page, base_url: str):
    nickname, _ = register_and_login(page, base_url)

    def slow_submit(route):
        # Give a leaderboard reload that doesn't wait for the save time to win.
        time.sleep(1)
        route.continue_()

    page.route("**/problems/collatz-submit", slow_submit)
    page.goto(base_url + "/problems/collatz")
    page.fill("#submission", "27")
    with page.expect_response(
        lambda r: r.request.method == "POST" and "collatz-submit" in r.url
    ):
        page.click('input[type="submit"]')
    expect(page.locator("#status")).to_have_text("You scored 8200.")

    # The leaderboard updates without a page reload.
    expect(page.locator("#leaderboard")).to_contain_text(nickname)
    expect(page.locator("#leaderboard")).to_contain_text("8200")


def test_failed_submission_is_reported(page: Page, base_url: str):
    page.goto(base_url + "/problems/collatz")
    page.fill("#submission", "27")
    status = page.locator("#status")

    page.click('input[type="submit"]')
    expect(status).to_have_text("You scored 8200. Log in to save your score.")

    for fail in (lambda r: r.fulfill(status=500), lambda r: r.abort()):
        page.route("**/problems/collatz-submit", fail)
        status.evaluate("el => { el.textContent = ''; }")
        page.click('input[type="submit"]')
        expect(status).to_have_text(
            "You scored 8200. Your score could not be saved."
        )


def test_csv_separators(page: Page, base_url: str):
    page.route("**/problems/golomb/score.js", lambda route: route.fulfill(
        content_type="text/javascript",
        body="export const score = async (nums) => nums.toString();",
    ))
    page.route("**/problems/golomb-submit", lambda route: route.fulfill())
    page.goto(base_url + "/problems/golomb")

    error = "Error parsing CSV file!"
    for contents, status in [
        ("1,-2,3", "1,-2,3"),
        ("1, 2 ,3\n", "1,2,3"),
        ("1,2\r\n3,4\r\n", "1,2,3,4"),
        ("1,2,\n3,4,\n", "1,2,3,4"),
        ("1 2\t3\n\n4", "1,2,3,4"),
        ("1,,2", error),
        ("1,\n,2", error),
        ("1,x", error),
        ("", error),
        ("1,2.5", "Not every input is an integer!"),
    ]:
        page.set_input_files("#submission", {
            "name": "nums.csv",
            "mimeType": "text/csv",
            "buffer": contents.encode(),
        })
        page.click('input[type="submit"]')
        expect(page.locator("#status")).to_have_text(status)


def test_invalid_submissions_are_not_sent(page: Page, base_url: str):
    page.route("**/problems/golomb/score.js", lambda route: route.fulfill(
        content_type="text/javascript",
        body="export const score = async () => window.fakeScore;",
    ))
    sent = []

    def record(route):
        sent.append(route.request.post_data_json["submission"])
        route.fulfill()

    page.route("**/problems/golomb-submit", record)
    page.goto(base_url + "/problems/golomb")

    # Ends with one that is sent, so a wrongly sent one would arrive before it.
    for score, status, contents in [
        ("Not a Golomb ruler!", "Not a Golomb ruler!", "1,2"),
        ("Could not score CSV file!", "Could not score CSV file!", "1,3"),
        ("Scoring on server!", "Scoring on server!", "1,4"),
        # Too large for the browser to check exactly.
        ("Not distinct!", "Not distinct!", "9007199254740992,1"),
        (7, "You scored 7.", "1,5"),
    ]:
        page.evaluate("score => { window.fakeScore = score; }", score)
        page.set_input_files("#submission", {
            "name": "nums.csv",
            "mimeType": "text/csv",
            "buffer": contents.encode(),
        })
        page.click('input[type="submit"]')
        expect(page.locator("#status")).to_have_text(status)
    page.wait_for_load_state("networkidle")
    assert sent == ["1,3", "1,4", "9007199254740992,1", "1,5"]


def test_numbers_can_be_pasted(page: Page, base_url: str):
    page.route("**/problems/magicsos-submit", lambda r: r.fulfill(status=400))
    page.goto(base_url + "/problems/magicsos")
    status = page.locator("#status")

    page.click('input[type="submit"]')
    expect(status).to_have_text("No CSV submitted!")

    page.fill("#submission-text", "1 2 3\n4 5 6\n7 8")
    page.click('input[type="submit"]')
    expect(status).to_have_text("Need 9 numbers!")

    page.fill("#submission-text", "1 2 3\n4 5 6\n7 8 9")
    with page.expect_request("**/problems/magicsos-submit") as request:
        page.click('input[type="submit"]')
    assert request.value.post_data_json == {
        "submission": "1,2,3,4,5,6,7,8,9", "variant": "default"
    }
    expect(status).to_contain_text("You scored")
    expect(status).to_contain_text("The server rejected this submission")

    page.set_input_files("#submission", {
        "name": "nums.csv", "mimeType": "text/csv", "buffer": b"1,2",
    })
    page.click('input[type="submit"]')
    expect(status).to_have_text(
        "Use either the file or the text box, not both!"
    )

    page.fill("#submission-text", "")
    page.set_input_files("#submission", {
        "name": "nums.csv", "mimeType": "text/csv",
        "buffer": b"1" * 20_000_001,
    })
    page.click('input[type="submit"]')
    expect(status).to_have_text("The file is too large! (Limit: 20 MB)")


def test_problem_can_supply_its_own_parser(page: Page, base_url: str):
    page.route("**/problems/collatz/score.js", lambda route: route.fulfill(
        content_type="text/javascript",
        body="""
            import {safeNumberParse} from "../../../static/parse.js";
            export const parse = (s) => safeNumberParse(s.replaceAll("_", ""));
            export const score = async (n) => n;
        """,
    ))
    page.route("**/problems/collatz-submit", lambda route: route.fulfill())
    page.goto(base_url + "/problems/collatz")
    page.fill("#submission", "1_000")
    page.click('input[type="submit"]')
    expect(page.locator("#status")).to_have_text("You scored 1000.")


def test_conway_graph_validation(page: Page, base_url: str):
    sent = []

    def record(route):
        sent.append(route.request.post_data_json["submission"])
        route.fulfill()

    page.route("**/problems/conway-submit", record)
    page.goto(base_url + "/problems/conway")
    # A cycle, so that the score depends on edges being recognised.
    cycle = {str(i): [(i - 1) % 99, (i + 1) % 99] for i in range(99)}

    for graph, status in [
        ([], "The JSON file must be an adjacency list!"),
        ({k: v for k, v in cycle.items() if k != "5"}, "Vertex 5 is missing!"),
        (cycle | {"99": []}, "Only the vertices 0 to 98 are allowed as keys!"),
        (cycle | {"0": 1}, "The neighbors of vertex 0 must be a list!"),
        (cycle | {"0": ["1", "98"]},
         "The neighbors of vertex 0 must be numbers from 0 to 98!"),
        (cycle | {"0": [0, 1, 98]}, "Vertex 0 cannot neighbor itself!"),
        (cycle | {"0": [98]},
         "Vertex 1 lists 0 as a neighbor, but not the other way around!"),
        # The browser and the server must agree.
        (cycle, f"You scored {conway_score(cycle, 99)}."),
    ]:
        page.set_input_files("#submission", {
            "name": "graph.json",
            "mimeType": "application/json",
            "buffer": json.dumps(graph).encode(),
        })
        page.click('input[type="submit"]')
        expect(page.locator("#status")).to_have_text(status)
    page.wait_for_load_state("networkidle")
    assert [json.loads(graph) for graph in sent] == [cycle]


def test_json_file_submission_and_variant_switch(page: Page, base_url: str, tmp_path: Path):
    # The problem pages fetch MathJax/highlight.js from CDNs; the submission
    # itself only needs the score modules served by the app itself.
    register_and_login(page, base_url)

    page.goto(base_url + "/problems/conway")
    expect(page).to_have_title("Conway's 99 Problem")
    expect(page.locator("#variant-select")).to_be_visible()

    graph = {str(i): [] for i in range(99)}
    graph_file = tmp_path / "graph.json"
    graph_file.write_text(json.dumps(graph))
    with page.expect_response(
        lambda r: r.request.method == "POST" and "conway-submit" in r.url
    ):
        page.set_input_files("#submission", graph_file)
        page.click('input[type="submit"]')
    expect(page.locator("#status")).to_have_text("You scored 19404.")

    # Switching variants refetches the leaderboard for the new variant.
    with page.expect_response(
        lambda r: "conway-scores" in r.url and "variant=6273" in r.url
    ):
        page.select_option("#variant-select", label="n = 6273")


def test_variant_submission_sends_variant_key(
    page: Page, base_url: str, tmp_path: Path
):
    # Stub the scorers: the real n = 6273 one is too slow for a test.
    page.route("**/problems/conway/score.js", lambda route: route.fulfill(
        content_type="text/javascript",
        body="export const score = async () => 1;"
             "export const score6273 = async () => 2;",
    ))
    page.route("**/problems/conway-submit", lambda route: route.fulfill())
    page.goto(base_url + "/problems/conway")
    page.select_option("#variant-select", label="n = 6273")
    graph_file = tmp_path / "graph.json"
    graph_file.write_text("{}")
    page.set_input_files("#submission", graph_file)
    with page.expect_request("**/problems/conway-submit") as request:
        page.click('input[type="submit"]')
    assert request.value.post_data_json == {"submission": "{}", "variant": "6273"}
