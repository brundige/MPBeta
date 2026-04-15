# Mountain Project Beta - Climbing Route Planner

A comprehensive climbing route planning system that uses weather conditions, route characteristics, and user preferences to recommend optimized climbing days.

> **📌 NEW**: See `PROJECT_SUMMARY.md` for a complete overview of the implementation and all features!

## ✅ Project Status

**COMPLETE** - All goals from `intent.md` have been implemented, documented, and tested.

---

## 📋 What This Does

### 1. **Crag Analysis**
Analyze any climbing area (crag) to get:
- Routes grouped by difficulty grade
- Routes grouped by quality (star ratings)
- Route characteristics (overhang, slab, crack, etc.)
- Sun exposure by hour of day

### 2. **Weather-Aware Recommendations**
Get route recommendations based on weather conditions:
- **Hot & Sunny**: Recommends shaded routes with overhangs
- **Cold & Sunny**: Recommends sunny routes for warmth
- **Rainy**: Recommends protected routes (overhangs, steep)
- **Neutral**: Routes ranked by grade and quality only

### 3. **Intelligent Route Ranking**
Routes scored on:
- Grade match (30 pts)
- Quality/stars (40 pts)
- Style preferences (20 pts)
- Weather suitability (25 pts)
- **Total: 0-115 points**

### 4. **Day Plan Optimization**
Creates an optimized climbing day plan:
- Selects best routes for your preferences
- Orders routes by proximity (nearest-neighbor algorithm)
- Minimizes driving time
- Maximizes climbing time

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd C:\Users\chrisb\Desktop\MPBeta
pip install -r requirements.txt
```

### 2. Start the API Server
```bash
python -m uvicorn app.main:app --reload
```

The server runs at: `http://localhost:8000`

### 3. Make API Calls
```bash
# Analyze a crag
curl 'http://localhost:8000/analytics/crag/summary?area_id=red-river-gorge'

# Get weather-adjusted recommendations
curl 'http://localhost:8000/analytics/crag/weather-adjusted?area_id=red-river-gorge&grade=5.10a&target_date=2026-03-25'

# Plan a climbing day
curl 'http://localhost:8000/planner/dayplan?area_id=red-river-gorge&grade=5.10a&limit=8'

# Compare crags
curl 'http://localhost:8000/analytics/crag/compare?area_ids=red-river-gorge&area_ids=rumbling-bald'
```

### 4. Test with Python
```bash
python test_api.py
```

---

## 📚 Documentation

| Document | Purpose |
|----------|---------|
| **`intent.md`** | Goals and completion status |
| **`IMPLEMENTATION.md`** | Architecture and technical details |
| **`QUICK_REFERENCE.md`** | API reference and quick lookup |
| **`EXAMPLES.md`** | Usage tutorials with detailed examples |
| **`COMPLETION_REPORT.md`** | Implementation summary |
| **`DATE_FORMAT_FIX.md`** | Curl command format help |

**Start here:** Read `EXAMPLES.md` for detailed tutorials!

---

## 🏗️ Architecture

```
app/
├── services/
│   ├── analytics.py          ⭐ NEW - Crag analysis & statistics
│   ├── helper.py             ⭐ ENHANCED - User preferences & scoring
│   ├── recommend.py          - Recommendation engine
│   ├── weather.py            - Weather forecasting
│   ├── sun.py                - Sun exposure calculations
│   └── geo.py                - Geographic utilities
├── routers/
│   ├── analytics.py          ⭐ NEW - Analytics endpoints
│   ├── planner.py            - Day planning endpoints
│   ├── routes.py             - Route CRUD
│   ├── areas.py              - Area CRUD
│   ├── search.py             - Search endpoints
│   └── scraper.py            - Data scraping
└── main.py                   ⭐ ENHANCED - Added analytics router
```

---

## 📡 API Endpoints

### Analytics Endpoints

#### `/analytics/crag/summary`
Get comprehensive analysis of a crag
```bash
curl 'http://localhost:8000/analytics/crag/summary?area_id=red-river-gorge&target_date=2026-03-25'
```

#### `/analytics/crag/compare`
Compare multiple crags side-by-side
```bash
curl 'http://localhost:8000/analytics/crag/compare?area_ids=red-river-gorge&area_ids=rumbling-bald'
```

#### `/analytics/crag/weather-adjusted`
Get weather-aware route recommendations
```bash
curl 'http://localhost:8000/analytics/crag/weather-adjusted?area_id=red-river-gorge&grade=5.10a&target_date=2026-03-25'
```

#### `/analytics/characteristics/by-route`
Get route features (overhang, slab, crack, etc.)
```bash
curl 'http://localhost:8000/analytics/characteristics/by-route?route_id=route123'
```

### Planner Endpoints

#### `/planner/recommend`
Get route recommendations for an area
```bash
curl 'http://localhost:8000/planner/recommend?area_id=red-river-gorge&grade=5.10a'
```

#### `/planner/dayplan`
Get optimized day plan with route ordering
```bash
curl 'http://localhost:8000/planner/dayplan?area_id=red-river-gorge&grade=5.10a&limit=8'
```

---

## 📊 Scoring System

Routes are scored on 4 factors (0-115 points possible):

### 1. Grade Match (0-30 pts)
- Exact match: 30 pts
- Within 1-2 grades: 15 pts
- Within range: 5 pts

### 2. Quality/Stars (0-40 pts)
- Star rating × 10
- 4 stars = 40 pts

### 3. Style Preference (0-20 pts)
- Match to user's preferred climbing styles
- Index position in preference array acts as multiplier

### 4. Weather Suitability (0-25 pts)
- **Hot & Sunny**: (1 - sun_ratio) × 20 + overhang_bonus
- **Cold & Sunny**: sun_ratio × 20
- **Rainy**: overhang_bonus or face_penalty
- **Neutral**: +10 baseline

---

## 🌞 Route Characteristics

Automatically detected from route descriptions:
- **Overhang** - Steep, protected climbing
- **Slab** - Face climbing
- **Crack** - Crack climbing variants
- **Chimney** - Chimney climbing
- **Dihedral** - Corner climbing
- **Jug** - Routes with positive holds
- **Pockets** - Pocket climbing
- **Sloper** - Sloper-heavy routes

---

## 🌡️ Weather Conditions

The system classifies conditions based on temperature, precipitation, and cloud cover:

| Condition | Recommended Routes | Strategy |
|-----------|-------------------|----------|
| `hot_sunny` | Shaded routes with overhangs | Avoid sun, stay cool |
| `cold_sunny` | Sunny routes | Get warmth from sun |
| `rainy` | Protected/overhang routes | Minimize rain exposure |
| `neutral` | Grade & quality focused | Standard ranking |

---

## 📍 Data Requirements

For full functionality, routes need:
- ✅ **GPS coordinates** (latitude, longitude) - For sun/weather analysis
- ✅ **Star rating** (0-4) - For quality ranking
- ✅ **Grade** (YDS format: 5.9, 5.10a, etc.)
- ✅ **additional_info** - For characteristic extraction (parsed from the "Type:" row: route style keywords, height)
- ✅ **description** (`Text`, nullable) - Full route description scraped from the Froala editor div (`div.fr-view`) on Mountain Project route pages; used alongside `additional_info` for characteristic detection

---

## 🧪 Testing

### Run the test script
```bash
python test_api.py
```

### Manual testing with curl
```bash
# Test with today's date
curl 'http://localhost:8000/analytics/crag/summary?area_id=red-river-gorge'

# Test with specific date (ISO 8601 format)
curl 'http://localhost:8000/analytics/crag/weather-adjusted?area_id=red-river-gorge&grade=5.10a&target_date=2026-03-25'
```

### Date Format
Use **ISO 8601 format** (YYYY-MM-DD):
- ✅ `2026-03-25` - Correct
- ✅ `2026-03-25T14:30:00` - Correct (with time)
- ❌ `03/25/2026` - Wrong (US format)

---

## ⚙️ Configuration

User preferences are in `app/services/helper.py`:

```python
user_preferences = {
    'grade_max': '5.10a',          # Maximum difficulty
    'grade_min': '5.9',             # Minimum difficulty
    'location': 'red-river-gorge',  # Preferred location
    'climb_type': 'sport',          # sport, trad, boulder
    'mode': 'project',              # project, warmup, on_sight
    'style_preference': ['technical', 'endurance'],  # Preferred styles (order matters)
    'min_quality': 2,               # Minimum star rating
}
```

---

## 🗄️ Database Migrations (Alembic)

Schema changes are managed with [Alembic](https://alembic.sqlalchemy.org/). The setup uses an **async SQLAlchemy** engine — standard Alembic docs apply, but the `env.py` wraps migrations in `asyncio.run()`.

### Initial setup / applying migrations

```bash
# Apply all pending migrations to bring the DB up to date
alembic upgrade head
```

Run this after pulling changes that include new migration files in `alembic/versions/`.

### Configuration

| File | Purpose |
|------|---------|
| `alembic.ini` | DB URL (`sqlalchemy.url`), script location, logging |
| `alembic/env.py` | Async migration runner; imports `Base.metadata` from `app.models.database` for autogenerate |
| `alembic/versions/` | Individual migration scripts |

The default DB URL in `alembic.ini` is:
```
sqlalchemy.url = sqlite+aiosqlite:///./mountainproject.db
```

Change this line if you are targeting a different database.

### Creating a new migration

After modifying a model in `app/models/database.py`:

```bash
# Auto-generate a migration from model changes
alembic revision --autogenerate -m "short_description_of_change"

# Review the generated file in alembic/versions/, then apply it
alembic upgrade head
```

### Rolling back

```bash
# Downgrade one step
alembic downgrade -1

# Downgrade to a specific revision
alembic downgrade <revision_id>
```

---

## 🚀 Next Steps

1. **For Users**: See `EXAMPLES.md` for detailed tutorials
2. **For Developers**: See `IMPLEMENTATION.md` for architecture details
3. **For API Users**: See `QUICK_REFERENCE.md` for endpoint reference
4. **For Testing**: Run `python test_api.py`

---

## 🐛 Troubleshooting

### "No routes returned"
- Ensure area_id is correct
- Check that routes in database have GPS coordinates

### "Weather not fetching"
- Verify internet connection (uses Open-Meteo API, free)
- Check latitude/longitude in database

### "Date parsing error"
- Use ISO 8601 format: `YYYY-MM-DD`
- See `DATE_FORMAT_FIX.md` for curl examples

### "API not starting"
- Check Python version (3.8+)
- Install dependencies: `pip install -r requirements.txt`
- Run: `python -m uvicorn app.main:app --reload`

---

## 📈 Performance

Typical response times:
- Crag summary: <100ms
- Day plan: <500ms
- Full request with weather: 1-2s

Suitable for:
- ~50 routes per crag
- Real-time API responses
- Web/mobile app backends

---

## 📄 License

Mountain Project Beta - Climbing Route Planner
Part of the Mountain Project climbing database project.

---

## ✨ Features Summary

- ✅ Crag analysis by grade, quality, characteristics
- ✅ Sun exposure calculation by hour
- ✅ Weather-aware route recommendations
- ✅ Comprehensive route scoring (0-115 pts)
- ✅ Day plan optimization (nearest-neighbor)
- ✅ Multi-crag comparison
- ✅ Route characteristic extraction
- ✅ User preference management
- ✅ RESTful API
- ✅ Extensive documentation
- ✅ Test utilities

---

## 🎯 Goals Completed

| Goal | Status | Files |
|------|--------|-------|
| Crag analysis | ✅ Complete | `analytics.py`, `/analytics/crag/summary` |
| Route characteristics | ✅ Complete | `analytics.py`, `/analytics/characteristics/*` |
| Sun exposure by hour | ✅ Complete | `analytics.py`, `sun.py` |
| Weather conditions | ✅ Complete | `weather.py`, `recommend.py` |
| Hot/cold/rainy logic | ✅ Complete | `analytics.py`, `helper.py` |
| Route scoring | ✅ Complete | `helper.py`, `recommend.py` |
| Route ranking | ✅ Complete | `helper.py`, `analytics.py` |
| Proximity sorting | ✅ Complete | `geo.py` |
| Day plan optimization | ✅ Complete | `/planner/dayplan` |

**ALL GOALS COMPLETE** ✅

---

For more information, see:
- `IMPLEMENTATION.md` - Technical architecture
- `EXAMPLES.md` - Usage tutorials
- `QUICK_REFERENCE.md` - API quick reference
- `intent.md` - Original goals (now complete)
