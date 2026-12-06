from sqlalchemy.orm import Session

from backend.core.security import hash_password
from backend.db.base import Base
from backend.db.session import engine
from backend.models.entities import Region, Role, SystemSetting, User


DEFAULT_ROLES = [
    {
        "name": "admin",
        "description": "Full platform administrator: model promotion, training, user/settings management",
        "permissions_json": [
            "read",
            "predict",
            "ingest",
            "train",
            "promote_model",
            "manage_alerts",
            "manage_settings",
            "manage_users",
        ],
    },
    {
        "name": "analyst",
        "description": "Geospatial data scientist & operator: predictions, ingestion, training, alerts",
        "permissions_json": ["read", "predict", "ingest", "train", "manage_alerts"],
    },
    {
        "name": "viewer",
        "description": "Read-only monitoring access across dashboards, maps, and explanations",
        "permissions_json": ["read"],
    },
]

DEFAULT_SETTINGS = [
    {
        "key": "risk_thresholds",
        "category": "risk",
        "description": "Configurable risk probability thresholds for Low/Moderate/High/Critical tiers",
        "value_json": {
            "low_max": 0.25,
            "moderate_max": 0.50,
            "high_max": 0.75,
            "critical_min": 0.75,
        },
    },
    {
        "key": "alert_rules",
        "category": "alerts",
        "description": "Analytical risk notification trigger thresholds and SMTP toggle",
        "value_json": {
            "auto_alert_min_probability": 0.72,
            "anomaly_severity_trigger": "high",
            "email_notifications_enabled": False,
            "notice_disclaimer": "ANALYTICAL RISK NOTIFICATION ONLY - NOT AN OFFICIAL GOVERNMENT EMERGENCY WARNING",
        },
    },
    {
        "key": "data_sources",
        "category": "ingestion",
        "description": "Public open-source environmental feed toggles",
        "value_json": {
            "open_meteo_enabled": True,
            "usgs_earthquake_enabled": True,
            "osm_overpass_enabled": True,
            "nasa_firms_public_enabled": True,
        },
    },
]


def _make_box_polygon(lat: float, lon: float, dlat: float = 0.22, dlon: float = 0.25) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [round(lon - dlon, 4), round(lat - dlat, 4)],
                [round(lon + dlon, 4), round(lat - dlat, 4)],
                [round(lon + dlon, 4), round(lat + dlat, 4)],
                [round(lon - dlon, 4), round(lat + dlat, 4)],
                [round(lon - dlon, 4), round(lat - dlat, 4)],
            ]
        ],
    }


SEED_REGIONS = [
    ("IN-AS-KAM", "Kamrup Metropolitan Basin", "India", 26.1445, 91.7362, 1528.0, 1253938, 55.0, 2.4, "river_floodplain"),
    ("IN-KL-WAY", "Wayanad Western Ghats", "India", 11.6854, 76.1320, 2130.0, 846637, 890.0, 22.5, "montane_forest"),
    ("IN-OD-PUR", "Puri Coastal Delta", "India", 19.8135, 85.8312, 3479.0, 1698730, 8.0, 0.8, "coastal_wetland"),
    ("IN-UK-CHM", "Chamoli Himalayan Valley", "India", 30.4090, 79.3210, 8030.0, 391605, 2240.0, 31.2, "alpine_steep"),
    ("IN-MH-MAR", "Marathwada Semi-Arid Belt", "India", 19.1383, 77.3210, 64813.0, 18731872, 412.0, 3.1, "semi_arid_cropland"),
    ("US-CA-BUT", "Butte Sierra Foothills", "United States", 39.6254, -121.5370, 4344.0, 211632, 420.0, 16.4, "conifer_chaparral"),
    ("US-LA-NOR", "New Orleans Mississippi Delta", "United States", 29.9511, -90.0715, 906.0, 383997, 2.0, 0.4, "urban_delta"),
    ("US-FL-MIA", "Miami-Dade Coastal Plain", "United States", 25.7617, -80.1918, 5030.0, 2701767, 3.0, 0.3, "coastal_urban"),
    ("BD-SYL", "Sylhet Surma Floodplain", "Bangladesh", 24.8949, 91.8687, 3452.0, 3434188, 18.0, 1.1, "monsoon_floodplain"),
    ("NP-KTH", "Kathmandu Valley Basin", "Nepal", 27.7172, 85.3240, 899.0, 2996341, 1400.0, 18.8, "intermontane_urban"),
    ("AU-NSW-BLU", "Blue Mountains Escarpment", "Australia", -33.7150, 150.3120, 1431.0, 78121, 780.0, 19.6, "eucalyptus_forest"),
    ("ES-AND-COR", "Cordoba Guadalquivir Basin", "Spain", 37.8882, -4.7794, 13771.0, 776789, 240.0, 5.2, "mediterranean_dryland"),
    ("PH-LEY-TAC", "Tacloban Leyte Gulf Coast", "Philippines", 11.2543, 125.0000, 201.0, 251881, 14.0, 4.9, "tropical_coastal"),
    ("JP-KUM-ASO", "Kumamoto Aso Caldera", "Japan", 32.8842, 131.1040, 2772.0, 1742000, 580.0, 24.1, "volcanic_highland"),
    ("BR-AMZ-MAN", "Manaus Negro Confluence", "Brazil", -3.1190, -60.0217, 11401.0, 2255903, 92.0, 2.7, "tropical_rainforest"),
]


def init_db(db: Session) -> None:
    Base.metadata.create_all(bind=engine)

    # Seed roles
    role_map: dict[str, Role] = {}
    for r in DEFAULT_ROLES:
        existing = db.query(Role).filter(Role.name == r["name"]).first()
        if not existing:
            existing = Role(**r)
            db.add(existing)
            db.flush()
        role_map[r["name"]] = existing

    # Seed default local demo accounts if users table is empty
    if db.query(User).count() == 0:
        demo_users = [
            ("admin", "admin@geosentinel.local", "GeoSentinel Admin", "Admin@Geo2026!", "admin"),
            ("analyst", "analyst@geosentinel.local", "Geospatial Analyst", "Analyst@Geo2026!", "analyst"),
            ("viewer", "viewer@geosentinel.local", "Operations Viewer", "Viewer@Geo2026!", "viewer"),
        ]
        for username, email, full_name, password, role_name in demo_users:
            db.add(
                User(
                    username=username,
                    email=email,
                    full_name=full_name,
                    hashed_password=hash_password(password),
                    role_id=role_map[role_name].id,
                    is_active=True,
                )
            )

    # Seed system settings
    for s in DEFAULT_SETTINGS:
        if not db.query(SystemSetting).filter(SystemSetting.key == s["key"]).first():
            db.add(SystemSetting(**s))

    # Seed benchmark geographic regions
    for code, name, country, lat, lon, area, pop, elev, slope, land_cover in SEED_REGIONS:
        if not db.query(Region).filter(Region.code == code).first():
            db.add(
                Region(
                    code=code,
                    name=name,
                    country=country,
                    admin_level="basin_district",
                    centroid_lat=lat,
                    centroid_lon=lon,
                    bbox_json=[round(lon - 0.25, 4), round(lat - 0.22, 4), round(lon + 0.25, 4), round(lat + 0.22, 4)],
                    geometry_geojson=_make_box_polygon(lat, lon),
                    area_sq_km=area,
                    population=pop,
                    elevation_mean_m=elev,
                    slope_mean_deg=slope,
                    land_cover_type=land_cover,
                    metadata_json={"source": "GeoSentinel Curated Reference Regions", "verified_coords": True},
                )
            )

    db.commit()
