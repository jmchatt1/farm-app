from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Any
import sqlite3
import json
import os

app = FastAPI(title="Farm Manager")

DB_PATH = "farms.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS farms (
            id TEXT PRIMARY KEY,
            name TEXT,
            acres REAL,
            county TEXT,
            operator TEXT,
            entity TEXT,
            arrangement TEXT,
            crop TEXT,
            landowner_name TEXT,
            notes TEXT,
            pi REAL,
            corn_aph REAL,
            soy_aph REAL,
            efficiency REAL,
            arr_data TEXT,
            boundary TEXT,
            boundary_name TEXT,
            elevation_data TEXT,
            elevation_summary TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS landowners (
            id TEXT PRIMARY KEY,
            name TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            zip TEXT,
            phone TEXT,
            email TEXT,
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS entities (
            id TEXT PRIMARY KEY,
            name TEXT,
            operator TEXT
        );
    """)
    conn.commit()
    conn.close()

init_db()

class Farm(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    acres: Optional[float] = None
    county: Optional[str] = None
    operator: Optional[str] = None
    entity: Optional[str] = None
    arrangement: Optional[str] = None
    crop: Optional[str] = None
    landowner_name: Optional[str] = None
    notes: Optional[str] = None
    pi: Optional[float] = None
    corn_aph: Optional[float] = None
    soy_aph: Optional[float] = None
    efficiency: Optional[float] = None
    arr_data: Optional[dict] = None
    boundary: Optional[Any] = None
    boundary_name: Optional[str] = None
    elevation_data: Optional[list] = None
    elevation_summary: Optional[dict] = None

@app.get("/api/farms")
def list_farms():
    conn = get_db()
    rows = conn.execute("SELECT * FROM farms ORDER BY name").fetchall()
    conn.close()
    farms = []
    for r in rows:
        f = dict(r)
        for key in ['arr_data', 'boundary', 'elevation_data', 'elevation_summary']:
            if f.get(key):
                try:
                    f[key] = json.loads(f[key])
                except:
                    pass
        farms.append(f)
    return farms

@app.get("/api/farms/{farm_id}")
def get_farm(farm_id: str):
    conn = get_db()
    row = conn.execute("SELECT * FROM farms WHERE id = ?", (farm_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Farm not found")
    f = dict(row)
    for key in ['arr_data', 'boundary', 'elevation_data', 'elevation_summary']:
        if f.get(key):
            try:
                f[key] = json.loads(f[key])
            except:
                pass
    return f

@app.post("/api/farms")
def create_farm(farm: Farm):
    import uuid
    farm_id = farm.id or str(uuid.uuid4())[:8]
    conn = get_db()
    conn.execute("""
        INSERT INTO farms (id, name, acres, county, operator, entity, arrangement, crop,
            landowner_name, notes, pi, corn_aph, soy_aph, efficiency, arr_data, boundary,
            boundary_name, elevation_data, elevation_summary)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        farm_id, farm.name, farm.acres, farm.county, farm.operator, farm.entity,
        farm.arrangement, farm.crop, farm.landowner_name, farm.notes, farm.pi,
        farm.corn_aph, farm.soy_aph, farm.efficiency,
        json.dumps(farm.arr_data) if farm.arr_data else None,
        json.dumps(farm.boundary) if farm.boundary else None,
        farm.boundary_name,
        json.dumps(farm.elevation_data) if farm.elevation_data else None,
        json.dumps(farm.elevation_summary) if farm.elevation_summary else None
    ))
    conn.commit()
    conn.close()
    return {"id": farm_id, "status": "created"}

@app.put("/api/farms/{farm_id}")
def update_farm(farm_id: str, farm: Farm):
    conn = get_db()
    conn.execute("""
        UPDATE farms SET name=?, acres=?, county=?, operator=?, entity=?, arrangement=?,
            crop=?, landowner_name=?, notes=?, pi=?, corn_aph=?, soy_aph=?, efficiency=?,
            arr_data=?, boundary=?, boundary_name=?, elevation_data=?, elevation_summary=?,
            updated_at=CURRENT_TIMESTAMP
        WHERE id=?
    """, (
        farm.name, farm.acres, farm.county, farm.operator, farm.entity, farm.arrangement,
        farm.crop, farm.landowner_name, farm.notes, farm.pi, farm.corn_aph, farm.soy_aph,
        farm.efficiency,
        json.dumps(farm.arr_data) if farm.arr_data else None,
        json.dumps(farm.boundary) if farm.boundary else None,
        farm.boundary_name,
        json.dumps(farm.elevation_data) if farm.elevation_data else None,
        json.dumps(farm.elevation_summary) if farm.elevation_summary else None,
        farm_id
    ))
    conn.commit()
    conn.close()
    return {"id": farm_id, "status": "updated"}

@app.delete("/api/farms/{farm_id}")
def delete_farm(farm_id: str):
    conn = get_db()
    conn.execute("DELETE FROM farms WHERE id = ?", (farm_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}


import httpx
import asyncio

@app.post("/api/farms/{farm_id}/elevation")
async def get_elevation(farm_id: str, body: dict):
    """Sample elevation across a boundary. Expects {boundary: geojson, density: points_per_acre}"""
    boundary = body.get("boundary")
    density = body.get("density", 1)  # points per acre
    if not boundary:
        raise HTTPException(400, "boundary required")
    
    # Extract all polygons
    polygons = []
    def extract(g):
        if not g: return
        if g.get("type") == "Polygon":
            polygons.append(g["coordinates"][0])
        elif g.get("type") == "MultiPolygon":
            for p in g["coordinates"]:
                polygons.append(p[0])
    if boundary.get("features"):
        for f in boundary["features"]:
            extract(f.get("geometry"))
    elif boundary.get("geometry"):
        extract(boundary["geometry"])
    elif boundary.get("type") == "Polygon":
        polygons.append(boundary["coordinates"][0])
    
    if not polygons:
        raise HTTPException(400, "no polygons found")
    
    # Generate sample points
    points = []
    for coords in polygons:
        lons = [c[0] for c in coords]
        lats = [c[1] for c in coords]
        min_lon, max_lon = min(lons), max(lons)
        min_lat, max_lat = min(lats), max(lats)
        # Estimate acres
        area = abs(sum(coords[i][0]*coords[(i+1)%len(coords)][1] - coords[(i+1)%len(coords)][0]*coords[i][1] for i in range(len(coords)))) / 2
        mid_lat = sum(lats) / len(lats)
        m_per_deg = 111320 * abs(__import__('math').cos(mid_lat * 3.14159 / 180))
        acres = area * 111320 * m_per_deg / 4046.86
        target = max(4, min(int(acres * density), 40))
        grid = int(target ** 0.5) + 1
        for i in range(grid):
            for j in range(grid):
                if len([p for p in points if True]) >= target * len(polygons):
                    break
                lon = min_lon + (max_lon - min_lon) * (i + 0.5) / grid
                lat = min_lat + (max_lat - min_lat) * (j + 0.5) / grid
                points.append((lon, lat))
    
    # Fetch elevations concurrently
    results = []
    async def fetch_one(client, lon, lat):
        try:
            resp = await client.get(f"https://epqs.nationalmap.gov/v1/json?x={lon:.5f}&y={lat:.5f}&units=Feet&wkid=4326", timeout=8)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("value") and data["value"] > 0:
                    return {"lon": lon, "lat": lat, "elev": data["value"]}
        except:
            pass
        return None
    
    async with httpx.AsyncClient() as client:
        tasks = [fetch_one(client, lon, lat) for lon, lat in points[:30]]
        responses = await asyncio.gather(*tasks)
        results = [r for r in responses if r]
    
    if not results:
        raise HTTPException(503, "elevation service unavailable")
    
    elevs = [r["elev"] for r in results]
    return {
        "points": results,
        "summary": {
            "min": min(elevs),
            "max": max(elevs),
            "avg": sum(elevs) / len(elevs),
            "count": len(results),
            "range": max(elevs) - min(elevs)
        }
    }

@app.post("/api/farms/{farm_id}/soil")
async def get_soil(farm_id: str, body: dict):
    """Get soil types intersecting a boundary. Expects {boundary: geojson}"""
    boundary = body.get("boundary")
    if not boundary:
        raise HTTPException(400, "boundary required")
    
    # Get first polygon coords for WKT
    coords = None
    if boundary.get("features") and boundary["features"]:
        g = boundary["features"][0].get("geometry", {})
        if g.get("type") == "Polygon":
            coords = g["coordinates"][0]
        elif g.get("type") == "MultiPolygon":
            coords = g["coordinates"][0][0]
    elif boundary.get("geometry"):
        g = boundary["geometry"]
        if g.get("type") == "Polygon":
            coords = g["coordinates"][0]
    
    if not coords or len(coords) < 3:
        raise HTTPException(400, "could not extract polygon")
    
    # Simplify and build WKT
    pts = coords[::max(1, len(coords)//15)][:15]
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    wkt = "POLYGON((" + ", ".join(f"{c[0]} {c[1]}" for c in pts) + "))"
    
    query = f"""
        SELECT mu.mukey, mu.muname, muagg.drclassdcd, muagg.nccpi3all
        FROM mapunit mu
        LEFT JOIN muaggatt muagg ON mu.mukey = muagg.mukey
        WHERE mu.mukey IN (
            SELECT DISTINCT mukey FROM SDA_Get_Mukey_from_intersection_with_WktWgs84('{wkt}')
        )
    """
    
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(
            "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest",
            data={"query": query, "format": "JSON"}
        )
        if resp.status_code != 200:
            raise HTTPException(503, "soil service unavailable")
        data = resp.json()
    
    soils = []
    for row in data.get("Table", []):
        soils.append({
            "mukey": row[0],
            "name": row[1],
            "drainage": row[2],
            "pi": round(float(row[3]) * 100, 1) if row[3] else None
        })
    
    return {"soils": soils, "count": len(soils)}


import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


@app.get("/api/groups")
def list_groups():
    return []

@app.get("/api/landowners")
def list_landowners():
    conn = get_db()
    rows = conn.execute("SELECT * FROM landowners").fetchall()
    conn.close()
    return {r['name']: dict(r) for r in rows}

@app.get("/debug")
def debug_paths():
    return {
        "base_dir": BASE_DIR,
        "files": os.listdir(BASE_DIR),
        "cwd": os.getcwd()
    }

@app.get("/")
def serve_frontend():
    # Serve from static/ folder
    path = os.path.join(BASE_DIR, "static", "index.html")
    if not os.path.exists(path):
        path = os.path.join(BASE_DIR, "index.html")
    if not os.path.exists(path):
        return {"error": "index.html not found", "looked_in": path, "files": os.listdir(BASE_DIR)}
    return FileResponse(path)

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
