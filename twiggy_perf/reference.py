"""Step 28 search retained for parity and performance comparison only."""
from sqlalchemy.orm import selectinload
from twiggy_catalog.models import Dish, Restaurant
from twiggy_search.api import travel


def reference_matches(db, query, filters):
    query = query.where(Dish.spice_level.between(filters.min_spice, filters.max_spice))
    if filters.diet == "jain":
        query = query.where(Dish.veg_type == "veg", Dish.jain_friendly.is_(True))
    elif filters.diet != "any":
        query = query.where(Dish.veg_type == filters.diet)
    if filters.max_total is not None:
        query = query.where(Dish.price * filters.quantity <= filters.max_total)
    if filters.q:
        query = query.where(Dish.name.icontains(filters.q, autoescape=True))
    if filters.cuisine:
        query = query.where(Restaurant.cuisine.icontains(filters.cuisine, autoescape=True))
    if filters.restaurant_q:
        query = query.where(Restaurant.name.icontains(filters.restaurant_q, autoescape=True))
    query = query.options(selectinload(Dish.allergens)).order_by(
        Dish.rating.desc(), Dish.price, Dish.id)
    excluded = set(filters.exclude)
    results = []
    for dish, restaurant in db.execute(query):
        tags = sorted(tag.allergen for tag in dish.allergens)
        if excluded.intersection(tags):
            continue
        minutes = travel(restaurant, filters)
        eta = None if minutes is None else minutes + dish.prep_minutes
        if filters.max_eta is not None and eta > filters.max_eta:
            continue
        results.append(dict(id=dish.id, name=dish.name, restaurant_id=restaurant.id,
                            restaurant_name=restaurant.name, veg_type=dish.veg_type,
                            jain_friendly=dish.jain_friendly, spice_level=dish.spice_level,
                            allergens=tags, price=dish.price, quantity=filters.quantity,
                            subtotal_inr=dish.price * filters.quantity, rating=dish.rating,
                            prep_minutes=dish.prep_minutes, eta_minutes=eta))
    return results

