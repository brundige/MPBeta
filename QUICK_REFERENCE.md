# Quick Reference Guide

## Key Files

| File | Purpose | Key Functions |
|------|---------|----------------|
| `app/services/analytics.py` | Crag analysis & summaries | `analyze_crag()`, `parse_route_characteristics()`, `get_weather_adjusted_recommendations()` |
| `app/routers/analytics.py` | Analytics API endpoints | `/crag/summary`, `/crag/compare`, `/crag/weather-adjusted` |
| `app/services/helper.py` | User preferences & scoring | `score_climb_comprehensive()`, `modify_ranking()`, `rank_climbs()` |
| `app/services/weather.py` | Weather forecasting | `get_forecast()`, `classify_conditions()` |
| `app/services/sun.py` | Sun exposure calculations | `get_hourly_exposure()` |
| `app/services/geo.py` | Proximity & route ordering | `nearest_neighbor_order()`, `haversine()` |
| `app/routers/planner.py` | Day planning | `/recommend`, `/dayplan` |

---

## API Endpoints

### Analytics
- `GET /analytics/crag/summary` - Crag statistics
- `GET /analytics/crag/compare` - Multi-crag comparison
- `GET /analytics/crag/weather-adjusted` - Weather-aware recommendations
- `GET /analytics/characteristics/by-route` - Route features

### Planner
- `GET /planner/recommend` - Route recommendations by condition
- `GET /planner/dayplan` - Optimized climbing day plan

---

## Scoring System

| Factor | Points | How it Works |
|--------|--------|--------------|
| Grade Match | 0-30 | Exact=30, Close=15, In range=5 |
| Quality (Stars) | 0-40 | Rating × 10 |
| Style Preference | 0-20 | Index position as multiplier |
| Weather Suitability | 0-25 | Condition-based (hot/cold/rain) |
| **Total** | **0-115** | Final score determines ranking |

---

## Weather Conditions

| Condition | Route Type | Strategy |
|-----------|-----------|----------|
| `hot_sunny` | Shaded routes | Prioritize shade, bonus for overhangs |
| `cold_sunny` | Sunny routes | Prioritize sun exposure |
| `rainy` | Protected routes | Prefer overhangs, penalize open faces |
| `neutral` | Any type | Grade + quality only |

---

## Route Characteristics

Routes are analyzed for these features:
- `overhang` - Steep, protected climbing
- `slab` - Face climbing
- `crack` - Crack climbing (finger/fist/hand)
- `chimney` - Chimney climbing
- `dihedral` - Corner climbing
- `jug` - Positive hold routes
- `pockets` - Pocket climbing
- `sloper` - Sloper-heavy routes

Features extracted from route `additional_info` field.

---

## Common Queries

### Get crag overview
```bash
curl 'http://localhost:8000/analytics/crag/summary?area_id=red-river-gorge'
```

### Plan a climbing day
```bash
curl 'http://localhost:8000/planner/dayplan?area_id=red-river-gorge&grade=5.10a&limit=8'
```

### Check weather-adjusted routes
```bash
curl 'http://localhost:8000/analytics/crag/weather-adjusted?area_id=red-river-gorge&grade=5.10a'
```

### Compare climbing areas
```bash
curl 'http://localhost:8000/analytics/crag/compare?area_ids=red-river-gorge&area_ids=rumbling-bald'
```

---

## Data Flow

```
User Request
    ↓
/analytics endpoint
    ├→ Load routes from DB
    ├→ Parse characteristics
    ├→ Calculate sun exposure
    ├→ Score by condition
    ├→ Rank by preference
    └→ Return analytics + recommendations
```

---

## Scoring Logic

```python
# 1. Grade match (0-30)
grade_score = {
    'exact match': 30,
    'close match (±1-2)': 15,
    'in range': 5,
    'out of range': 0
}

# 2. Quality (0-40)
quality_score = rating × 10

# 3. Weather (0-25)
if hot_sunny:
    weather_score = (1 - sun_ratio) × 20 + overhang_bonus
elif cold_sunny:
    weather_score = sun_ratio × 20
elif rainy:
    weather_score = overhang_bonus - open_face_penalty
else:  # neutral
    weather_score = 10

# 4. Style (0-20)
style_score = sum(rating × (index+1) for matching_chars)

# Total = grade + quality + weather + style
```

---

## Example Response

```json
{
  "area": "Red River Gorge",
  "date": "2026-03-25",
  "condition": "hot_sunny",
  "weather_summary": {
    "high_f": 78,
    "low_f": 65
  },
  "recommended": [
    {
      "order": 1,
      "name": "Madness",
      "grade": "5.10d",
      "rating": 3.8,
      "characteristics": ["overhang", "technical"],
      "sun_hours": 4,
      "shade_hours": 6,
      "score": 85.5,
      "travel_miles": 0.0
    },
    {
      "order": 2,
      "name": "Fury",
      "grade": "5.10c",
      "rating": 3.6,
      "characteristics": ["slab", "endurance"],
      "sun_hours": 2,
      "shade_hours": 8,
      "score": 82.1,
      "travel_miles": 0.8
    }
  ],
  "total_travel_miles": 2.3
}
```

---

## Testing Tips

1. **Ensure routes have GPS coordinates** - Required for sun/weather analysis
2. **Populate additional_info fields** - Needed for characteristic extraction
3. **Test with target_date** - For sun exposure calculations
4. **Check weather API access** - Uses Open-Meteo (free, no key needed)
5. **Verify grade strings** - Use standard YDS format (5.9, 5.10a, etc)

---

## Extending the System

To add new features:

### Add new characteristic
1. Add keyword to `CHARACTERISTICS_KEYWORDS` in `analytics.py`
2. Keywords are matched case-insensitively against `additional_info`

### Add new scoring factor
1. Create `_calculate_xxx_score()` in `helper.py`
2. Add to `score_climb_comprehensive()`
3. Return points between 0-25

### Add new weather condition
1. Add case to `_calculate_condition_score()`
2. Update `classify_conditions()` in `weather.py` if needed
3. Document in goals

---

## Performance Notes

- **Nearest-neighbor algorithm**: O(n²) - suitable for <100 routes
- **Sun exposure**: Calculated per-route on request
- **Weather forecast**: Cached per location (could add caching layer)
- **Characteristic parsing**: O(n) string search per route

For large datasets (>1000 routes per crag), consider:
- Pre-calculating sun exposure
- Caching characteristic parses
- Using database indexes on grade/rating
