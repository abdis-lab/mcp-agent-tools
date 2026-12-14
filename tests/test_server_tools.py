import httpx
import pytest

from src.server.tools.math_tool import calculate
from src.server.tools.sql_tool import run_query
from src.server.tools.weather_tool import WeatherToolError, get_weather


async def test_sql_select_returns_rows():
    out = await run_query("SELECT name, city FROM customers WHERE city = 'Seattle' ORDER BY id")
    assert out["columns"] == ["name", "city"]
    assert [r[0] for r in out["rows"]] == ["Ava Thompson", "Mia Chen", "Amara Okafor"]


async def test_sql_join_and_aggregate():
    out = await run_query(
        "SELECT p.name, SUM(o.quantity * p.unit_price) AS revenue FROM orders o "
        "JOIN products p ON p.id = o.product_id WHERE o.status != 'cancelled' "
        "GROUP BY p.name ORDER BY revenue DESC LIMIT 1"
    )
    assert out["rows"][0][0] == "27in Monitor"  # 3 monitors * 279.50


async def test_sql_seeded_dataset_has_20_plus_records():
    counts = await run_query(
        "SELECT (SELECT COUNT(*) FROM customers) + (SELECT COUNT(*) FROM products) "
        "+ (SELECT COUNT(*) FROM orders) + (SELECT COUNT(*) FROM inventory)"
    )
    assert counts["rows"][0][0] >= 20


def test_math_basic_and_functions():
    assert calculate("(279.5 * 2) * 1.1")["result"] == 614.9
    assert calculate("sqrt(144) + 3")["result"] == 15.0
    assert calculate("max(3, 9, 4) // 2")["result"] == 4


def _weather_transport(timeout=False):
    def handler(request: httpx.Request) -> httpx.Response:
        if timeout:
            raise httpx.ReadTimeout("slow", request=request)
        if "geocoding" in request.url.host:
            return httpx.Response(200, json={"results": [{"name": "Seattle", "country": "United States", "latitude": 47.6, "longitude": -122.3}]})
        return httpx.Response(200, json={"current": {"temperature_2m": 7.4, "wind_speed_10m": 12.1, "weather_code": 61, "time": "2026-12-13T21:00"}})

    return httpx.MockTransport(handler)


async def test_weather_parses_open_meteo():
    out = await get_weather("Seattle", transport=_weather_transport())
    assert out["location"] == "Seattle, United States"
    assert out["temperature_c"] == 7.4 and out["conditions"] == "light rain"


async def test_weather_timeout_is_a_clean_error():
    with pytest.raises(WeatherToolError, match="timed out"):
        await get_weather("Seattle", transport=_weather_transport(timeout=True))
