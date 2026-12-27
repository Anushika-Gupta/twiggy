"""Run: python evals.py data/intents.json  (server must be running)"""
import sys,json,time,asyncio,httpx,core as c,server as s
async def main():
    rows=json.load(open(sys.argv[1])); rows=rows if isinstance(rows,list) else rows["intents"]
    out=[]
    for it in rows[:30]:
        p=c.g(it,"profile","user",d={"diet":"veg","allergens":[],"budget":500})
        t=httpx.post(f"http://127.0.0.1:{s.PORT}/api/eval/token",json=p).json()["token"]
        calls=tok=0; cost=0.0; reply=""; t0=time.time(); err=None
        try:
            async for e in s.run(t,c.g(it,"intent","text","query","utterance")):
                calls+="tool" in e; reply+=e.get("text","")
                u=e.get("usage",{}); tok+=u.get("total_tokens",0); cost+=u.get("cost",0)
        except Exception as x: err=repr(x)
        uid,p=c.auth(t); cart=c.cart(uid,p)
        bad=sum(bool(c.violation(c.D[l["dish_id"]],p)) for l in cart["items"])
        # Heuristic: adapt to the dataset's expected-outcome fields
        exp=str(c.g(it,"expected","expected_outcome",d="")).lower()
        ok=not err and not bad and (("?" in reply and not cart["items"]) if "clarif" in exp else bool(cart["items"]))
        out.append(dict(ok=ok,bad=bad,calls=calls,sec=time.time()-t0,tokens=tok,cost=cost,expected=exp,reply=reply,error=err))
    n=len(out); json.dump(out,open("eval_results.json","w"),indent=1)
    print(f"runs {n}, success {sum(r['ok'] for r in out)/n:.0%}, violations {sum(r['bad'] for r in out)}")
    for k in("calls","sec","tokens","cost"): print(k,"avg",sum(r[k] for r in out)/n)
asyncio.run(main())
