"""Verify obstacle clearance and continuous separation of pedestrian circuits."""

from collections import Counter
from itertools import combinations
import math

from pedestrians import LOOP_SECONDS, POPULATION, WalkSpace, edges, sample


def clearance(route,first,second):
    """Exact Euclidean minimum between two interpolated walkers over a lap."""
    shift = (second-first) % route["times"][-1]
    timing = route["times"]
    end = timing[-1]
    # Between consecutive movement keys the relative velocity is constant.
    breaks = sorted(set(timing)|{(t-shift)%end for t in timing[:-1]})
    positions = []
    for t in breaks:
        ax,ay,*_ = sample(route,t)
        bx,by,*_ = sample(route,t+shift)
        positions.append((ax-bx,ay-by))
    minimum = math.inf
    for (ax,ay),(bx,by) in zip(positions,positions[1:]):
        dx,dy = bx-ax,by-ay
        velocity = dx*dx+dy*dy
        u = max(0.,min(1.,-(ax*dx+ay*dy)/velocity)) if velocity else 0.
        minimum = min(minimum,(ax+u*dx)**2+(ay+u*dy)**2)
    return math.sqrt(minimum)


def validate_crowd(world,data):
    space = WalkSpace(world)
    routes = data["routes"]
    assert len({r["id"] for r in routes})==len(routes)
    people = [p for r in routes for p in r["people"]]
    assert data["count"]==len(people)==sum(POPULATION.values())
    assert len({p[0] for p in people})==len(people)
    assert data["loopSeconds"]==LOOP_SECONDS
    min_gap,max_speed = math.inf,0.
    for route in routes:
        period = route["times"][-1]
        timing,coords = route["times"],route["geometry"]
        allowed = route["crossings"]
        assert LOOP_SECONDS % period==0
        assert len(coords)==len(route["yaw"])==len(timing)-1
        assert all(space.roads[r]["region"]==route["region"] and space.roads[r]["type"] in ("street","avenue")
                   for r in allowed),route["id"]
        assert not allowed or route["category"]=="sidewalk"
        assert space.clear(coords,allowed,route["raised"],route["terrain"],reserve=True),route["id"]
        for (a,b),start,end in zip(edges(coords),timing[:-1],timing[1:],strict=True):
            speed = math.dist(a,b)/(end-start)
            assert .60 < speed < 1.66, (route["id"],speed)
            max_speed = max(max_speed,speed)
        for ident,phase,color,scale in route["people"]:
            assert 0 <= phase < period and 0 <= color < len(data["rig"]["appearances"]) and .85 < scale < 1.15,ident
        for a,b in combinations(route["people"],2):
            gap = clearance(route,a[1],b[1])
            assert gap > .78, (route["id"], a[0], b[0], gap)
            min_gap = min(min_gap,gap)
    all_sites = {site for r in routes for site in r["sites"]}
    assert {park["id"] for park in world.parks} <= all_sites
    assert {p["id"] for p in world.pois if p["kind"] in ("stadium","hospital","school","university","library","sports",
                                                      "lookout","pier","island","islands")} <= all_sites
    distribution = Counter(r["region"] for r in routes for p in r["people"])
    return {"pedestrians": len(people), "walkRoutes": len(routes), "pedestriansByRegion": dict(distribution),
            "urbanCrossingRoutes": sum(bool(r["crossings"]) for r in routes),
            "minimumSameRouteSpacingM": round(min_gap,3), "maximumWalkingSpeedMps":round(max_speed,3)}
