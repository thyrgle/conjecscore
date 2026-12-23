from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse 
from fastapi.staticfiles import StaticFiles

from sqlalchemy import select, asc, desc

from .dependencies import templates
from .db import User, Entry, engine, create_db_and_tables
from .schemas import UserCreate, UserRead, UserUpdate

from .users import auth_backend, fastapi_users, current_active_user
from .users import router as users_router
from .routers.problems import problems as probs


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Not needed if you setup a migration system like Alembic
    await create_db_and_tables()
    yield

app = FastAPI(lifespan=lifespan)

app.include_router(
    # pyrefly: ignore
    fastapi_users.get_auth_router(auth_backend),
    prefix="/auth/jwt", 
    tags=["auth"]
)
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_reset_password_router(),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_verify_router(UserRead),
    prefix="/auth",
    tags=["auth"],
)
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)
app.mount("/static", StaticFiles(directory="static"), name="static")
app.include_router(users_router)
app.include_router(probs.router)


@app.get("/login", response_class=HTMLResponse)
async def login(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.j2",
        context={}
    )


@app.get("/register", response_class=HTMLResponse)
async def new_account(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="newaccount.j2",
        context={}
    )


@app.get("/problems", response_class=HTMLResponse)
async def problems(request: Request,
                   user: User=Depends(current_active_user)):
    return templates.TemplateResponse(
            request = request,
            name = "problems.j2",
            context = {
                "user": user,
                "problems": probs.problem_registry
            }
    )


@app.get("/users", response_class=HTMLResponse)
async def users(request: Request,
                user: User=Depends(current_active_user)):
    statement = select(User.nickname)
    async with engine.connect() as conn:
        names = await conn.execute(statement)
        return templates.TemplateResponse(
                request = request,
                name = "users.j2",
                context = {
                    "user": user,
                    "names": names.all()
                }
        )


_render_order_map = {
    "lowest": asc,
    "highest": desc
}


@app.get("/me", response_class=HTMLResponse)
async def me(request: Request,
             user: User=Depends(current_active_user)):
    if user is None:
        raise HTTPException(status_code=404)
    score_lookup: dict[str, float] = {}
    normalized: dict[str, float] = {}
    cumulative = 0.0
    LOW = 100
    HIGH = 200
    MAG = HIGH - LOW
    for problem in probs.problem_registry.keys():
        db_entry = probs.problem_registry[problem]["db_entry"]
        order = probs.problem_registry[problem]["order"]
        op_order = "lowest" if order == "highest" else "highest"
        order = _render_order_map[order]
        op_order = _render_order_map[op_order]
        query = select(Entry) \
               .where(Entry.account_id == user.id) \
               .where(Entry.problem == db_entry) \
               .where(Entry.variant == "default")
        best_query = select(Entry).where(Entry.problem == db_entry) \
                                  .where(Entry.variant == "default") \
                                  .order_by(order(Entry.score)).limit(1)
        async with engine.connect() as conn:
            results = await conn.execute(query)
            results = results.all()
            if len(results) == 0:
                score_lookup[db_entry] = -1.0
            else:
                score_lookup[db_entry] = results[0].score
            best_results = await conn.execute(best_query)
            best_results = best_results.all()
            if len(results) == 0:
                normalized[db_entry] = -1.0
            else:
                if score_lookup[db_entry] == -1.0:
                    normalized[db_entry] = -1.0
                best = best_results[0].score
                yours = results[0].score
                if best >= yours:
                    try:
                        normalized[db_entry] = max(
                            0, LOW + MAG * (yours / best)
                        )
                        cumulative += normalized[db_entry]
                    except ZeroDivisionError:
                        # Best entry and only 1 entry
                        normalized[db_entry] = HIGH * 1.0
                        cumulative += HIGH
                else:
                    try:
                        normalized[db_entry] = max(
                            0, LOW + MAG * (best / yours)
                        )
                        cumulative += normalized[db_entry]
                    except ZeroDivisionError:
                        # Best entry and only 1 entry
                        normalized[db_entry] = HIGH * 1.0
                        cumulative += HIGH

    return templates.TemplateResponse(
            request = request,
            name = "profile.j2",
            context = {
                "user": user,
                "problems": probs.problem_registry,
                "scores": score_lookup,
                "norm_scores": normalized,
                "cumulative": cumulative
            }
    )

# Pages that are only useful while logged in, so logout should not return to them.
LOGIN_ONLY_PAGES = {"/me"}


def safe_logout_redirect(next_url: str | None) -> str:
    # Only allow local paths to avoid an open redirect (e.g. "//evil.com").
    if (
        not next_url
        or not next_url.startswith("/")
        or next_url.startswith("//")
        or "\\" in next_url
        or next_url in LOGIN_ONLY_PAGES
    ):
        return "/problems"
    return next_url


@app.get("/logout", response_class=HTMLResponse)
def logout(request: Request, next: str | None = None):
    response = RedirectResponse(
        url=safe_logout_redirect(next),
    )
    response.delete_cookie("fastapiusersauth")
    return response


@app.exception_handler(404)
def not_found_error(request: Request, exc: HTTPException):
    return templates.TemplateResponse(
            request = request,
            name = "notfound.j2",
            context = {}
    )


@app.get("/about", response_class=HTMLResponse)
async def about(request: Request,
                user: User=Depends(current_active_user)):
    return templates.TemplateResponse(
            request = request,
            name = "about.j2",
            context = {
                "user": user
            }
    )


@app.get("/norm", response_class=HTMLResponse)
async def norm(request: Request,
                user: User=Depends(current_active_user)):
    return templates.TemplateResponse(
            request = request,
            name = "norm.j2",
            context = {
                "user": user
            }
    )


@app.get("/", response_class=HTMLResponse)
async def root(request: Request,
               user: User=Depends(current_active_user)):
    return templates.TemplateResponse(
            request = request,
            name = "index.j2",
            context = {
                "user": user
            }
    )
