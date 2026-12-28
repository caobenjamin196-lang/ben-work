"""Start an isolated demo sidecar and call all seven tools via MCP stdio."""
import asyncio, datetime, hashlib, json, os, secrets, socket, subprocess, sys, tempfile, uuid
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def run(token):
    params=StdioServerParameters(command=sys.executable,args=["agent_mcp.py"],env={"DIARY_TOKEN":token})
    async with stdio_client(params) as (r,w), ClientSession(r,w) as s:
        await s.initialize()
        async def invoke(tool,**args):
            response=await s.call_tool(tool,args)
            assert not response.isError, response.content
            data=json.loads(response.content[0].text)
            assert data["status"]==200
            return data["result"]
        label=await invoke("lookup_food_label",request=dict(query="Conaprole 常温全脂奶",amount=300,unit="ml"))
        assert label["record"]["calories"]==186
        today=datetime.date.today()-datetime.timedelta(days=2)
        day=today.isoformat()
        meal=dict(description="全脂牛奶",items=[dict(name="全脂牛奶",grams=200,key="milk_whole")])
        assert (await invoke("preview_meal",meal=meal))["record"]["calories"]==122
        entry=dict(meal,day=day,kind="breakfast",request_id=str(uuid.uuid4()))
        assert (await invoke("log_meal",entry=entry))["created"]
        assert not (await invoke("log_meal",entry=entry))["created"]
        await invoke("log_exercise",entry=dict(activity="walk",day=day,burned=200,request_id=str(uuid.uuid4())))
        summary=await invoke("daily_summary",day=day)
        assert (summary["count"],summary["burned"],summary["calories"])==(2,200,122)
        period=await invoke("period_summary",start=day,end=(today+datetime.timedelta(days=1)).isoformat())
        assert period["days_with_meals"]==1
        undo=await invoke("revise_entry",edit=dict(request_id=entry["request_id"],expected_version=1,replacement=None))
        assert undo["removed"] and (await invoke("daily_summary",day=day))["count"]==1
        doubtful=dict(description="炸鸡",items=[dict(name="炸鸡",grams=100,key="chicken_breast")],day=day,kind="lunch",request_id=str(uuid.uuid4()),reviewed=True)
        assert (await invoke("log_meal",entry=doubtful))["status"]=="pending"
        after=await invoke("daily_summary",day=day)
        assert (after["count"],after["pending"])==(1,1)
        print("MCP demo OK",summary)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        token=secrets.token_urlsafe(32)
        cfg={hashlib.sha256(token.encode()).hexdigest():dict(uid="demo",agent="test",scopes=["entries:undo","summary:read","meals:write","exercise:write","preview"],expires="2099-01-01T00:00:00+00:00")}
        env=dict(os.environ,AGENT_STORE="demo",AGENT_DEMO_DB=tmp+"/demo.db",AGENT_GRANTS=json.dumps(cfg))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",8765))
        proc=subprocess.Popen([sys.executable,"-m","uvicorn","agent_api:configured","--factory","--port","8765","--host","127.0.0.1"],env=env)
        try:
            import time
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("API failed to start")
                try:
                    with socket.create_connection(("127.0.0.1",8765),.1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError()
            asyncio.run(run(token))
        finally:
            proc.terminate()
            proc.wait(timeout=10)
