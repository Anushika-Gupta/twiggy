"""python test_app.py : guardrails plus a live MCP round trip on sample data"""
import os,sys,json,tempfile,shutil,subprocess,time,asyncio,httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
here=os.path.dirname(os.path.abspath(__file__)); tmp=tempfile.mkdtemp(); os.mkdir(tmp+"/data")
shutil.copytree(here+"/static",tmp+"/static")
def dish(i,veg,al,price): return dict(id=i,restaurant_id="r1",name="Dish "+i,price=price,is_veg=veg,allergens=al)
json.dump([dict(id="r1",name="Test Kitchen",city="Pune",is_open=True)],open(tmp+"/data/restaurants.json","w"))
json.dump([dish("ok",True,[],300),dish("nut",True,["peanuts"],100),dish("meat",False,[],100),dish("big",True,[],2500)],open(tmp+"/data/dishes.json","w"))
env=dict(os.environ,PORT="8765"); srv=subprocess.Popen([sys.executable,here+"/server.py"],cwd=tmp,env=env)
B="http://127.0.0.1:8765"
async def main():
    t=httpx.post(B+"/api/eval/token",json={"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}).json()["token"]
    async with streamablehttp_client(B+"/mcp",headers={"Authorization":"Bearer "+t}) as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            call=s.call_tool
            assert len((await s.list_tools()).tools)==8
            for bad in("nut","meat"): assert (await call("add_to_cart",{"dish_id":bad})).isError
            assert (await call("place_order",{"confirmation_id":"fake"})).isError
            assert not (await call("add_to_cart",{"dish_id":"big"})).isError
            cid=(await call("preview_order",{})).structuredContent["confirmation_id"]
            assert (await call("place_order",{"confirmation_id":cid})).isError
            res=await call("place_order",{"confirmation_id":cid,"confirm_high_value":True}); assert not res.isError,res.content
            assert (await call("place_order",{"confirmation_id":cid,"confirm_high_value":True})).isError
            oid=res.structuredContent["order_id"]
            assert (await call("cancel_order",{"order_id":oid})).structuredContent["status"]=="CANCELLED"
    assert httpx.get(B+"/").status_code==200
    print("ALL TESTS PASSED")
try:
    for _ in range(50):
        try: httpx.get(B+"/"); break
        except httpx.TransportError: time.sleep(.2)
    asyncio.run(main())
finally: srv.terminate()
