#!/usr/bin/env python3
"""
Test script for the Mountain Project Beta API
Tests the weather-adjusted recommendations endpoint
"""

import httpx
import json
from datetime import date

async def test_weather_adjusted():
    """Test the /analytics/crag/weather-adjusted endpoint"""

    url = "http://localhost:8000/analytics/crag/weather-adjusted"
    params = {
        "area_id": "red-river-gorge",
        "grade": "5.10a",
        "target_date": str(date.today()),  # Use today's date
        "limit": 10
    }

    print(f"Testing endpoint: {url}")
    print(f"Parameters: {json.dumps(params, indent=2)}")
    print("-" * 80)

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url, params=params)

            print(f"Status Code: {response.status_code}")
            print("-" * 80)

            if response.status_code == 200:
                data = response.json()
                print("✅ Success! Response:")
                print(json.dumps(data, indent=2))

                # Print summary
                print("\n" + "=" * 80)
                print("SUMMARY:")
                print(f"Area: {data.get('area')}")
                print(f"Date: {data.get('date')}")
                print(f"Condition: {data.get('condition')}")
                print(f"Weather: {data.get('weather_summary')}")
                print(f"Total routes in area: {data.get('total_routes_in_area')}")
                print(f"Routes recommended: {len(data.get('recommended', []))}")

                if data.get('recommended'):
                    print("\nTop 3 recommendations:")
                    for i, route in enumerate(data.get('recommended', [])[:3], 1):
                        print(f"  {i}. {route['name']} ({route['grade']}) - Score: {route['score']}")

            else:
                print("❌ Error! Response:")
                print(response.text)

    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nNote: Ensure the API server is running:")
        print("  python -m uvicorn app.main:app --reload")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_weather_adjusted())
