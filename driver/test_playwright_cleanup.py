import asyncio
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

if "colorama" not in sys.modules:
    colorama_stub = types.ModuleType("colorama")
    colorama_stub.init = lambda *args, **kwargs: None
    colorama_stub.Fore = types.SimpleNamespace(
        GREEN="",
        RED="",
        YELLOW="",
        BLUE="",
        CYAN="",
        MAGENTA="",
        WHITE="",
        BLACK="",
        RESET="",
    )
    colorama_stub.Back = types.SimpleNamespace(RESET="")
    colorama_stub.Style = types.SimpleNamespace(BRIGHT="", RESET_ALL="")
    sys.modules["colorama"] = colorama_stub

if "bs4" not in sys.modules:
    bs4_stub = types.ModuleType("bs4")

    class DummyBeautifulSoup:
        def __init__(self, *args, **kwargs):
            pass

    bs4_stub.BeautifulSoup = DummyBeautifulSoup
    sys.modules["bs4"] = bs4_stub

from driver.playwright_driver import PlaywrightController
from driver.wxarticle import WXArticleFetcher


class TestPlaywrightCleanup(unittest.TestCase):
    def test_close_continues_when_page_close_fails(self):
        async def run_test():
            controller = PlaywrightController()
            controller._page = AsyncMock()
            controller._context = AsyncMock()
            controller._browser = AsyncMock()
            controller._playwright = AsyncMock()
            page = controller._page
            context = controller._context
            browser = controller._browser
            playwright = controller._playwright

            controller._page.close.side_effect = RuntimeError("page close failed")

            await controller.close()

            page.close.assert_awaited_once()
            context.close.assert_awaited_once()
            browser.close.assert_awaited_once()
            playwright.stop.assert_awaited_once()
            self.assertIsNone(controller._page)
            self.assertIsNone(controller._context)
            self.assertIsNone(controller._browser)
            self.assertIsNone(controller._playwright)
            self.assertEqual(controller.metrics.cleanup_failures, 1)

        asyncio.run(run_test())

    def test_fetcher_close_targets_active_controller(self):
        created_controllers = []

        class FakeController:
            def __init__(self, *args, **kwargs):
                self.page = None
                self.close_calls = 0
                created_controllers.append(self)

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc_val, exc_tb):
                await self.close()

            async def open_url(self, url, timeout=0):
                return False

            async def close(self):
                self.close_calls += 1

            async def Close(self):
                await self.close()

        async def run_test():
            with patch("driver.wxarticle.PlaywrightController", FakeController):
                fetcher = WXArticleFetcher()
                await fetcher.get_article_content("https://mp.weixin.qq.com/s/test")
                await fetcher.Close()

            self.assertEqual(len(created_controllers), 1)
            self.assertEqual(created_controllers[0].close_calls, 2)

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
