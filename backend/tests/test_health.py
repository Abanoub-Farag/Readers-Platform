import unittest

from app.presentation.health import health, router


class HealthTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_response(self):
        self.assertEqual(await health(), {"status": "ok"})

    def test_health_route_registered(self):
        self.assertTrue(any(route.path == "/health" for route in router.routes))
