"""Exercise the actual MCP transport with an isolated handoff database."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class Handoffs(unittest.IsolatedAsyncioTestCase):
    job = "TwoLayer_9e956b248b"

    @asynccontextmanager
    async def server(self, folder):
        code = (f"import server,pathlib;server.operator_flow.JOBS=pathlib.Path({folder!r});"
                "server.mcp.run(transport='stdio')")
        params = StdioServerParameters(command=sys.executable, args=["-c", code],
                                       cwd=str(Path(__file__).resolve().parent))
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            self.client = client
            yield

    async def call(self, tool, error=False, **args):
        result = await self.client.call_tool(tool, args)
        self.assertEqual(result.isError, error, result.content[0].text)
        if not error:
            return json.loads(result.content[0].text)

    async def answer(self, words, error=False):
        state = await self.call("operator_reply", error, job=self.job,
                                token=self.state["token"], reply=words)
        if not error:
            self.state = state

    async def test_manual_handoffs(self):
        with tempfile.TemporaryDirectory() as folder:
            async with self.server(folder):
                self.state = await self.call("operator_start", job=self.job)
                first = self.state["token"]
                await self.answer("继续", True)
                await self.answer("还没换好", True)
                await self.answer("已完成")
                await self.call("operator_reply", True, job=self.job, token=first, reply="已完成")
                step = self.state["current"]
                await self.answer("暂停")
            async with self.server(folder):
                self.assertEqual((await self.call("operator_status"))["active"], [self.state])
                await self.answer("已完成", True)
                await self.answer("恢复")
                self.assertEqual(self.state["current"], step)
                for word in ["已完成", "同墨续用", "已完成", "已完成", "已完成"]:
                    await self.answer(word)
                await self.answer("已完成", True)
                await self.answer("本层完成")
                self.assertEqual(self.state["current"]["layer"], 2)
                await self.answer("同墨续用", True)
                await self.answer("专用墨盒")
                await self.answer("已完成")
                self.assertIn("棉芯", self.state["current"]["action"])
                await self.answer("异常：缺少棉芯")
                await self.answer("换好了", True)
                await self.answer("恢复")
                await self.answer("换好了")
                self.assertIn("墨盒", self.state["current"]["action"])
                for word in ["换好了", "已完成", "已完成", "本层完成", "已完成", "已完成", "已完成"]:
                    await self.answer(word)
                self.assertEqual(self.state["status"], "completed")
                self.assertEqual((await self.call("operator_status"))["active"], [])
                self.state = await self.call("operator_start", job=self.job)
                for word in ["完成", "完成", "复用墨路", "完成"]:
                    await self.answer(word)
                self.assertIn("墨囊", self.state["current"]["action"])
                await self.answer("完成")
                self.assertIn("喷头", self.state["current"]["action"])
                await self.answer("取消流程")
                self.assertEqual(self.state["status"], "cancelled")
