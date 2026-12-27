import os
import importlib
import json
from datetime import datetime, timezone
from typing import Annotated

from sqlalchemy import asc, desc, select
from fastapi import APIRouter, Request, Depends, Body, HTTPException
from fastapi.responses import HTMLResponse, FileResponse

from ...db import User, Entry, engine
if engine.dialect.name == 'postgresql':
    from sqlalchemy.dialects.postgresql import insert as post_upsert
else:
    from sqlalchemy.dialects.sqlite import insert as post_upsert

from ...users import current_active_user
from ...dependencies import templates

# Used by `register_problem` in `.utils` to hook all the pages to this router.
router = APIRouter(
    prefix="/problems",
    tags=["problems"],
    responses={404: {"description": "Not found"}}
)


# For the problems.j2 template. Each entry in this list is the relative URL,
# the full name of the problem, and a preview image for the card. Such as:
# ("hadamard-determinant", "Hadamard Determinant", "hadamard.svg")
# Added to in the register_problem function.
problem_registry: dict = {}

# Every problem lives in its own directory under `app/problems/` containing:
# `problem.json` (metadata), `score.py` (backend score function), `score.ts`
# (frontend score function), `problem.j2` (page template) and `image.svg`
# (the preview image shown on the /problems page).
problems_dir = "app/problems"


def parse_JSON(submission):
    return json.loads(submission)


def parse_CSV(submission):
    return list(map(int, submission.split(",")))


def parse_integer(submission):
    return int(submission)


parse_table = {
    "json": parse_JSON,
    "csv": parse_CSV,
    "text": parse_integer
}

# In characters. The browser has the same limit, see `static/problem.ts`.
MAX_SUBMISSION_LENGTH = 20_000_000


_submit_order_map = {
    "lowest": lambda x,y: x > y,
    "highest": lambda x,y: x < y
}

async def submit_score(score: int,
                       account: User,
                       problem_info: dict,
                       variant: str = "default"):
    if score is None:
        return
    order = _submit_order_map[problem_info["order"]]
    stmt = post_upsert(Entry).values(
        {
         "account_id": account.id,
         "account_email": account.email,
         "account_name": account.nickname,
         "problem": problem_info["db_entry"],
         "score": score,
         "variant": variant,
         "submitted_at": datetime.now(timezone.utc)
        }
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["account_id", "variant", "problem"],
        set_={
            "score": stmt.excluded.score,
            "submitted_at": stmt.excluded.submitted_at
        },
        where=order(Entry.score, stmt.excluded.score)
    )
    async with engine.connect() as conn:
        await conn.execute(stmt)
        await conn.commit()


_render_order_map = {
    "lowest": asc,
    "highest": desc
}


def leaderboard_query(problem_info: dict, variant: str, limit: int = 10):
    """Top entries for a problem variant. Ties go to the earliest submission."""
    order = _render_order_map[problem_info["order"]]
    return select(Entry).where(Entry.problem == problem_info["db_entry"]) \
                        .where(Entry.variant == variant) \
                        .order_by(order(Entry.score),
                                  Entry.submitted_at.asc().nulls_last()) \
                        .limit(limit)


async def render_score(request: Request,
                       variant: str,
                       user: User,
                       problem_info: dict):
    statement = leaderboard_query(problem_info, variant)
    async with engine.connect() as conn:
        results = await conn.execute(statement)
        variant_option_names = []
        variant_funcs = []
        variant_data = []
        variant_func_to_route = []
        default_label = problem_info["variants"]["default"]["name"]
        for key, var in problem_info["variants"].items():
            variant_func_to_route.append((var["score_func"], key))
            variant_option_names.append(var["name"])
            variant_funcs.append(var["score_func"])
            variant_data.append((var["name"], var["score_func"]))
        return templates.TemplateResponse(
                request = request,
                name = problem_info["template"],
                context = {
                    "leaderboard": results.all(),
                    "user": user,
                    "problem_title": problem_info["title"],
                    "submission_type": problem_info["submission_type"],
                    "js_file": problem_info["js_file"],
                    "variant_labels": variant_option_names,
                    "variant_funcs": variant_funcs,
                    "variant_data": variant_data,
                    "default_name": default_label,
                    "variant_func_to_route": variant_func_to_route
                }
        )

async def render_board(request: Request,
                       variant: str, 
                       problem_info: dict):
    statement = leaderboard_query(problem_info, variant)
    async with engine.connect() as conn:
        results = await conn.execute(statement)
        variant_option_names = []
        variant_funcs = []
        for var in problem_info["variants"].values():
            variant_option_names.append(var["name"])
            variant_funcs.append(var["score_func"])
        return templates.TemplateResponse(
                request = request,
                name = "leaders.j2",
                context = {
                    "leaderboard": results.all(),
                }
        )



def register_problem(mod, problem_info):
    # Register default problem.
    get = router.get("/" + problem_info["route"], response_class=HTMLResponse)
    async def prob_page(request: Request,
                        variant: str = "default",
                        user: User=Depends(current_active_user)):
        return await render_score(request, variant, user, problem_info)
    get(prob_page)

    get_score = router.get(
        "/" + problem_info["route"] + "-scores",
        response_class=HTMLResponse
    )
    async def prob_page_raw(request: Request,
                        variant: str = "default",
                        user: User=Depends(current_active_user)):
        return await render_board(request, variant, problem_info)
    get_score(prob_page_raw)

    post = router.post("/" + problem_info["route"] + "-submit",
                       response_class=HTMLResponse)
    async def prob_submit(submission: Annotated[
                              str, Body(max_length=MAX_SUBMISSION_LENGTH)
                          ],
                          variant: Annotated[str, Body()] = "default",
                          user: User=Depends(current_active_user)):
        if user is None:
            raise HTTPException(status_code=401, detail="Not logged in")
        if variant not in problem_info["variants"]:
            raise HTTPException(status_code=400, detail="Unknown variant")
        # Problems can define their own `parse` in `score.py`.
        parse = getattr(mod, "parse",
                        parse_table[problem_info["submission_type"]])
        try:
            data = parse(submission)
        except ValueError:
            raise HTTPException(status_code=400, detail="Could not parse")
        score_func = getattr(
            mod, problem_info["variants"][variant]["score_func"]
        )
        score = await score_func(data)
        if score is None:
            raise HTTPException(status_code=400, detail="Invalid submission")
        await submit_score(score, user, problem_info, variant)
    post(prob_submit)


# Serves the files needed by the browser from each problem directory
# (currently only the compiled `score.js` and `image.svg`).
@router.get("/{problem_key}/{file_name}")
async def problem_asset(problem_key: str, file_name: str):
    if problem_key not in problem_registry:
        raise HTTPException(status_code=404)
    problem_root = os.path.realpath(os.path.join(problems_dir, problem_key))
    file_path = os.path.realpath(os.path.join(problem_root, file_name))
    if not file_path.startswith(problem_root + os.sep) \
            or not os.path.isfile(file_path) \
            or os.path.splitext(file_path)[1] not in (".js", ".svg"):
        raise HTTPException(status_code=404)
    return FileResponse(file_path)


for problem_key in sorted(os.listdir(path=problems_dir)):
    problem_path = os.path.join(problems_dir, problem_key)
    if not os.path.isfile(os.path.join(problem_path, "problem.json")):
        continue
    with open(os.path.join(problem_path, "problem.json"), 'r') as pe:
        problem_info = json.loads(pe.read())
    # Fields derived from the directory layout, so that problem authors only
    # need to supply the truly per-problem values in `problem.json`.
    problem_info["key"] = problem_key
    problem_info["template"] = problem_key + "/problem.j2"
    problem_info["js_file"] = "/problems/" + problem_key + "/score.js"
    problem_info["image"] = "/problems/" + problem_key + "/image.svg"
    problem_registry[problem_key] = problem_info
    pyfile = importlib.import_module(
            f"app.problems.{problem_key}.score"
    )
    register_problem(pyfile, problem_info)
