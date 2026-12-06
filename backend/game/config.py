from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from backend.models.enums import GameMode


class GeneralGameSettings(BaseModel):
    default_mode: GameMode = GameMode.SOLO
    min_players: int = Field(default=2, ge=2, le=100)
    max_players: int = Field(default=20, ge=2, le=200)
    game_duration_minutes: int = Field(default=20, ge=1, le=240)
    countdown_seconds: int = Field(default=10, ge=3, le=120)
    hiding_duration_seconds: int = Field(default=45, ge=0, le=600)
    seeker_count: int = Field(default=1, ge=1, le=20)
    seeker_ratio_per_players: int = Field(default=0, ge=0, le=20)  # 0 = fixed seeker_count
    auto_team_assign: bool = True
    team_hunter_ratio: float = Field(default=0.25, ge=0.1, le=0.8)
    allow_team_switch_in_game: bool = False
    spectator_mode_enabled: bool = True
    infection_enabled: bool = False
    rejoin_enabled: bool = True
    rejoin_window_seconds: int = Field(default=180, ge=0, le=1800)


class CaptureSettings(BaseModel):
    capture_distance_meters: float = Field(default=12.0, ge=2.0, le=100.0)
    auto_capture_distance_meters: float = Field(default=5.0, ge=0.0, le=50.0)
    auto_capture_hold_seconds: int = Field(default=4, ge=1, le=30)
    max_gps_accuracy_meters: float = Field(default=50.0, ge=5.0, le=250.0)
    max_location_age_seconds: int = Field(default=15, ge=3, le=120)
    attempt_cooldown_seconds: int = Field(default=5, ge=1, le=60)
    require_seeker_confirmation: bool = True
    allow_capture_dispute: bool = True


class LocationSharingSettings(BaseModel):
    target_interval_seconds: int = Field(default=3, ge=1, le=30)
    min_move_meters: float = Field(default=2.0, ge=0.0, le=50.0)
    accuracy_threshold_meters: float = Field(default=80.0, ge=10.0, le=500.0)
    location_timeout_seconds: int = Field(default=30, ge=5, le=180)
    history_retention_seconds: int = Field(default=0, ge=0, le=3600)
    teammate_visibility: bool = True
    hider_sees_seeker: bool = True
    seeker_sees_hider: bool = False
    spectator_sees_all: bool = True
    spectator_sees_seekers: bool = True
    spectator_sees_hiders: bool = True
    delete_locations_after_game: bool = True


class PingSettings(BaseModel):
    enabled: bool = True
    cooldown_per_player_seconds: int = Field(default=30, ge=5, le=600)
    max_pings_per_game: int = Field(default=40, ge=1, le=500)
    visibility_duration_seconds: int = Field(default=15, ge=3, le=120)
    exact_location: bool = False
    approximate_radius_meters: float = Field(default=60.0, ge=10.0, le=500.0)
    quick_templates: list[str] = Field(
        default_factory=lambda: [
            "Buradayim",
            "Tehlike yakin",
            "Yardim gerekli",
            "Guvenli bolgeye gidiyorum",
        ]
    )
    max_text_length: int = Field(default=80, ge=0, le=200)
    spam_limit_per_minute: int = Field(default=6, ge=1, le=30)


class SafeZoneSettings(BaseModel):
    enabled: bool = True
    start_after_percent: int = Field(default=40, ge=0, le=95)
    initial_radius_meters: float = Field(default=500.0, ge=50.0, le=10000.0)
    final_radius_meters: float = Field(default=60.0, ge=10.0, le=2000.0)
    shrink_interval_seconds: int = Field(default=60, ge=10, le=600)
    shrink_animation_seconds: int = Field(default=15, ge=1, le=120)
    out_of_bounds_tolerance_seconds: int = Field(default=20, ge=5, le=180)
    warning_duration_seconds: int = Field(default=10, ge=3, le=120)
    out_of_bounds_penalty: Literal["WARN", "ELIMINATE", "REVEAL_APPROX"] = "ELIMINATE"
    reveal_out_of_bounds_to_hunter: bool = False


class CheckpointSettings(BaseModel):
    enabled: bool = True
    max_active_checkpoints: int = Field(default=2, ge=1, le=10)
    activation_interval_seconds: int = Field(default=120, ge=15, le=1200)
    radius_meters: float = Field(default=20.0, ge=5.0, le=150.0)
    active_duration_seconds: int = Field(default=90, ge=15, le=600)
    reward_effect: Literal["SCORE_BONUS", "SHIELD_TEMP", "REVEAL_SEEKER_PULSE"] = "SCORE_BONUS"
    max_reuses_per_player: int = Field(default=1, ge=1, le=10)


class AudioHapticSettings(BaseModel):
    capture_sound_enabled: bool = True
    haptic_feedback_enabled: bool = True
    game_state_sound_enabled: bool = True
    volume_level: float = Field(default=0.7, ge=0.0, le=1.0)
    allow_player_mute: bool = True
    system_force_mute: bool = False


class EndConditionsSettings(BaseModel):
    end_on_time_expire: bool = True
    end_on_all_hiders_caught: bool = True
    end_on_last_hider_wins: bool = False
    end_on_team_objective: bool = True
    end_on_safe_zone_elimination: bool = True
    allow_owner_finish: bool = True
    allow_admin_abort: bool = True


class GameConfigSettings(BaseModel):
    general: GeneralGameSettings = Field(default_factory=GeneralGameSettings)
    capture: CaptureSettings = Field(default_factory=CaptureSettings)
    location: LocationSharingSettings = Field(default_factory=LocationSharingSettings)
    ping: PingSettings = Field(default_factory=PingSettings)
    safe_zone: SafeZoneSettings = Field(default_factory=SafeZoneSettings)
    checkpoint: CheckpointSettings = Field(default_factory=CheckpointSettings)
    audio_haptic: AudioHapticSettings = Field(default_factory=AudioHapticSettings)
    end_conditions: EndConditionsSettings = Field(default_factory=EndConditionsSettings)


def build_default_profiles() -> list[dict]:
    """Return the 6 canonical built-in GameConfig profiles without any emojis."""
    fast = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.SOLO,
            min_players=2,
            max_players=12,
            game_duration_minutes=10,
            countdown_seconds=5,
            hiding_duration_seconds=20,
            seeker_count=1,
            infection_enabled=False,
        ),
        safe_zone=SafeZoneSettings(enabled=True, start_after_percent=30, shrink_interval_seconds=45),
    )
    classic = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.SOLO,
            min_players=3,
            max_players=25,
            game_duration_minutes=25,
            countdown_seconds=10,
            hiding_duration_seconds=60,
            seeker_count=1,
            infection_enabled=False,
        )
    )
    long_game = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.SOLO,
            min_players=4,
            max_players=40,
            game_duration_minutes=45,
            countdown_seconds=15,
            hiding_duration_seconds=90,
            seeker_count=2,
            infection_enabled=False,
        )
    )
    team = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.TEAM,
            min_players=4,
            max_players=30,
            game_duration_minutes=25,
            countdown_seconds=10,
            hiding_duration_seconds=45,
            seeker_count=2,
            auto_team_assign=True,
            team_hunter_ratio=0.3,
            infection_enabled=False,
        )
    )
    infection = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.INFECTION,
            min_players=3,
            max_players=30,
            game_duration_minutes=20,
            countdown_seconds=10,
            hiding_duration_seconds=40,
            seeker_count=1,
            infection_enabled=True,
            spectator_mode_enabled=True,
        )
    )
    test_profile = GameConfigSettings(
        general=GeneralGameSettings(
            default_mode=GameMode.SOLO,
            min_players=2,
            max_players=10,
            game_duration_minutes=5,
            countdown_seconds=3,
            hiding_duration_seconds=5,
            seeker_count=1,
            infection_enabled=False,
        ),
        capture=CaptureSettings(
            capture_distance_meters=25.0,
            max_gps_accuracy_meters=150.0,
            attempt_cooldown_seconds=1,
        ),
        ping=PingSettings(cooldown_per_player_seconds=5),
    )

    return [
        {
            "name": "Hizli Oyun",
            "slug": "hizli-oyun",
            "description": "Kisa sureli ve yuksek tempolu saklambac profili.",
            "is_default": False,
            "settings_json": fast.model_dump(mode="json"),
        },
        {
            "name": "Klasik Saklambac",
            "slug": "klasik-saklambac",
            "description": "Dengeli saklanma suresi ve guvenli bolge ile standart mod.",
            "is_default": True,
            "settings_json": classic.model_dump(mode="json"),
        },
        {
            "name": "Uzun Oyun",
            "slug": "uzun-oyun",
            "description": "Genis alanlar ve kalabalik gruplar icin uzun sureli mod.",
            "is_default": False,
            "settings_json": long_game.model_dump(mode="json"),
        },
        {
            "name": "Takimli Mucadele",
            "slug": "takimli-mucadele",
            "description": "Avci ve Kacak takimlarinin karsilikli mucadelesi.",
            "is_default": False,
            "settings_json": team.model_dump(mode="json"),
        },
        {
            "name": "Enfeksiyon",
            "slug": "enfeksiyon",
            "description": "Yakalanan kacaklarin avci takimina gectigi mod.",
            "is_default": False,
            "settings_json": infection.model_dump(mode="json"),
        },
        {
            "name": "Test Profili",
            "slug": "test-profili",
            "description": "Gelistirme ve simulasyon testleri icin kisa sureli profil.",
            "is_default": False,
            "settings_json": test_profile.model_dump(mode="json"),
        },
    ]
