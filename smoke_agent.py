"""Start an isolated demo sidecar and call diary and regional tools via MCP stdio."""
import asyncio, datetime, hashlib, json, os, secrets, socket, subprocess, sys, tempfile, uuid
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def run(token,port):
    params=StdioServerParameters(command=sys.executable,args=["agent_mcp.py"],env={"DIARY_TOKEN":token,"DIARY_PORT":str(port)})
    async with stdio_client(params) as (r,w), ClientSession(r,w) as s:
        await s.initialize()
        async def invoke(tool,**args):
            response=await s.call_tool(tool,args)
            assert not response.isError, response.content
            data=json.loads(response.content[0].text)
            if tool in ("regional_directory","local_brands"):
                return data
            assert data["status"]==200
            return data["result"]
        for market in ("UY","AR","MX","BR","PE","CO","CL","VE"):
            menu=await invoke("regional_directory",market=market)
            assert len(menu)==50 and sum(menu.values())==(50 if market in ("UY","AR") else 10)
        for market,expected in (("UY",266),("MX",270.5),("BR",262)):
            brand=await invoke("local_brands",market=market)
            assert "big-mac" in brand
            result=await invoke("preview_local_product",request=dict(market=market,item="big-mac",units=.5,confirmed=True))
            assert result["portion"]["kcal"]==expected
        incomplete=await invoke("preview_local_product",request=dict(market="BR",item="big-mac",grams=100,confirmed=True))
        assert incomplete.get("reason")=="unit_only" and "portion" not in incomplete
        unknown=await invoke("preview_local_product",request=dict(market="AR",item="big-mac",units=1,confirmed=True))
        assert unknown["status"]=="unknown"
        order=dict(market="VE",dish="Arepa dominó")
        assert (await invoke("preview_directory_entry",request=order))["status"]=="clarify"
        order.update(grams=dict(maiz=50,negros=60,queso=25,oil=0,sugar=0),fraction=.5,checked=True)
        portion=await invoke("preview_directory_entry",request=order)
        assert portion["status"]=="estimate" and abs(portion["portion"]["kcal"]*2-portion["batch"]["kcal"])<.02
        cn=await invoke("reference_dish",request=dict(dish="西红柿炒鸡蛋"))
        assert cn["status"]=="choose" and "portion" not in cn
        print("Regional MCP smoke OK")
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
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        proc=subprocess.Popen([sys.executable,"-m","uvicorn","agent_api:configured","--factory","--port",str(port),"--host","127.0.0.1"],env=env)
        try:
            import time
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("API failed to start")
                try:
                    with socket.create_connection(("127.0.0.1",port),.1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError()
            asyncio.run(run(token,port))
        finally:
            proc.terminate()
            proc.wait(timeout=10)
