# core logic

user_preferences = {
    'grade_max': '5.10a',
    'grade_min': '5.9',
    'location': 'red-river-gorge',
    'climb_type': 'sport',
    'mode': 'project',  # 'project', 'pyrami', 'on_sight'
    'style_preference': ['technical', 'endurance'],  # ordered by preference (low to high)
    'min_quality': 2,  # minimum star rating
}


# get_user_preferences() would typically fetch user preferences from a database or an API
def get_user_preferences(user_id):
    # For demonstration, we return the hardcoded preferences
    return user_preferences


def filter_climbs(climbs, preferences):
    """Filter climbs based on user preferences.

    Args:
        climbs: List of climb dicts with 'grade', 'location', 'rating' fields
        preferences: User preferences dict

    Returns:
        Filtered list of climbs meeting the criteria
    """
    filtered_climbs = []
    for climb in climbs:
        # Grade check
        if not (preferences['grade_max'] >= climb['grade'] >= preferences['grade_min']):
            continue

        # Location check
        if climb['location'] != preferences['location']:
            continue

        # Quality check (minimum star rating)
        if climb.get('rating', 0) < preferences.get('min_quality', 0):
            continue

        filtered_climbs.append(climb)

    return filtered_climbs


def modify_ranking(style_preference, climb):
    """Calculate a score modifier based on route characteristics and user style preferences.

    The score increases by the route's rating (stars) multiplied by the index position
    of the matching style in the preference array. Higher indices = higher preference.

    Args:
        style_preference: List of preferred styles ordered by preference
        climb: Climb dict with 'characteristics' list and 'rating' field

    Returns:
        Score modifier (float)
    """
    score = 0
    if not climb.get('characteristics'):
        return score

    # Check each characteristic of the climb
    for char in climb['characteristics']:
        if char in style_preference:
            # Use the index position in the array as a multiplier
            index = style_preference.index(char)
            # Multiply stars by (index + 1) so first preference gets 1x, second gets 2x, etc
            score += climb.get('rating', 0) * (index + 1)

    return score


def score_climb_comprehensive(climb, preferences, condition="neutral", target_date=None):
    """Comprehensive scoring function combining all factors.

    Scores a climb based on:
    1. Grade match (30 points)
    2. Quality/Rating (40 points)
    3. Style preference (20 points)
    4. Weather/condition suitability (25 points)

    Args:
        climb: Climb dict with grade, rating, characteristics, sun_hours, shade_hours
        preferences: User preferences dict
        condition: "hot_sunny", "cold_sunny", "rainy", or "neutral"
        target_date: Date for sun/shade calculations

    Returns:
        Total score (float)
    """
    score = 0.0

    # 1. Grade match (0-30 points)
    grade_scores = _calculate_grade_score(
        climb.get('grade'),
        preferences.get('grade_min'),
        preferences.get('grade_max')
    )
    score += grade_scores

    # 2. Quality/Rating (0-40 points)
    rating = climb.get('rating', 0) or 0
    score += min(rating * 10, 40)

    # 3. Style preference match (0-20 points)
    style_score = modify_ranking(
        preferences.get('style_preference', []),
        climb
    )
    score += min(style_score, 20)

    # 4. Weather/Condition suitability (0-25 points)
    condition_score = _calculate_condition_score(climb, condition)
    score += condition_score

    return round(score, 1)


def _calculate_grade_score(grade, min_grade, max_grade):
    """Calculate score based on how well the grade matches preferences.

    Exact match to preferred grade = 30 points
    Close match (within 1-2 grades) = 15 points
    Outside range = 0 points
    """
    if not grade or not min_grade or not max_grade:
        return 0

    grade_order = _yds_order()
    g_idx = grade_order.get(grade.strip())
    min_idx = grade_order.get(min_grade.strip())
    max_idx = grade_order.get(max_grade.strip())

    if g_idx is None or min_idx is None or max_idx is None:
        return 0

    # Check if within range
    if not (min_idx <= g_idx <= max_idx):
        return 0

    # Calculate distance from preferred grade
    # Assume preferred grade is between min and max (use max as preferred)
    preferred_idx = max_idx
    distance = abs(g_idx - preferred_idx)

    if distance == 0:
        return 30  # exact match
    elif distance <= 2:
        return 15  # close match
    else:
        return 5  # within range but not preferred


def _calculate_condition_score(climb, condition):
    """Score based on weather condition suitability.

    Considers sun/shade exposure and route characteristics.
    """
    score = 0

    sun_hours = climb.get('sun_hours', 0)
    shade_hours = climb.get('shade_hours', 0)
    total_hours = sun_hours + shade_hours if (sun_hours + shade_hours) > 0 else 1
    sun_ratio = sun_hours / total_hours

    if condition == "hot_sunny":
        # Prefer shade (0-20 points)
        score += (1 - sun_ratio) * 20
        # Bonus for overhangs (protection from sun)
        if "overhang" in climb.get('characteristics', []):
            score += 5
    elif condition == "cold_sunny":
        # Prefer sun (0-20 points)
        score += sun_ratio * 20
    elif condition == "rainy":
        # Prefer overhangs and steep routes (0-25 points)
        chars = climb.get('characteristics', [])
        if "overhang" in chars:
            score += 25
        else:
            score -= 5
    else:
        # Neutral: no condition bonus
        score += 10

    return round(score, 1)


def _yds_order() -> dict:
    """Return a dict mapping YDS grade strings to ordinal positions."""
    grades = [
        "5.0", "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7", "5.8",
        "5.9", "5.9+",
        "5.10a", "5.10b", "5.10c", "5.10d", "5.10",
        "5.11a", "5.11b", "5.11c", "5.11d", "5.11",
        "5.12a", "5.12b", "5.12c", "5.12d", "5.12",
        "5.13a", "5.13b", "5.13c", "5.13d", "5.13",
        "5.14a", "5.14b", "5.14c", "5.14d", "5.14",
        "5.15a", "5.15b", "5.15c", "5.15d", "5.15",
    ]
    return {g: i for i, g in enumerate(grades)}


def rank_climbs(climbs, preferences, condition="neutral", limit=20):
    """Score and rank climbs based on all factors.

    Args:
        climbs: List of climb dicts
        preferences: User preferences dict
        condition: Weather condition
        limit: Max climbs to return

    Returns:
        Sorted list of top climbs with scores
    """
    scored_climbs = []

    for climb in climbs:
        score = score_climb_comprehensive(climb, preferences, condition)
        climb_copy = dict(climb)
        climb_copy['score'] = score
        scored_climbs.append(climb_copy)

    # Sort by score (desc), then rating (desc), then grade
    ranked = sorted(
        scored_climbs,
        key=lambda c: (-c['score'], -(c.get('rating') or 0))
    )

    return ranked[:limit]


