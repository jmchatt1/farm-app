# Farm Manager

## Start the server

```bash
cd farm-app
python3 main.py
```

Then open http://localhost:8000 in your browser.

## What's included

- FastAPI backend with SQLite database
- Farms, landowners, and entities tables
- REST API for CRUD operations
- Frontend based on the prototype, updated to load/save via API

## API endpoints

- `GET /api/farms` — list all farms
- `GET /api/farms/{id}` — get one farm
- `POST /api/farms` — create farm
- `PUT /api/farms/{id}` — update farm
- `DELETE /api/farms/{id}` — delete farm

## Next steps

- Migrate existing farm data from the prototype
- Add elevation/soil endpoints that call USGS/SSURGO from the backend
- Add landowner and entity management endpoints
