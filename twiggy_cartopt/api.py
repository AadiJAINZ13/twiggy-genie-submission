"""Authenticated comparison and explicitly requested atomic same-name cart swap."""
import hashlib
import json
import secrets
from types import SimpleNamespace
from fastapi import APIRouter, HTTPException
from pydantic import Field
from twiggy_auth.app import User, app
from twiggy_orders.app import Preview
from twiggy_orders import service as svc
from twiggy_search.api import travel
from .rank import rank

router=APIRouter(tags=["Smart cart comparison"])


class CompareRequest(Preview):
    q: str=Field("",max_length=80)
    cuisine: str=Field("",max_length=60)
    restaurant_q: str=Field("",max_length=80)


class SwapRequest(CompareRequest):
    dish_id: str=Field(pattern=r"^D[0-9]{4}$")
    offer_token: str=Field(pattern=r"^[0-9a-f]{64}$")


def fingerprint(uid, profile, request, current, option):
    value=dict(owner=uid,profile=profile.model_dump(),request=request,current=current,option=option)
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def details(db,key):
    return db.execute("""SELECT d.*, r.name restaurant_name,r.cuisine,r.lat,r.lng,r.city,r.is_open
      FROM catalog.dishes d JOIN catalog.restaurants r ON r.id=d.restaurant_id WHERE d.id=?""",(key,)).fetchone()


def eligible(d, line, body):
    return (
        all(not getattr(body,k) or getattr(body,k).casefold() in d[col].casefold()
            for k,col in (("q","name"),("cuisine","cuisine"),("restaurant_q","restaurant_name")))
        and not set(line["allergens"]).intersection(body.exclude)
        and body.min_spice<=d["spice_level"]<=body.max_spice
        and (body.diet=="any" or (body.diet=="jain" and d["veg_type"]=="veg" and d["jain_friendly"])
             or d["veg_type"]==body.diet)
    )


def display(d,line,body):
    return dict(dish_id=d["id"],name=d["name"],restaurant_id=d["restaurant_id"],restaurant_name=d["restaurant_name"],
                quantity=line["quantity"],unit_inr=line["unit_inr"],total_inr=line["line_inr"],
                eta_minutes=travel(SimpleNamespace(lat=d["lat"],lng=d["lng"]),body)+d["prep_minutes"],
                allergens=line["allergens"],rating=d["rating"],veg_type=d["veg_type"],spice_level=d["spice_level"])


def compare(db,uid,body):
    rev,lines=svc.cart(db,uid)
    if rev!=body.revision or len(lines)!=1:
        raise HTTPException(409,"Compare requires an unchanged single-dish cart.")
    profile=svc.profile(db,uid)
    original=svc.price(db,profile,rev,lines)
    line=original["items"][0]; d=details(db,line["dish_id"])
    if not eligible(d,line,body):
        raise HTTPException(409,"Current cart does not match the requested search filters.")
    current=display(d,line,body)
    if ((body.max_total is not None and current["total_inr"]>body.max_total) or
        (body.max_eta is not None and current["eta_minutes"]>body.max_eta)):
        raise HTTPException(409,"Current cart exceeds requested limits.")
    candidates=[]
    # Exact same catalogue name/variant, not semantic substitution or altered portions.
    keys=db.execute("""SELECT d.id FROM catalog.dishes d JOIN catalog.restaurants r ON r.id=d.restaurant_id
       WHERE d.name=? COLLATE NOCASE AND r.city=? AND r.is_open=1 AND d.id<>?""",
       (d["name"],profile.city,d["id"])).fetchall()
    for key, in keys:
        replacement=details(db,key)
        try:
            view=svc.price(db,profile,rev,{key:line["quantity"]})
        except HTTPException:
            continue
        item=view["items"][0]
        if not eligible(replacement,item,body):
            continue
        option=display(replacement,item,body)
        if ((body.max_total is not None and option["total_inr"]>body.max_total) or
            (body.max_eta is not None and option["eta_minutes"]>body.max_eta)):
            continue
        candidates.append(option)
    request=body.model_dump(exclude={"dish_id","offer_token"})
    choices=rank(current,candidates)
    for option in choices:
        option["offer_token"]=fingerprint(uid,profile,request,current,option)
    return dict(revision=rev,current=current,options=choices,simulated=True,
                notice="Same catalogue name and quantity, not a guarantee of identical ingredients. Review tags. Cart unchanged.")


@router.post("/cart/compare")
def compare_cart(body:CompareRequest,user:User):
    with svc.transaction() as db:
        return compare(db,user["id"],body)


@router.post("/cart/swap")
def swap_cart(body:SwapRequest,user:User):
    uid=user["id"]
    with svc.transaction() as db:
        result=compare(db,uid,body)
        choice=next((x for x in result["options"] if x["dish_id"]==body.dish_id and
                     secrets.compare_digest(x["offer_token"],body.offer_token)),None)
        if choice is None:
            raise HTTPException(409,"Offer changed or unavailable. Compare again.")
        rev=result["revision"]
        quantities={choice["dish_id"]:choice["quantity"]}
        view=svc.price(db,svc.profile(db,uid),rev+1,quantities)
        if view["total_inr"]!=choice["total_inr"]:
            raise HTTPException(409,"Price changed. Compare again.")
        svc.save(db,uid,rev+1,quantities)
        return view


app.include_router(router)
