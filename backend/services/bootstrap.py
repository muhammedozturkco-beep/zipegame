from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.tokens import hash_password
from backend.config import get_settings
from backend.game.config import build_default_profiles
from backend.models.area import GameArea
from backend.models.audit import NotificationTemplate, SystemSetting
from backend.models.enums import AreaType, GeometryType, SystemRole, UserStatus
from backend.models.game_config import GameConfig, GameConfigVersion
from backend.models.user import User


async def ensure_bootstrap_data(db: AsyncSession) -> None:
    """Seed required system profiles, templates, settings, and bootstrap admin idempotently."""
    settings = get_settings()

    # 1. Bootstrap Super Admin
    admin_res = await db.execute(
        select(User).where(User.admin_username == settings.admin_bootstrap_username)
    )
    admin = admin_res.scalar_one_or_none()
    if not admin:
        admin = User(
            telegram_id=None,
            username=settings.admin_bootstrap_username,
            display_name="Sistem Bas Yoneticisi",
            system_role=SystemRole.SUPER_ADMIN.value,
            status=UserStatus.ACTIVE.value,
            admin_username=settings.admin_bootstrap_username,
            password_hash=hash_password(settings.admin_bootstrap_password),
        )
        db.add(admin)
        await db.flush()

    # 2. Seed default GameConfig profiles
    existing_configs_res = await db.execute(select(GameConfig))
    existing_slugs = {c.slug for c in existing_configs_res.scalars().all()}
    for profile in build_default_profiles():
        if profile["slug"] not in existing_slugs:
            cfg = GameConfig(
                name=profile["name"],
                slug=profile["slug"],
                description=profile["description"],
                version=1,
                settings_json=profile["settings_json"],
                locked_fields_json=[],
                is_default=profile["is_default"],
                is_active=True,
                created_by=admin.id,
            )
            db.add(cfg)
            await db.flush()
            db.add(
                GameConfigVersion(
                    config_id=cfg.id,
                    version=1,
                    settings_json=cfg.settings_json,
                    change_summary="Ilk sistem profili olusturuldu.",
                    changed_by=admin.id,
                )
            )

    # 3. Seed Notification Templates (strictly zero emojis)
    default_templates = [
        ("room_created", "Oda Kuruldu", "Yeni Zipe Game odasi kuruldu. Kod: {room_code} | Alan: {area_name} | Mod: {game_mode}"),
        ("game_starting", "Oyun Baslamak Uzere", "Oda {room_code} icin geri sayim basladi. Hazir olun."),
        ("game_started", "Oyun Basladi", "Oda {room_code} oyunu aktif. Iyi oyunlar."),
        ("important_capture", "Yakalama Bildirimi", "{actor_name}, {target_name} oyuncusunu yakaladi. Kalan kacak: {remaining_hiders}"),
        ("game_finished", "Oyun Bitti", "Oda {room_code} oyunu tamamlandi. Kazanan: {winner_label}."),
        ("room_cancelled", "Oda Iptal Edildi", "Oda {room_code} iptal edildi."),
    ]
    existing_tpls_res = await db.execute(select(NotificationTemplate))
    existing_tpl_keys = {t.key for t in existing_tpls_res.scalars().all()}
    for key, title, body in default_templates:
        if key not in existing_tpl_keys:
            db.add(
                NotificationTemplate(
                    key=key,
                    title=title,
                    body_template=body,
                    channel="TELEGRAM_GROUP",
                    is_enabled=True,
                    updated_by=admin.id,
                )
            )

    # 4. Seed System Settings
    default_sys_settings = {
        "retention_policy": (
            {
                "location_ttl_seconds": settings.location_ttl_seconds,
                "delete_locations_after_game": True,
                "audit_log_retention_days": 365,
            },
            "Konum verisi ve denetim kaydi saklama politikasi",
        ),
        "rate_limits": (
            {
                "api_requests_per_minute": 120,
                "ws_locations_per_10s": 8,
                "max_ws_connections_per_user": 3,
                "ping_cooldown_seconds": 30,
            },
            "API ve WebSocket hiz sinirlama esikleri",
        ),
        "area_validation": (
            {
                "min_area_sq_meters": 400,
                "max_area_sq_meters": 25000000,
                "require_players_inside_at_start": False,
            },
            "Harita alani boyut ve baslangic dogrulama kurallari",
        ),
        "kvkk_notice": (
            {
                "version": "1.0",
                "summary": "Konum veriniz yalnizca aktif oyun suresince islenir, oyun bitiminde canli konum yayini durdurulur ve gecici veriler otomatik silinir.",
            },
            "KVKK aydinlatma ozeti",
        ),
    }
    existing_sys_res = await db.execute(select(SystemSetting))
    existing_sys_keys = {s.key for s in existing_sys_res.scalars().all()}
    for key, (val, desc) in default_sys_settings.items():
        if key not in existing_sys_keys:
            db.add(SystemSetting(key=key, value_json=val, description=desc, updated_by=admin.id))

    # 5. Seed initial development GameArea only in non-production when none exist
    if settings.app_env != "production":
        areas_res = await db.execute(select(GameArea).limit(1))
        if not areas_res.scalar_one_or_none():
            # Sample polygon in Ankara Kugulu / Seğmenler area for dev & simulation
            polygon_coords = [
                [
                    [32.8560, 39.9000],
                    [32.8660, 39.9000],
                    [32.8660, 39.9070],
                    [32.8560, 39.9070],
                    [32.8560, 39.9000],
                ]
            ]
            play_area = GameArea(
                name="Merkez Park Oyun Alani",
                description="Gelistirme ve simulasyon testleri icin ornek acik alan.",
                area_type=AreaType.PLAY_ZONE.value,
                geometry_type=GeometryType.POLYGON.value,
                geometry_json={"type": "Polygon", "coordinates": polygon_coords},
                center_lat=39.9035,
                center_lng=32.8610,
                radius_meters=550.0,
                is_active=True,
                allowed_modes=["SOLO", "TEAM", "INFECTION"],
                min_players=2,
                max_players=40,
                created_by=admin.id,
            )
            db.add(play_area)
            await db.flush()

            # Sample checkpoint & safe zone inside play area
            db.add(
                GameArea(
                    name="Kuzey Noktasi Checkpoint",
                    description="Ornek checkpoint noktasi",
                    area_type=AreaType.CHECKPOINT.value,
                    geometry_type=GeometryType.CIRCLE.value,
                    parent_area_id=play_area.id,
                    geometry_json={"type": "Circle", "center": [32.8610, 39.9050], "radius": 25},
                    center_lat=39.9050,
                    center_lng=32.8610,
                    radius_meters=25.0,
                    is_active=True,
                    allowed_modes=["SOLO", "TEAM", "INFECTION"],
                    created_by=admin.id,
                )
            )
            db.add(
                GameArea(
                    name="Guney Meydan Checkpoint",
                    description="Ornek ikinci checkpoint noktasi",
                    area_type=AreaType.CHECKPOINT.value,
                    geometry_type=GeometryType.CIRCLE.value,
                    parent_area_id=play_area.id,
                    geometry_json={"type": "Circle", "center": [32.8590, 39.9020], "radius": 25},
                    center_lat=39.9020,
                    center_lng=32.8590,
                    radius_meters=25.0,
                    is_active=True,
                    allowed_modes=["SOLO", "TEAM", "INFECTION"],
                    created_by=admin.id,
                )
            )

    await db.commit()
