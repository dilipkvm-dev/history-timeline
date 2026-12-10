# Backend

The API that the frontend talks to. It reads historical events from the database and sends
them to the browser (for example, "all events between 500 BCE and 100 CE in Europe").

- **Built with:** Python 3.12 + FastAPI.
- **Database:** PostgreSQL with the PostGIS extension for map/location data.
- **Tests:** pytest. All new backend code needs tests.
- **Configuration:** settings and secrets come from environment variables, never from code.
- **Status:** not set up yet. No packages have been installed.
