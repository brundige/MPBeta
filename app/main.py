
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import engine, get_db
from app.models.database import Area, Base, Grade, GradeSystem, Route, RouteType, route_types
from app.routers import analytics, areas, planner, routes, scraper, search
from app.scrapers.http_client import close_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown: close HTTP client
    await close_client()


app = FastAPI(
    title="Mountain Project DB",
    description=(
        "A clone of the Mountain Project database. "
        "Scrapes climbing areas and routes from mountainproject.com "
        "and exposes them via a REST API."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(areas.router)
app.include_router(routes.router)
app.include_router(search.router)
app.include_router(scraper.router)
app.include_router(planner.router)
app.include_router(analytics.router)


@app.get("/", response_class=HTMLResponse)
async def home(
        page: int = 1,
        per_page: int = 100,
        type: str | None = None,
        db: AsyncSession = Depends(get_db),
):
    """Render the main dashboard page with pagination and type filter."""
    # Base query for counting
    count_q = select(func.count(Route.mp_id))
    if type:
        count_q = count_q.where(
            Route.mp_id.in_(
                select(route_types.c.route_id).where(route_types.c.route_type == type)
            )
        )
    count_result = await db.execute(count_q)
    total_routes = count_result.scalar() or 0

    total_pages = max(1, (total_routes + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    offset = (page - 1) * per_page

    # Routes joined with Area and YDS grade, sorted by area name then grade
    q = (
        select(Route, Area.name.label("area_name"), Grade.value.label("yds_grade"))
        .outerjoin(Area, Route.area_id == Area.mp_id)
        .outerjoin(Grade, (Grade.route_id == Route.mp_id) & (Grade.system == GradeSystem.yds))
    )
    if type:
        q = q.where(
            Route.mp_id.in_(
                select(route_types.c.route_id).where(route_types.c.route_type == type)
            )
        )
    q = q.order_by(Area.name.asc(), Grade.value.asc(), Route.name.asc()).limit(per_page).offset(offset)

    route_rows = await db.execute(q)
    rows = route_rows.all()

    # Build table rows with area grouping
    table_rows = ""
    current_area = None
    for i, (route, area_name, yds_grade) in enumerate(rows):
        area_display = area_name or "Unknown Area"
        # Insert area header row when area changes
        if area_display != current_area:
            current_area = area_display
            area_escaped = area_display.replace("&", "&amp;").replace("<", "&lt;")
            table_rows += (
                f"<tr class='area-row'>"
                f"<td colspan='4'>{area_escaped}</td>"
                f"</tr>\n"
            )
        grade_display = yds_grade or "—"
        name_escaped = route.name.replace("&", "&amp;").replace("<", "&lt;")
        row_num = offset + i + 1
        # Star rating display
        stars = route.rating or 0.0
        full = int(stars)
        half = 1 if (stars - full) >= 0.3 else 0
        empty = 4 - full - half
        star_html = ("&#9733;" * full) + ("&#189;" if half else "") + ("&#9734;" * empty)
        star_display = f"{star_html} <span class='star-num'>{stars:.1f}</span>"
        table_rows += (
            f"<tr>"
            f"<td class='row-num'>{row_num}</td>"
            f"<td>{name_escaped}</td>"
            f"<td class='grade'>{grade_display}</td>"
            f"<td class='stars'>{star_display}</td>"
            f"</tr>\n"
        )

    # Pagination links
    type_param = f"&type={type}" if type else ""

    def page_link(p, label):
        if p == page:
            return f"<span class='pg active'>{label}</span>"
        return f"<a class='pg' href='/?page={p}&per_page={per_page}{type_param}'>{label}</a>"

    pagination = ""
    if total_pages > 1:
        parts = []
        if page > 1:
            parts.append(page_link(page - 1, "&laquo; Prev"))
        # Show page numbers around current
        start = max(1, page - 3)
        end = min(total_pages, page + 3)
        if start > 1:
            parts.append(page_link(1, "1"))
            if start > 2:
                parts.append("<span class='pg dots'>...</span>")
        for p in range(start, end + 1):
            parts.append(page_link(p, str(p)))
        if end < total_pages:
            if end < total_pages - 1:
                parts.append("<span class='pg dots'>...</span>")
            parts.append(page_link(total_pages, str(total_pages)))
        if page < total_pages:
            parts.append(page_link(page + 1, "Next &raquo;"))
        pagination = " ".join(parts)

    showing_start = offset + 1 if total_routes > 0 else 0
    showing_end = min(offset + per_page, total_routes)

    # Build type filter toggles
    type_options = [
        ("All", None),
        ("Sport", "Sport"),
        ("Trad", "Trad"),
        ("Boulder", "Boulder"),
        ("TopRope", "TopRope"),
        ("Aid", "Aid"),
        ("Ice", "Ice"),
        ("Mixed", "Mixed"),
        ("Alpine", "Alpine"),
        ("Snow", "Snow"),
    ]
    toggles = ""
    for label, value in type_options:
        active = "active" if type == value else ""
        href = f"/?per_page={per_page}" + (f"&type={value}" if value else "")
        toggles += f'<a class="toggle {active}" href="{href}">{label}</a>\n'

    filter_label = f"Showing: {type}" if type else "Showing: All types"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mountain Project DB</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #1a1a2e; color: #e0e0e0; padding: 2rem; }}
        h1 {{ color: #4fc3f7; margin-bottom: 0.25rem; }}
        .stats {{ color: #aaa; font-size: 1.1rem; margin-bottom: 1.5rem; }}
        table {{ width: 100%; border-collapse: collapse; background: #16213e; border-radius: 8px; overflow: hidden; }}
        thead {{ background: #0f3460; position: sticky; top: 0; }}
        th {{ padding: 12px 16px; text-align: left; font-weight: 600; color: #4fc3f7; }}
        td {{ padding: 10px 16px; border-top: 1px solid #1a1a2e; }}
        tr:hover {{ background: #1a2a4a; }}
        .row-num {{ color: #555; font-size: 0.85rem; width: 50px; }}
        .grade {{ font-weight: 600; color: #e9b44c; }}
        .stars {{ color: #f5c518; font-size: 1rem; white-space: nowrap; }}
        .star-num {{ color: #aaa; font-size: 0.85rem; margin-left: 4px; }}
        .area-row td {{ background: #0d1b3e; color: #4fc3f7; font-weight: 700; font-size: 0.95rem; padding: 10px 16px; border-top: 2px solid #4fc3f7; letter-spacing: 0.3px; }}
        .pagination {{ margin-top: 1.5rem; display: flex; gap: 4px; align-items: center; flex-wrap: wrap; }}
        .pg {{ padding: 6px 12px; background: #16213e; border-radius: 4px; color: #4fc3f7; text-decoration: none; font-size: 0.9rem; }}
        .pg:hover {{ background: #0f3460; }}
        .pg.active {{ background: #4fc3f7; color: #1a1a2e; font-weight: 700; }}
        .pg.dots {{ background: none; color: #555; }}
        .filters {{ margin-bottom: 1.5rem; display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }}
        .toggle {{ padding: 6px 14px; background: #16213e; border-radius: 4px; color: #aaa; text-decoration: none; font-size: 0.9rem; transition: all 0.15s; }}
        .toggle:hover {{ background: #0f3460; color: #e0e0e0; }}
        .toggle.active {{ background: #4fc3f7; color: #1a1a2e; font-weight: 700; }}
    </style>
</head>
<body>
    <h1>Mountain Project DB</h1>
    <div class="filters">{toggles}</div>
    <p class="stats">{total_routes:,} routes ({filter_label}) &mdash; showing {showing_start:,}&ndash;{showing_end:,}</p>
    <table>
        <thead>
            <tr>
                <th>#</th>
                <th>Route Name</th>
                <th>Grade (YDS)</th>
                <th>Rating</th>
            </tr>
        </thead>
        <tbody>
            {table_rows if table_rows else '<tr><td colspan="4" style="text-align:center;padding:2rem;color:#888;">No routes yet. Start a scrape from <a href="/docs" style="color:#4fc3f7;">/docs</a></td></tr>'}
        </tbody>
    </table>
    <div class="pagination">{pagination}</div>
</body>
</html>"""
    return HTMLResponse(content=html)
