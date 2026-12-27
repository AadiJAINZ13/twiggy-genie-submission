"""Additional offline evaluation. No edits to the organizer samples."""
from collections import Counter
import asyncio, json, random
from twiggy_genie.planner import plan_search, Blocked
from twiggy_negotiate.rank import joint_frontier
from twiggy_catalog.__main__ import read_source

async def run():
    _,dishes,_=read_source()
    names=sorted({d["name"].lower().split(" (")[0] for d in dishes})
    results={}
    async def check(group,query,expected):
        counts=results.setdefault(group,[0,0])
        counts[1]+=1
        try:
            plan=await plan_search(query,False)
            ok=(bool(plan.clarify) if expected is None else
                not plan.clarify and all(getattr(plan,k)==v for k,v in expected.items()))
        except Blocked: ok=expected is None
        counts[0]+=int(ok)
    for name in names:
        for qty in (1,2,4):
            await check("catalogue",f"Find {qty} {name} under 650 within 35 minutes",
                        dict(q=name,quantity=qty,max_total=649,max_eta=35))
    for s in ("Find tofu bowls under 300","Find pizza in Delhi under 300",
              "Find pasta within 30 minutes or 20 minutes","find 2 dosas for three under 500",
              "veg under 400 no sesame","find pizza under 300 without peanuts and mystery ingredient"):
        await check("clarify_or_block",s,None)
    for s,fields in [("Find 2 dosas under 300",dict(q="dosa",quantity=2,max_total=299)),
                     ("Dosa for four under 300",dict(q="dosa",quantity=4,max_total=299)),
                     ("Find egg dishes under 300",dict(diet="egg",max_total=299))]:
        await check("language",s,fields)
    from twiggy_genie.grounding import menu
    index=menu()
    typo=Counter()
    for name in names:
        i=next(i for i in range(len(name)-1) if name[i]!=name[i+1] and " " not in name[i:i+2])
        sample=name[:i]+name[i+1]+name[i]+name[i+2:]
        guess=index.suggest(sample)
        typo["correct" if guess==name else "wrong" if guess else "abstain"]+=1
    insertions=Counter()
    for name in names:
        i=len(name)//3
        guess=index.suggest(name[:i]+name[i]+name[i:])
        insertions["correct" if guess==name else "wrong" if guess else "abstain"]+=1
    rng=random.Random(213)
    for _ in range(500):
        rows=[dict(subtotal_inr=rng.randrange(101,251),eta_minutes=rng.randrange(11,80)) for i in range(rng.randrange(35))]
        pairs={(r["subtotal_inr"],r["eta_minutes"]) for r in rows if r["subtotal_inr"]<=200}
        front=sorted(p for p in pairs if not any(q!=p and q[0]<=p[0] and q[1]<=p[1] for q in pairs))
        expected=[] if not front else list(dict.fromkeys([front[0],front[-1],min(front,key=lambda p:(max((p[0]-100)/100,(p[1]-10)/10),p))]))
        actual=joint_frontier(rows,100,10,200)
        assert [(p["max_total"],p["max_eta"]) for p in actual]==expected
    return dict(insertion_probe=dict(insertions),transposition_probe=dict(typo),groups=results,joint_oracle_trials=500)

if __name__=="__main__":
    print(json.dumps(asyncio.run(run())))
