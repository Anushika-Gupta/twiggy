import json,os,time,sqlite3,secrets,hashlib,math,threading
db=sqlite3.connect(os.getenv("DB","twiggy.db"),check_same_thread=False); L=threading.RLock()
db.executescript("""create table if not exists users(id integer primary key,email unique,pw,profile);
create table if not exists tokens(h primary key,uid);
create table if not exists carts(uid primary key,items);
create table if not exists confirms(id primary key,uid,snap,exp,used);
create table if not exists orders(id primary key,uid,data,created,cancelled);""")
def q(s,*a):
    with L: r=db.execute(s,a).fetchall(); db.commit(); return r
def load(n):
    d=json.load(open(f"data/{n}.json")); return d if isinstance(d,list) else d[n]
def g(o,*k,d=None):
    return next((o[x] for x in k if o.get(x) is not None),d)
def yes(v): return str(v).lower() in("true","1","yes","veg")
def words(v): return {x.strip().lower().rstrip("s") for x in (v.replace(";",",").split(",") if isinstance(v,str) else v or []) if x.strip() and x.strip().lower()!="none"}
R={str(g(r,"id","restaurant_id")):r for r in load("restaurants")}
D={str(g(d,"id","dish_id")):d for d in load("dishes")}

def signup(profile,email=None,pw=None):
    s=secrets.token_hex(16); h=s+":"+hashlib.scrypt(pw.encode(),salt=s.encode(),n=16384,r=8,p=1).hex() if pw else None
    with L:
        c=db.execute("insert into users(email,pw,profile) values(?,?,?)",(email,h,json.dumps(profile))); db.commit()
    return token(c.lastrowid)
def token(uid):
    t=secrets.token_urlsafe(32); q("insert into tokens values(?,?)",hashlib.sha256(t.encode()).hexdigest(),uid); return t
def login(email,pw):
    for uid,h in q("select id,pw from users where email=?",email):
        s,x=h.split(":")
        if secrets.compare_digest(x,hashlib.scrypt(pw.encode(),salt=s.encode(),n=16384,r=8,p=1).hex()): return token(uid)
    raise ValueError("Wrong email or password")
def auth(t):
    r=q("select u.id,u.profile from tokens t join users u on u.id=t.uid where h=?",hashlib.sha256(t.encode()).hexdigest())
    if not r: raise ValueError("Invalid token")
    return r[0][0],json.loads(r[0][1])

def violation(d,p):
    if "allergens" not in d and p.get("allergens"): return "allergen data missing"
    bad=words(d.get("allergens"))&words(p.get("allergens"))
    if bad: return "contains "+", ".join(bad)
    veg=yes(g(d,"is_veg","veg","diet_type")); diet=p.get("diet","veg")
    if diet=="veg" and not veg: return "not vegetarian"
    if diet=="jain" and not(veg and yes(g(d,"is_jain","jain_friendly","jain"))): return "not Jain"
    if diet=="eggetarian" and not(veg or yes(g(d,"is_egg","contains_egg")) or str(g(d,"diet_type","veg")).lower() in("egg","eggetarian")): return "not eggetarian"
def is_open(r):
    v=g(r,"is_open","open")
    if v is not None: return yes(v)
    a,b=g(r,"opens_at","open_time"),g(r,"closes_at","close_time")
    if not a: return True
    n=time.strftime("%H:%M",time.gmtime(time.time()+19800))
    return a<=n<b if a<b else n>=a or n<b
def eta(r,p,prep=None):
    prep=float(prep or g(r,"prep_time","prep_time_min",d=20))
    loc=g(r,"location",d=r); la,lo=(g(loc,"lat","latitude"),g(loc,"lon","lng","longitude")) if isinstance(loc,dict) else (None,None)
    km=4.0
    if la and p.get("lat"): km=111*math.hypot(float(la)-p["lat"],(float(lo)-p["lon"])*math.cos(math.radians(p["lat"])))
    return round(prep+km*3)
def dish(i,p):
    d=D[i]; r=R[str(d["restaurant_id"])]
    # descriptions are never returned: injected text cannot reach a model
    return dict(dish_id=i,name=d["name"][:60],restaurant_id=str(d["restaurant_id"]),restaurant=r["name"][:60],price=float(d["price"]),
      spice=str(g(d,"spice_level","spice",d="")),eta=eta(r,p,g(d,"prep_time","prep_time_min")),rating=float(g(d,"rating",d=g(r,"rating",d=0))),open=is_open(r))
def search(p,query="",cuisine="",max_price=None,min_rating=0,max_eta=None,veg_only=False):
    out=[]
    for i,d in D.items():
        r=R[str(d["restaurant_id"])]; x=dish(i,p)
        text=f'{d["name"]} {g(d,"cuisine",d="")} {g(r,"cuisine","cuisines",d="")} {r["name"]}'.lower()
        if violation(d,p) or not x["open"] or (p.get("city") and str(g(r,"city",d=p["city"])).lower()!=p["city"].lower()): continue
        if any(w not in text for w in query.lower().split()) or cuisine.lower() not in text: continue
        if (max_price and x["price"]>max_price) or x["rating"]<min_rating or (max_eta and x["eta"]>max_eta) or (veg_only and not yes(g(d,"is_veg","veg","diet_type"))): continue
        out.append(x)
    return sorted(out,key=lambda x:(-x["rating"],x["eta"]))[:12]
def cart(uid,p):
    r=q("select items from carts where uid=?",uid); items=json.loads(r[0][0]) if r else {}
    lines=[dict(dish(i,p),qty=n) for i,n in items.items()]
    return dict(items=lines,total=sum(l["price"]*l["qty"] for l in lines),eta=max((l["eta"] for l in lines),default=0))
def set_item(uid,p,i,qty):
    with L:
        items={l["dish_id"]:l["qty"] for l in cart(uid,p)["items"]}
        if qty<=0: items.pop(i,None)
        else:
            if i not in D: raise ValueError("Unknown dish")
            v=violation(D[i],p)
            if v: raise ValueError("Blocked: "+v)
            x=dish(i,p)
            if not x["open"]: raise ValueError("Restaurant is closed")
            if any(dish(j,p)["restaurant_id"]!=x["restaurant_id"] for j in items): raise ValueError("One restaurant per cart; remove other items first")
            items[i]=min(qty,20)
        q("replace into carts values(?,?)",uid,json.dumps(items))
    return cart(uid,p)
def check(uid,p):
    c=cart(uid,p)
    if not c["items"]: raise ValueError("Cart is empty")
    for l in c["items"]:
        v=violation(D[l["dish_id"]],p) or (None if l["open"] else "restaurant is closed")
        if v: raise ValueError(l["name"]+": "+v)
    return c
def preview(uid,p):
    c=check(uid,p); cid=secrets.token_hex(8)
    q("insert into confirms values(?,?,?,?,0)",cid,uid,json.dumps(c["items"]),time.time()+300)
    return dict(c,confirmation_id=cid,high_value=c["total"]>2000,over_budget=c["total"]>p.get("budget",1e9))
def place(uid,p,cid,confirm_high_value=False):
    with L:
        r=q("select snap from confirms where id=? and uid=? and used=0 and exp>?",cid,uid,time.time())
        if not r: raise ValueError("Missing, used or expired confirmation id")
        c=check(uid,p)
        if json.loads(r[0][0])!=c["items"]: raise ValueError("Cart changed; preview again")
        if c["total"]>2000 and not confirm_high_value: raise ValueError("Above ₹2000: ask the user again, then set confirm_high_value")
        oid=secrets.token_hex(6)
        q("update confirms set used=1 where id=?",cid)
        q("insert into orders values(?,?,?,?,0)",oid,uid,json.dumps(c),time.time()); q("delete from carts where uid=?",uid)
    return track(uid,oid)
def track(uid,oid):
    r=q("select data,created,cancelled from orders where id=? and uid=?",oid,uid)
    if not r: raise ValueError("No such order")
    S=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
    s="CANCELLED" if r[0][2] else S[min(4,int((time.time()-r[0][1])/float(os.getenv("SIM_STEP",30))))]
    return dict(order_id=oid,status=s,**json.loads(r[0][0]))
def cancel(uid,oid):
    with L:
        if track(uid,oid)["status"] not in("PLACED","ACCEPTED"): raise ValueError("Too late to cancel")
        q("update orders set cancelled=1 where id=?",oid)
    return track(uid,oid)
