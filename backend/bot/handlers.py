from __future__ import annotations

from datetime import datetime, timedelta, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import BotCommand, Message
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.bot.keyboards import build_open_webapp_keyboard, get_webapp_url
from backend.db import AsyncSessionLocal
from backend.models.area import GameArea
from backend.models.enums import AreaType, GameMode, GameStatus, PlayerRole, PlayerStatus, SystemRole, TeamType, UserStatus
from backend.models.game_config import GameConfig
from backend.models.room import Room, RoomPlayer
from backend.models.user import User
from backend.services.room_service import assign_marker_variant, generate_invite_token, generate_room_code

bot_router = Router()

BOT_COMMANDS = [
    BotCommand(command="start", description="Botu baslat ve Mini App ac"),
    BotCommand(command="zipekur", description="Yeni bir oyun odasi kur"),
    BotCommand(command="durum", description="Odadaki mevcut oyun durumunu goster"),
    BotCommand(command="katil", description="Oda kodu ile oyuna katil"),
    BotCommand(command="kurallar", description="Oyun kurallarini ve modlari goster"),
    BotCommand(command="yardim", description="Komutlar ve kullanim yardimi"),
]


async def _get_or_create_tg_user(message: Message) -> User | None:
    if not message.from_user:
        return None
    tg_user = message.from_user
    display_name = " ".join(p for p in [tg_user.first_name, tg_user.last_name] if p).strip() or tg_user.username or f"Oyuncu {tg_user.id}"

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).where(User.telegram_id == tg_user.id))
        user = res.scalar_one_or_none()
        if not user:
            user = User(
                telegram_id=tg_user.id,
                username=tg_user.username,
                display_name=display_name,
                system_role=SystemRole.PLAYER.value,
                status=UserStatus.ACTIVE.value,
            )
            db.add(user)
            try:
                await db.commit()
            except IntegrityError:
                await db.rollback()
                res = await db.execute(select(User).where(User.telegram_id == tg_user.id))
                user = res.scalar_one()
        else:
            user.username = tg_user.username
            user.display_name = display_name
            user.last_seen_at = datetime.now(timezone.utc)
            await db.commit()
        await db.refresh(user)
        return user


@bot_router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await _get_or_create_tg_user(message)
    parts = (message.text or "").split(maxsplit=1)
    room_code = parts[1].strip().upper() if len(parts) > 1 else None
    text = (
        "Zipe Game platformuna hos geldiniz.\n"
        "Gercek dunya haritasinda saklambac ve kovalamaca oynamak icin asagidaki butondan uygulamayi acabilirsiniz."
    )
    if room_code:
        text += f"\nDavet kodu algilandi: {room_code}"
    kb = build_open_webapp_keyboard(room_code=room_code)
    if kb is None:
        text += f"\nYerel Mini App Adresi: {get_webapp_url(room_code=room_code)}"
    await message.answer(text, reply_markup=kb)


@bot_router.message(Command("yardim"))
async def cmd_help(message: Message) -> None:
    text = (
        "Zipe Game Komutlari:\n"
        "/start - Mini App acilis baglantisini gosterir\n"
        "/zipekur [Oda Adi] - Aktif bir oyun alaninda yeni oda kurar\n"
        "/katil <ODA_KODU> - Mevcut odaya katilim baglantisi verir\n"
        "/durum [ODA_KODU] - Oda ve oyuncu durumunu gosterir\n"
        "/kurallar - Aktif oyun profilleri ve temel kurallari listeler\n"
        "/yardim - Bu yardim mesajini gosterir"
    )
    await message.answer(text)


@bot_router.message(Command("kurallar"))
async def cmd_rules(message: Message) -> None:
    async with AsyncSessionLocal() as db:
        cfg_res = await db.execute(select(GameConfig).where(GameConfig.is_active.is_(True)))
        configs = list(cfg_res.scalars().all())
    if not configs:
        await message.answer("Tanimli oyun profili bulunamadi.")
        return

    lines = ["Zipe Game Oyun Kurallari ve Profiller:"]
    for cfg in configs:
        gen = cfg.settings_json.get("general", {})
        cap = cfg.settings_json.get("capture", {})
        lines.append(
            f"- {cfg.name} ({gen.get('default_mode', 'SOLO')}): "
            f"{gen.get('min_players', 2)}-{gen.get('max_players', 20)} oyuncu, "
            f"{gen.get('game_duration_minutes', 20)} dk oyun, "
            f"{gen.get('hiding_duration_seconds', 45)} sn saklanma, "
            f"yakalama {cap.get('capture_distance_meters', 12)} m."
        )
    lines.append("\nTum konum paylasimi yalnizca aktif oyun suresince yapilir ve sunucu tarafinda filtrelenir.")
    await message.answer("\n".join(lines))


@bot_router.message(Command("zipekur"))
async def cmd_create_room(message: Message) -> None:
    user = await _get_or_create_tg_user(message)
    if not user:
        return
    if user.status in (UserStatus.BANNED.value, UserStatus.SUSPENDED.value):
        await message.answer("Hesabiniz kisitlandigi icin oda kuramazsiniz.")
        return

    parts = (message.text or "").split(maxsplit=1)
    title = parts[1].strip()[:120] if len(parts) > 1 else f"{user.display_name} Odasi"

    async with AsyncSessionLocal() as db:
        area_res = await db.execute(
            select(GameArea)
            .where(GameArea.area_type == AreaType.PLAY_ZONE.value, GameArea.is_active.is_(True))
            .order_by(GameArea.id.asc())
            .limit(1)
        )
        area = area_res.scalar_one_or_none()
        if not area:
            await message.answer("Su anda aktif bir oyun alani tanimli degil. Yonetici panelinden oyun alani eklenmelidir.")
            return

        cfg_res = await db.execute(
            select(GameConfig).where(GameConfig.is_default.is_(True), GameConfig.is_active.is_(True)).limit(1)
        )
        cfg = cfg_res.scalar_one_or_none()
        if not cfg:
            cfg_res2 = await db.execute(select(GameConfig).where(GameConfig.is_active.is_(True)).limit(1))
            cfg = cfg_res2.scalar_one_or_none()
        if not cfg:
            await message.answer("Aktif oyun ayari profili bulunamadi.")
            return

        code = generate_room_code()
        invite = generate_invite_token()
        mode = cfg.settings_json.get("general", {}).get("default_mode", GameMode.SOLO.value)
        max_p = min(area.max_players, int(cfg.settings_json.get("general", {}).get("max_players", 20)))

        room = Room(
            code=code,
            title=title,
            owner_user_id=user.id,
            area_id=area.id,
            config_id=cfg.id,
            game_mode=mode,
            status=GameStatus.LOBBY.value,
            invite_token=invite,
            telegram_chat_id=message.chat.id if message.chat else None,
            max_players=max_p,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=6),
        )
        db.add(room)
        await db.flush()

        db.add(
            RoomPlayer(
                room_id=room.id,
                user_id=user.id,
                role=PlayerRole.HIDER.value,
                team=TeamType.NONE.value,
                player_status=PlayerStatus.READY.value,
                marker_variant=assign_marker_variant(set()),
                ready_at=datetime.now(timezone.utc),
            )
        )
        await db.commit()

    kb = build_open_webapp_keyboard(room_code=code, invite_token=invite)
    msg_text = (
        f"Oda kuruldu: {title}\n"
        f"Oda Kodu: {code}\n"
        f"Alan: {area.name}\n"
        f"Mod: {mode}\n"
        "Oyuncular Mini App uzerinden katilabilir."
    )
    if kb is None:
        msg_text += f"\nYerel Baglanti: {get_webapp_url(room_code=code, invite_token=invite)}"
    await message.answer(msg_text, reply_markup=kb)


@bot_router.message(Command("katil"))
async def cmd_join(message: Message) -> None:
    await _get_or_create_tg_user(message)
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Kullanim: /katil <ODA_KODU>")
        return
    code = parts[1].strip().upper()
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Room).where(Room.code == code))
        room = res.scalar_one_or_none()
        if not room:
            await message.answer(f"{code} kodlu oda bulunamadi.")
            return
        if room.status in (GameStatus.FINISHED.value, GameStatus.CANCELLED.value, GameStatus.ABORTED.value):
            await message.answer(f"{code} kodlu oda artik aktif degil ({room.status}).")
            return

    kb = build_open_webapp_keyboard(room_code=room.code, invite_token=room.invite_token)
    msg_text = f"Oda {room.title} ({room.code}) daveti hazir."
    if kb is None:
        msg_text += f"\nYerel Baglanti: {get_webapp_url(room_code=room.code, invite_token=room.invite_token)}"
    await message.answer(msg_text, reply_markup=kb)


@bot_router.message(Command("durum"))
async def cmd_status(message: Message) -> None:
    parts = (message.text or "").split(maxsplit=1)
    async with AsyncSessionLocal() as db:
        room = None
        if len(parts) > 1:
            code = parts[1].strip().upper()
            res = await db.execute(select(Room).where(Room.code == code))
            room = res.scalar_one_or_none()
        elif message.chat:
            res = await db.execute(
                select(Room)
                .where(Room.telegram_chat_id == message.chat.id)
                .order_by(Room.created_at.desc())
                .limit(1)
            )
            room = res.scalar_one_or_none()

        if not room:
            await message.answer("Bu sohbete bagli aktif oda bulunamadi. /durum <ODA_KODU> deneyin.")
            return

        players_res = await db.execute(
            select(RoomPlayer).where(
                RoomPlayer.room_id == room.id,
                RoomPlayer.player_status.notin_([PlayerStatus.LEFT.value, PlayerStatus.KICKED.value]),
            )
        )
        count = len(list(players_res.scalars().all()))
        kb = build_open_webapp_keyboard(room_code=room.code)
        msg_text = (
            f"Oda: {room.title} ({room.code})\n"
            f"Durum: {room.status}\n"
            f"Mod: {room.game_mode}\n"
            f"Oyuncu Sayisi: {count}/{room.max_players}"
        )
        if kb is None:
            msg_text += f"\nYerel Baglanti: {get_webapp_url(room_code=room.code)}"
        await message.answer(msg_text, reply_markup=kb)
