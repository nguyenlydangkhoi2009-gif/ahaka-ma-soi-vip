#!/usr/bin/env python3
"""Ahaka Ma Sói VIP — 1 người chơi đấu 15 AI, chat bằng Gemini (có fallback offline).
Chỉ dùng thư viện chuẩn Python để chạy nhẹ trên Render Free.
Gemini key: biến môi trường GEMINI_API_KEY trên Render, hoặc key người chơi
tự nhập trong trình duyệt (gửi kèm từng request, server không lưu)."""
import base64, json, os, random, re, secrets, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

VERSION = "1.1.0"
PORT = int(os.environ.get("PORT", "10000"))
GEMINI_BASE = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_ENV_KEY = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
try:
    from icon_data import ICON_WEBP_B64
    ICON_BYTES = base64.b64decode(ICON_WEBP_B64)
except Exception:
    ICON_BYTES = b""

ROLES = {
    "alpha":   {"name": "Sói Chúa",  "icon": "👑🐺", "team": "wolf",    "desc": "Đầu đàn bầy sói. Phiếu cắn đêm của bạn tính gấp đôi. Ban ngày hãy giả làm dân làng thật khéo."},
    "wolf":    {"name": "Ma Sói",    "icon": "🐺",   "team": "wolf",    "desc": "Mỗi đêm cùng bầy sói chọn một người để cắn. Ban ngày trà trộn, đổ tội cho dân làng."},
    "seer":    {"name": "Tiên Tri",  "icon": "🔮",   "team": "village", "desc": "Mỗi đêm soi thân phận thật của một người. Khéo léo dẫn dắt làng mà đừng lộ mình quá sớm."},
    "witch":   {"name": "Phù Thủy",  "icon": "🧪",   "team": "village", "desc": "Có 1 bình cứu sống và 1 bình độc, mỗi bình dùng một lần trong cả ván."},
    "guard":   {"name": "Bảo Vệ",    "icon": "🛡️",   "team": "village", "desc": "Mỗi đêm bảo vệ một người khỏi sói cắn. Không bảo vệ cùng một người hai đêm liên tiếp."},
    "hunter":  {"name": "Thợ Săn",   "icon": "🏹",   "team": "village", "desc": "Khi chết, bạn được bắn hạ một người bất kỳ kéo theo."},
    "cupid":   {"name": "Thần Tình Yêu", "icon": "💘", "team": "village", "desc": "Đêm đầu tiên ghép đôi hai người thành cặp tình nhân. Một người chết, người kia chết theo."},
    "jester":  {"name": "Kẻ Ngốc",   "icon": "🃏",   "team": "jester",  "desc": "Thắng một mình nếu bị làng treo cổ trong phiên bỏ phiếu ban ngày. Hãy làm mọi người nghi ngờ bạn!"},
    "elder":   {"name": "Già Làng",  "icon": "🧙",   "team": "village", "desc": "Sống sót qua lần sói cắn đầu tiên nhờ kinh nghiệm. Bị treo cổ thì vẫn chết như thường."},
    "villager":{"name": "Dân Làng",  "icon": "🌾",   "team": "village", "desc": "Không có phép thuật, chỉ có cái đầu lạnh. Nghe, phân tích và bỏ phiếu treo đúng sói."},
}
ROLE_POOL = ["alpha", "wolf", "wolf", "wolf", "seer", "witch", "guard",
             "hunter", "cupid", "jester", "elder",
             "villager", "villager", "villager", "villager", "villager"]

AI_PROFILES = [
    ("Kaito_07", "🦊", "Thách Đấu", "lạnh lùng, phân tích logic, ít nói nhưng câu nào chất câu đó"),
    ("MiuMiu", "🐱", "Kim Cương", "dễ thương, hay dùng emoji, nhưng quan sát rất kỹ"),
    ("SóiĐêm", "🌙", "Cao Thủ", "ngầu, thích khiêu khích, hay đùa cợt"),
    ("BéNa", "🌸", "Bạch Kim", "ngây thơ, hay hỏi ngược, dễ bị dắt nhưng trực giác tốt"),
    ("HoàngTửGió", "⚡", "Kim Cương", "nóng tính, quyết đoán, ghét vòng vo"),
    ("LunaChan", "✨", "Thách Đấu", "bí ẩn, nói nửa vời, thích thả hint"),
    ("TíNị", "🐸", "Vàng", "hài hước, meme, hay phá bầu không khí căng thẳng"),
    ("MắtBão", "👁️", "Cao Thủ", "sắc bén, hay bắt bẻ từng câu chữ"),
    ("CôBaSàiGòn", "💅", "Bạch Kim", "thẳng tính, nói giọng miền Nam, không nể ai"),
    ("ShadowVN", "🥷", "Thách Đấu", "im lặng quan sát, chỉ lên tiếng khi chắc chắn"),
    ("Pikachu99", "⚡", "Vàng", "nhiệt tình, hay spam, dễ bị cuốn theo đám đông"),
    ("HắcLong", "🐉", "Kim Cương", "tự tin, thích dẫn dắt làng, giọng thủ lĩnh"),
    ("YukiHime", "❄️", "Cao Thủ", "nhẹ nhàng, lịch sự, lập luận chặt chẽ"),
    ("ÔngKẹ", "👺", "Bạch Kim", "cọc cằn, hay nghi ngờ tất cả, khó tính"),
    ("MâyTrắng", "☁️", "Kim Cương", "hiền, hay bênh người yếu thế, ghét treo oan"),
    ("RồngĐen", "🔥", "Thách Đấu", "máu lửa, thích all-in, không sợ chết"),
    ("Sakura", "🌺", "Bạch Kim", "dịu dàng nhưng ghi nhớ mọi chi tiết nhỏ"),
    ("BóngMa", "👻", "Cao Thủ", "ít nói, thỉnh thoảng buông một câu lạnh sống lưng"),
]
RANKS = {"Vàng": "🥇", "Bạch Kim": "💠", "Kim Cương": "💎", "Cao Thủ": "🏆", "Thách Đấu": "👑"}

GAMES = {}
LOCK = threading.Lock()

def now_ms(): return int(time.time() * 1000)

def public_player(p, game, viewer):
    d = {"id": p["id"], "name": p["name"], "avatar": p["avatar"], "rank": p["rank"],
         "level": p["level"], "alive": p["alive"], "is_you": p["id"] == viewer["id"],
         "ping": p["ping"], "vip": p["vip"]}
    # Lộ role khi đã chết, khi ván kết thúc, hoặc là đồng đội sói của người xem
    if (not p["alive"]) or game["phase"] == "ended" or (
            ROLES[viewer["role"]]["team"] == "wolf" and ROLES[p["role"]]["team"] == "wolf"):
        d["role"] = p["role"]; d["role_name"] = ROLES[p["role"]]["name"]; d["role_icon"] = ROLES[p["role"]]["icon"]
    return d

def game_state(game):
    me = game["players"][0]
    st = {"game_id": game["id"], "version": VERSION, "phase": game["phase"], "day": game["day"],
          "mode": game["mode"], "players": [public_player(p, game, me) for p in game["players"]],
          "you": {"id": me["id"], "name": me["name"], "role": me["role"],
                  "role_name": ROLES[me["role"]]["name"], "role_icon": ROLES[me["role"]]["icon"],
                  "role_desc": ROLES[me["role"]]["desc"], "team": ROLES[me["role"]]["team"],
                  "alive": me["alive"]},
          "chat": game["chat"][-80:], "log": game["log"][-30:],
          "winner": game["winner"], "win_text": game["win_text"],
          "gemini_env": bool(GEMINI_ENV_KEY), "model": GEMINI_MODEL}
    if game["lovers"] and me["id"] in game["lovers"]:
        partner = next(p for p in game["players"] if p["id"] in game["lovers"] and p["id"] != me["id"])
        st["you"]["lover"] = partner["name"]
    if me["role"] == "witch":
        st["you"]["potions"] = {"save": game["witch_save"], "poison": game["witch_poison"]}
    return st

def add_log(game, text, kind="info"):
    game["log"].append({"t": now_ms(), "text": text, "kind": kind})

def add_chat(game, player, text):
    msg = {"id": secrets.token_hex(4), "pid": player["id"], "name": player["name"],
           "avatar": player["avatar"], "text": text[:400], "t": now_ms()}
    game["chat"].append(msg)
    return msg

def alive(game): return [p for p in game["players"] if p["alive"]]
def by_id(game, pid): return next((p for p in game["players"] if p["id"] == pid), None)

def check_win(game):
    if game["winner"]: return game["winner"]
    al = alive(game)
    if game["lovers"] and len(al) == 2 and all(p["id"] in game["lovers"] for p in al):
        game["winner"] = "lovers"; game["win_text"] = "💘 Cặp tình nhân là hai người sống sót cuối cùng!"
    else:
        wolves = [p for p in al if ROLES[p["role"]]["team"] == "wolf"]
        others = [p for p in al if ROLES[p["role"]]["team"] != "wolf"]
        if not wolves:
            game["winner"] = "village"; game["win_text"] = "🌾 Dân làng đã diệt sạch bầy sói!"
        elif len(wolves) >= len(others):
            game["winner"] = "wolf"; game["win_text"] = "🐺 Bầy sói đã chiếm ngôi làng!"
    if game["winner"]:
        game["phase"] = "ended"
        add_log(game, game["win_text"], "win")
    return game["winner"]

def kill(game, player, cause, deaths):
    """Giết một người + xử lý dây chuyền tình nhân / thợ săn AI. Trả về True nếu chết thật."""
    if not player or not player["alive"]: return False
    player["alive"] = False
    deaths.append({"id": player["id"], "name": player["name"], "role": player["role"],
                   "role_name": ROLES[player["role"]]["name"], "role_icon": ROLES[player["role"]]["icon"],
                   "cause": cause})
    add_log(game, f"💀 {player['name']} đã chết — {cause}. Thân phận: {ROLES[player['role']]['icon']} {ROLES[player['role']]['name']}", "death")
    # Tình nhân chết theo
    if game["lovers"] and player["id"] in game["lovers"]:
        partner = next((p for p in game["players"] if p["id"] in game["lovers"] and p["id"] != player["id"]), None)
        if partner and partner["alive"]:
            kill(game, partner, "đau lòng chết theo người yêu 💔", deaths)
    # Thợ săn AI bắn trả ngay; thợ săn là người chơi thì chờ chọn mục tiêu
    if player["role"] == "hunter" and not game["winner"]:
        if player["id"] == game["players"][0]["id"]:
            game["pending_hunter"] = True
        else:
            targets = [p for p in alive(game) if p["id"] != player["id"]]
            if targets:
                tgt = max(targets, key=lambda p: game["suspicion"].get(p["id"], 0) + random.random() * 2)
                add_log(game, f"🏹 {player['name']} (Thợ Săn) giương cung bắn {tgt['name']}!", "hunter")
                kill(game, tgt, "bị Thợ Săn bắn hạ 🏹", deaths)
    return True

def weighted_pick(cands, weights):
    total = sum(max(w, 0.01) for w in weights)
    r = random.random() * total
    for c, w in zip(cands, weights):
        r -= max(w, 0.01)
        if r <= 0: return c
    return cands[-1]

def ai_suspicion_weight(game, voter, target):
    s = 1.0 + game["suspicion"].get(target["id"], 0)
    if ROLES[voter["role"]]["team"] == "wolf":
        if ROLES[target["role"]]["team"] == "wolf": return 0.02
        if target["role"] in ("seer", "witch"): s += 3  # sói ưu tiên diệt chức năng (AI sói "đánh hơi")
    if voter["role"] == "seer" and game["seer_known"].get(target["id"]) == "wolf":
        s += 20
    if target["id"] == game["players"][0]["id"]:
        s += 0.6  # AI để ý người chơi thật hơn một chút cho kịch tính
    return s

def new_game(name, avatar, mode):
    profiles = random.sample(AI_PROFILES, 15)
    roles = ROLE_POOL[:]
    random.shuffle(roles)
    players = [{"id": "you", "name": name, "avatar": avatar, "rank": "VIP 👑", "level": random.randint(30, 60),
                "alive": True, "role": roles[0], "personality": "người chơi thật", "ping": random.randint(8, 30), "vip": True}]
    for i, (n, av, rank, pers) in enumerate(profiles):
        players.append({"id": f"ai{i+1}", "name": n, "avatar": av, "rank": rank,
                        "level": random.randint(12, 80), "alive": True, "role": roles[i + 1],
                        "personality": pers, "ping": random.randint(12, 95),
                        "vip": rank in ("Cao Thủ", "Thách Đấu")})
    game = {"id": secrets.token_hex(8), "players": players, "phase": "night", "day": 1, "mode": mode,
            "chat": [], "log": [], "winner": None, "win_text": "", "lovers": None,
            "witch_save": True, "witch_poison": True, "guard_last": None, "elder_shield": True,
            "suspicion": {p["id"]: random.uniform(0, 3.0) for p in players},
            "seer_known": {}, "pending_hunter": False, "night_ctx": None,
            "created": time.time(), "discussed_day": 0}
    add_log(game, f"🌕 Đêm {1} buông xuống ngôi làng. 16 người, 4 con sói đang ẩn nấp…", "night")
    return game

# ---------- Đêm ----------
def compute_night(game, action):
    """Tính các hành động đêm (trừ quyết định phù thủy). Trả ctx để resolve."""
    me = game["players"][0]
    ctx = {"seer_result": None, "events": []}
    al = alive(game)
    # Cupid đêm 1
    cupid = next((p for p in al if p["role"] == "cupid"), None)
    if game["day"] == 1 and cupid and not game["lovers"]:
        if cupid["id"] == me["id"] and len(action.get("lovers") or []) == 2:
            pair = [by_id(game, x) for x in action["lovers"]]
            pair = [p for p in pair if p and p["alive"]]
        else:
            pair = random.sample(al, 2)
        if len(pair) == 2:
            game["lovers"] = [pair[0]["id"], pair[1]["id"]]
            ctx["events"].append("💘 Thần Tình Yêu đã ghép đôi một cặp tình nhân trong bóng tối…")
            if me["id"] in game["lovers"]:
                partner = pair[1] if pair[0]["id"] == me["id"] else pair[0]
                ctx["events"].append(f"💘 Bạn bị mũi tên tình yêu bắn trúng! Người yêu của bạn là {partner['name']}. Một trong hai chết, người kia chết theo.")
    # Bảo vệ
    guard = next((p for p in al if p["role"] == "guard"), None)
    protected = None
    if guard:
        if guard["id"] == me["id"] and action.get("target"):
            protected = by_id(game, action["target"])
        else:
            cands = [p for p in al if p["id"] != game["guard_last"]]
            protected = weighted_pick(cands, [1 + (2 if p["role"] in ("seer", "witch") else 0) for p in cands])
        if protected:
            if protected["id"] == game["guard_last"] and guard["id"] == me["id"]:
                ctx["events"].append("🛡️ Không thể bảo vệ cùng một người hai đêm liên tiếp — lá chắn đêm nay bị hủy.")
                protected = None
            else:
                game["guard_last"] = protected["id"]
    ctx["protected_id"] = protected["id"] if protected else None
    # Tiên tri
    seer = next((p for p in al if p["role"] == "seer"), None)
    if seer:
        if seer["id"] == me["id"] and action.get("target"):
            tgt = by_id(game, action["target"])
        else:
            cands = [p for p in al if p["id"] != seer["id"] and p["id"] not in game["seer_known"]]
            tgt = weighted_pick(cands, [1 + game["suspicion"].get(p["id"], 0) for p in cands]) if cands else None
        if tgt:
            is_wolf = ROLES[tgt["role"]]["team"] == "wolf"
            game["seer_known"][tgt["id"]] = "wolf" if is_wolf else "good"
            if seer["id"] == me["id"]:
                ctx["seer_result"] = {"name": tgt["name"], "is_wolf": is_wolf,
                                      "text": f"🔮 Quả cầu pha lê hiện rõ: {tgt['name']} là {'🐺 MA SÓI!' if is_wolf else '🌾 người tốt.'}"}
    # Sói cắn
    wolves = [p for p in al if ROLES[p["role"]]["team"] == "wolf"]
    votes = {}
    for w in wolves:
        if w["id"] == me["id"] and action.get("target"):
            tgt = by_id(game, action["target"])
            if tgt and tgt["alive"] and ROLES[tgt["role"]]["team"] != "wolf":
                votes[tgt["id"]] = votes.get(tgt["id"], 0) + (2 if w["role"] == "alpha" else 1)
                continue
        cands = [p for p in al if ROLES[p["role"]]["team"] != "wolf"]
        tgt = weighted_pick(cands, [ai_suspicion_weight(game, w, p) for p in cands])
        votes[tgt["id"]] = votes.get(tgt["id"], 0) + (2 if w["role"] == "alpha" else 1)
    victim_id = max(votes, key=votes.get) if votes else None
    ctx["victim_id"] = victim_id
    return ctx

def resolve_night(game, ctx, witch_action):
    me = game["players"][0]
    deaths, events = [], list(ctx["events"])
    victim = by_id(game, ctx["victim_id"]) if ctx["victim_id"] else None
    saved = False
    # Phù thủy AI tự quyết
    witch = next((p for p in alive(game) if p["role"] == "witch"), None)
    poison_target = None
    if witch and witch["id"] != me["id"]:
        if victim and game["witch_save"] and (victim["role"] in ("seer", "witch", "guard") or random.random() < 0.25):
            saved = True; game["witch_save"] = False
        elif game["witch_poison"] and random.random() < 0.35:
            cands = [p for p in alive(game) if p["id"] != witch["id"]]
            poison_target = weighted_pick(cands, [0.3 + game["suspicion"].get(p["id"], 0) for p in cands])
            game["witch_poison"] = False
    elif witch and witch["id"] == me["id"] and witch_action:
        if witch_action.get("save") and game["witch_save"]:
            saved = True; game["witch_save"] = False
        if witch_action.get("poison") and game["witch_poison"]:
            poison_target = by_id(game, witch_action["poison"])
            if poison_target: game["witch_poison"] = False
    if victim:
        if ctx["protected_id"] == victim["id"]:
            events.append(f"🛡️ Sói lao vào {victim['name']} nhưng bị Bảo Vệ chặn đứng! Không ai chết vì sói đêm nay.")
            add_log(game, "🛡️ Bảo Vệ đã cứu một mạng đêm qua.", "save")
        elif saved:
            events.append("🧪 Phù Thủy đã dùng bình cứu sống! Nạn nhân của sói thoát chết trong gang tấc.")
            add_log(game, "🧪 Phù Thủy dùng bình cứu sống.", "save")
        elif victim["role"] == "elder" and game["elder_shield"]:
            game["elder_shield"] = False
            events.append(f"🧙 {victim['name']} bị sói vồ nhưng Già Làng kinh nghiệm đã thoát nạn lần đầu!")
            add_log(game, f"🧙 {victim['name']} thoát chết nhờ là Già Làng.", "save")
        else:
            kill(game, victim, "bị sói cắn trong đêm 🐺", deaths)
    else:
        events.append("🌙 Một đêm yên bình lạ thường…")
    if poison_target and poison_target["alive"]:
        events.append("🧪 Một bình độc đã được rót trong bóng tối…")
        kill(game, poison_target, "trúng độc của Phù Thủy 🧪", deaths)
    if not deaths and not any("🛡️" in e or "🧪" in e or "🧙" in e for e in events):
        events.append("☀️ Bình minh lên, cả làng còn nguyên vẹn!")
    check_win(game)
    if not game["winner"] and not game["pending_hunter"]:
        game["phase"] = "day"
    elif game["pending_hunter"]:
        game["phase"] = "hunter"; game["hunter_from"] = "night"
    add_log(game, f"☀️ Ngày {game['day']} — cả làng thức dậy bàn bạc.", "day")
    return {"deaths": deaths, "events": events, "seer_result": ctx["seer_result"]}

# ---------- Chat AI: Gemini + fallback ----------
FALLBACK_LINES = [
    "Tui thấy {t} hôm qua im lặng bất thường á, đáng ngờ lắm 👀",
    "{t} nói chuyện cứ vòng vo, tui vote {t} trước cho chắc",
    "Khoan, đừng treo vội. {t} chưa chắc là sói đâu, nghe người ta giải thích đã",
    "Đêm qua tui nghe tiếng động lạ gần nhà {t}… không biết có liên quan không",
    "Ai là tiên tri thì hint nhẹ đi, làng sắp loạn rồi 😭",
    "Tui tin {t} là người tốt, ánh mắt không biết nói dối đâu",
    "Sói thường hay hùa theo đám đông. Để ý ai vote theo phong trào nha",
    "{t} ơi giải thích đi, sao lúc nãy bạn né câu hỏi vậy?",
    "Mình phân tích nè: sói sẽ không tự đẩy mình vào tâm điểm, nên người ồn nhất chưa chắc là sói",
    "Vote {t} đi mọi người, trực giác tui mách vậy 🔥",
    "Hmm {t} bênh người kia hơi quá tay, có khi là đồng bọn che nhau",
    "Đừng để sói dắt mũi. Nhìn lại phiếu vote hôm trước là ra manh mối đó",
]
WOLF_LINES = [
    "Tui là dân làng chính hiệu nha, ai nghi tui là sói đang dắt đó 😤",
    "Theo tui {t} khả nghi nhất, vote {t} là hợp lý",
    "Tiên tri đâu rồi? Không ai lộ diện thì làng tự mò thôi",
    "Tui đồng ý với ý kiến trên, {t} có vấn đề thật",
    "Đêm qua tui ngủ say như chết, không biết gì hết á",
]
JESTER_LINES = [
    "Vote tui đi, tui là sói nè, cắn hết làng luôn 😈",
    "Ai không vote tui là sói hết, tin tui đi kkk",
    "Tui biết hết mọi thứ nhưng tui không nói đâu 🤫",
]

def fallback_chat(game, speakers, player_msg):
    msgs = []
    al = alive(game)
    for sp in speakers:
        cands = [p for p in al if p["id"] != sp["id"]]
        tgt = weighted_pick(cands, [0.5 + game["suspicion"].get(p["id"], 0) for p in cands])
        pool = WOLF_LINES if ROLES[sp["role"]]["team"] == "wolf" else (JESTER_LINES if sp["role"] == "jester" else FALLBACK_LINES)
        text = random.choice(pool).format(t=tgt["name"])
        if player_msg and random.random() < 0.4:
            text = random.choice([
                f"Ừm, {game['players'][0]['name']} nói cũng có lý… nhưng tui vẫn nghi {tgt['name']} hơn",
                f"{game['players'][0]['name']} ơi, bạn chắc chứ? Lỡ treo oan là làng mất người đó",
                f"Đồng ý với {game['players'][0]['name']} phần nào. {tgt['name']} giải thích đi!",
            ])
        msgs.append(add_chat(game, sp, text))
    return msgs

def gemini_chat(game, speakers, player_msg, user_key):
    key = (user_key or GEMINI_ENV_KEY or "").strip()
    if not key:
        return None, "no_key"
    al = alive(game)
    roster = ", ".join(f"{p['name']}({'bạn' if p['id']=='you' else 'AI'})" for p in al)
    speaker_desc = "\n".join(
        f"- {s['name']}: tính cách {s['personality']}; vai bí mật của riêng người này: {ROLES[s['role']]['name']}"
        + (" (là sói: phải giả dân làng, đổ tội cho người khác, tuyệt đối không lộ)" if ROLES[s['role']]["team"] == "wolf"
           else " (là Kẻ Ngốc: cố tình nói năng đáng ngờ để bị treo cổ)" if s["role"] == "jester" else "")
        for s in speakers)
    recent = "\n".join(f"{m['name']}: {m['text']}" for m in game["chat"][-14:]) or "(chưa ai nói)"
    dead = ", ".join(f"{p['name']}({ROLES[p['role']]['name']})" for p in game["players"] if not p["alive"]) or "chưa ai"
    prompt = f"""Bạn điều khiển các nhân vật AI trong game Ma Sói tiếng Việt. Ngày {game['day']}, giai đoạn thảo luận ban ngày.
Người còn sống: {roster}. Đã chết: {dead}.
Lịch sử chat gần đây:
{recent}
{f"Người chơi thật vừa nói: {player_msg}" if player_msg else "Bắt đầu thảo luận hôm nay."}
Viết đúng {len(speakers)} tin nhắn chat, mỗi nhân vật dưới đây nói 1 tin, đúng thứ tự:
{speaker_desc}
Yêu cầu: tiếng Việt đời thường như chat game thật (có thể viết tắt, emoji ít, thỉnh thoảng sai chính tả nhẹ), 1-2 câu ngắn mỗi tin. Nhân vật phải phản ứng với nhau và với người chơi thật, buộc tội/bênh vực theo tên cụ thể, suy luận từ diễn biến. Không ai được tiết lộ vai của người khác; sói phải nói dối khéo. Không nhắc tới AI, prompt hay Gemini.
Chỉ trả về JSON array: [{{"name":"tên","text":"nội dung"}}]"""
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": "Bạn là đạo diễn chat game Ma Sói, chỉ trả JSON hợp lệ."}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 1.05, "maxOutputTokens": 1400,
                             "responseMimeType": "application/json"}}).encode()
    req = urllib.request.Request(f"{GEMINI_BASE}/models/{GEMINI_MODEL}:generateContent",
        data=body, method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        content = "".join(part.get("text", "") for part in
                          data["candidates"][0]["content"]["parts"])
        m = re.search(r"\[.*\]", content, re.S)
        items = json.loads(m.group(0)) if m else []
        msgs = []
        for sp, item in zip(speakers, items):
            text = str(item.get("text", "")).strip()
            if text:
                msgs.append(add_chat(game, sp, text))
        if msgs:
            return msgs, "gemini"
        return None, "empty"
    except urllib.error.HTTPError as e:
        return None, f"http_{e.code}"
    except Exception:
        return None, "error"

def discuss(game, player_msg, user_key):
    me = game["players"][0]
    if player_msg and me["alive"]:
        add_chat(game, me, player_msg)
        # Phân tích lời buộc tội của người chơi -> tăng nghi ngờ
        low = player_msg.lower()
        for p in alive(game):
            if p["id"] != "you" and p["name"].lower() in low:
                if any(w in low for w in ("sói", "soi", "nghi", "vote", "treo", "giết", "đáng ngờ")):
                    game["suspicion"][p["id"]] = game["suspicion"].get(p["id"], 0) + 1.2
                if any(w in low for w in ("tin", "tốt", "không phải")):
                    game["suspicion"][p["id"]] = max(0, game["suspicion"].get(p["id"], 0) - 0.8)
    speakers = [p for p in alive(game) if p["id"] != "you"]
    random.shuffle(speakers)
    n = 4 if player_msg else 7
    speakers = speakers[:n]
    msgs, source = gemini_chat(game, speakers, player_msg, user_key)
    if not msgs:
        msgs = fallback_chat(game, speakers, player_msg)
        source = "fallback:" + source
    for m in msgs:
        for p in alive(game):
            if p["id"] != m["pid"] and p["name"].lower() in m["text"].lower():
                game["suspicion"][p["id"]] = game["suspicion"].get(p["id"], 0) + 0.45
    return msgs, source

# ---------- Bỏ phiếu ----------
def do_vote(game, target_id):
    me = game["players"][0]
    al = alive(game)
    tally, ballots = {}, []
    for p in al:
        if p["id"] == "you":
            tgt = by_id(game, target_id) if target_id else None
            if not tgt or not tgt["alive"] or tgt["id"] == "you":
                continue
        elif p["role"] == "jester":
            tgt = p  # kẻ ngốc tự vote mình, mong bị treo
            if random.random() < 0.5:
                cands = [x for x in al if x["id"] != p["id"]]
                tgt = weighted_pick(cands, [0.5 + game["suspicion"].get(x["id"], 0) for x in cands])
        else:
            cands = [x for x in al if x["id"] != p["id"]]
            hard = 1.6 if game["mode"] == "vip" else 1.0
            tgt = weighted_pick(cands, [(ai_suspicion_weight(game, p, x)) ** hard for x in cands])
        tally[tgt["id"]] = tally.get(tgt["id"], 0) + 1
        ballots.append({"voter": p["name"], "voter_id": p["id"], "target": tgt["name"], "target_id": tgt["id"]})
    deaths, events = [], []
    if tally:
        top = max(tally.values())
        tied = [tid for tid, c in tally.items() if c == top]
        if len(tied) > 1:
            events.append("⚖️ Hòa phiếu! Làng không thống nhất được, không ai bị treo hôm nay.")
            add_log(game, "⚖️ Hòa phiếu treo cổ.", "vote")
        else:
            victim = by_id(game, tied[0])
            events.append(f"🪢 {victim['name']} bị treo cổ với {top} phiếu!")
            if victim["role"] == "jester":
                kill(game, victim, "bị làng treo cổ 🪢", deaths)
                game["winner"] = "jester"
                game["win_text"] = f"🃏 {victim['name']} là Kẻ Ngốc — bị treo cổ chính là chiến thắng của hắn!"
                game["phase"] = "ended"
                add_log(game, game["win_text"], "win")
            else:
                kill(game, victim, "bị làng treo cổ 🪢", deaths)
    if not game["winner"]:
        check_win(game)
    if not game["winner"] and not game["pending_hunter"]:
        game["day"] += 1
        game["phase"] = "night"
        add_log(game, f"🌕 Đêm {game['day']} buông xuống…", "night")
    elif game["pending_hunter"] and not game["winner"]:
        game["phase"] = "hunter"; game["hunter_from"] = "vote"
    return {"tally": tally, "ballots": ballots, "deaths": deaths, "events": events}

# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers(); self.wfile.write(body)
    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20000: return {}
        try: return json.loads(self.rfile.read(n).decode() or "{}")
        except Exception: return {}
    def user_key(self):
        k = (self.headers.get("X-Gemini-Key") or "").strip()
        return k if 10 <= len(k) <= 200 else ""
    def get_game(self, gid):
        with LOCK:
            # dọn ván cũ quá 3 giờ
            for k in [k for k, v in GAMES.items() if time.time() - v["created"] > 10800]:
                del GAMES[k]
            return GAMES.get(gid)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            body = HTML_PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers(); self.wfile.write(body)
        elif path in ("/icon.webp", "/favicon.ico"):
            if not ICON_BYTES: return self.send_json({"error": "no icon"}, 404)
            self.send_response(200)
            self.send_header("Content-Type", "image/webp")
            self.send_header("Content-Length", str(len(ICON_BYTES)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers(); self.wfile.write(ICON_BYTES)
        elif path == "/api/health":
            self.send_json({"ok": True, "version": VERSION, "gemini_env": bool(GEMINI_ENV_KEY), "model": GEMINI_MODEL})
        elif path.startswith("/api/game/") and path.endswith("/state"):
            game = self.get_game(path.split("/")[3])
            if not game: return self.send_json({"error": "Ván không còn tồn tại (server vừa khởi động lại). Hãy ghép trận mới."}, 404)
            self.send_json({"state": game_state(game)})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        data = self.read_json()
        if path == "/api/match":
            name = re.sub(r"[<>]", "", str(data.get("name") or "Mặc")).strip()[:20] or "Mặc"
            avatar = str(data.get("avatar") or "🐺")[:4]
            mode = data.get("mode") if data.get("mode") in ("normal", "vip") else "vip"
            game = new_game(name, avatar, mode)
            with LOCK: GAMES[game["id"]] = game
            return self.send_json({"state": game_state(game)})
        if path == "/api/gemini/test":
            key = self.user_key() or GEMINI_ENV_KEY
            if not key: return self.send_json({"ok": False, "error": "Chưa có API key."})
            body = json.dumps({"contents": [{"parts": [{"text": "hi"}]}],
                               "generationConfig": {"maxOutputTokens": 5}}).encode()
            req = urllib.request.Request(f"{GEMINI_BASE}/models/{GEMINI_MODEL}:generateContent",
                data=body, method="POST",
                headers={"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=12) as r:
                    json.loads(r.read().decode())
                return self.send_json({"ok": True, "model": GEMINI_MODEL})
            except urllib.error.HTTPError as e:
                hint = {400: "Key Gemini sai định dạng hoặc đã bị thu hồi.",
                        403: "Key bị chặn quyền truy cập Gemini API.",
                        429: "Hết quota Gemini miễn phí hôm nay hoặc bị giới hạn tốc độ, thử lại sau."}.get(e.code, f"Gemini trả lỗi {e.code}.")
                return self.send_json({"ok": False, "error": hint})
            except Exception:
                return self.send_json({"ok": False, "error": "Không kết nối được tới Gemini."})
        m = re.match(r"^/api/game/([a-f0-9]+)/(night|discuss|vote|hunter)$", path)
        if not m: return self.send_json({"error": "not found"}, 404)
        game = self.get_game(m.group(1))
        if not game: return self.send_json({"error": "Ván không còn tồn tại. Hãy ghép trận mới."}, 404)
        action_name = m.group(2)
        with LOCK:
            me = game["players"][0]
            if game["phase"] == "ended":
                return self.send_json({"state": game_state(game), "events": ["Ván đã kết thúc."]})
            if action_name == "night":
                if game["phase"] != "night":
                    return self.send_json({"error": "Chưa tới đêm."}, 400)
                if game["night_ctx"] is None:
                    game["night_ctx"] = compute_night(game, data)
                ctx = game["night_ctx"]
                # Phù thủy là người chơi: cho xem nạn nhân rồi mới quyết định
                if (me["role"] == "witch" and me["alive"] and not data.get("witch_done")
                        and (game["witch_save"] or game["witch_poison"])):
                    victim = by_id(game, ctx["victim_id"]) if ctx["victim_id"] else None
                    protected = ctx["protected_id"] == ctx["victim_id"]
                    return self.send_json({"need_witch": True, "state": game_state(game),
                        "victim_name": victim["name"] if victim else None,
                        "victim_protected": protected,
                        "events": ctx["events"]})
                result = resolve_night(game, ctx, data)
                game["night_ctx"] = None
                return self.send_json({**result, "state": game_state(game)})
            if action_name == "discuss":
                if game["phase"] != "day":
                    return self.send_json({"error": "Chỉ thảo luận ban ngày."}, 400)
                msg = re.sub(r"[<>]", "", str(data.get("message") or "")).strip()[:300]
                msgs, source = discuss(game, msg, self.user_key())
                return self.send_json({"messages": msgs, "source": source, "state": game_state(game)})
            if action_name == "vote":
                if game["phase"] != "day":
                    return self.send_json({"error": "Chưa tới phiên bỏ phiếu."}, 400)
                result = do_vote(game, data.get("target") if me["alive"] else None)
                return self.send_json({**result, "state": game_state(game)})
            if action_name == "hunter":
                if not game["pending_hunter"]:
                    return self.send_json({"error": "Không có phát bắn nào đang chờ."}, 400)
                game["pending_hunter"] = False
                deaths, events = [], []
                tgt = by_id(game, data.get("target") or "")
                if tgt and tgt["alive"]:
                    events.append(f"🏹 Bạn giương cung bắn hạ {tgt['name']}!")
                    kill(game, tgt, "bị Thợ Săn bắn hạ 🏹", deaths)
                check_win(game)
                if not game["winner"]:
                    # Sau đêm -> sang ngày; sau vote -> sang đêm hôm sau
                    if game["phase"] == "hunter" and game.get("hunter_from") == "vote":
                        game["day"] += 1; game["phase"] = "night"
                    else:
                        game["phase"] = "day"
                return self.send_json({"deaths": deaths, "events": events, "state": game_state(game)})

def main():
    print(f"Ahaka Ma Soi VIP v{VERSION} on :{PORT} gemini_env={bool(GEMINI_ENV_KEY)} model={GEMINI_MODEL}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Ahaka Ma Sói VIP — 15 AI đấu người chơi</title>
<meta name="description" content="Game Ma Sói VIP: ghép trận với 15 AI biết chat như thật bằng Gemini, đủ vai Sói Chúa, Tiên Tri, Phù Thủy, Thợ Săn...">
<link rel="icon" type="image/webp" href="/icon.webp">
<link rel="apple-touch-icon" href="/icon.webp">
<style>
*{box-sizing:border-box;margin:0;padding:0}
:root{--gold:#f5c451;--gold2:#ffdf8e;--red:#e63946;--bg:#070510;--card:rgba(24,18,44,.82);--line:rgba(245,196,81,.35);--txt:#f3ead8;--mut:#b8a888}
body{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--txt);min-height:100vh;overflow-x:hidden}
body.shake{animation:shake .5s}@keyframes shake{0%,100%{transform:none}20%{transform:translate(-6px,3px)}40%{transform:translate(6px,-3px)}60%{transform:translate(-4px,-2px)}80%{transform:translate(4px,2px)}}
.sky{position:fixed;inset:0;z-index:-2;background:radial-gradient(900px 500px at 80% -10%,rgba(230,57,70,.28),transparent 60%),radial-gradient(700px 500px at 10% 110%,rgba(88,28,135,.45),transparent 60%),linear-gradient(#0b0720,#070510 55%,#12071c)}
.moon{position:fixed;top:34px;right:6vw;width:110px;height:110px;border-radius:50%;z-index:-1;background:radial-gradient(circle at 38% 35%,#fff3d6,#f5c451 55%,#c0392b 130%);box-shadow:0 0 70px 22px rgba(245,196,81,.35),0 0 160px 60px rgba(230,57,70,.18);animation:moonPulse 5s ease-in-out infinite}
@keyframes moonPulse{50%{box-shadow:0 0 90px 30px rgba(245,196,81,.5),0 0 190px 80px rgba(230,57,70,.25)}}
.star{position:fixed;border-radius:50%;background:#fff;z-index:-1;animation:tw 2.6s ease-in-out infinite}
@keyframes tw{50%{opacity:.15}}
.fog{position:fixed;left:-20%;width:140%;height:180px;bottom:-60px;z-index:-1;background:radial-gradient(50% 100% at 50% 100%,rgba(200,190,255,.16),transparent 70%);animation:fogMove 14s ease-in-out infinite alternate;pointer-events:none}
@keyframes fogMove{to{transform:translateX(6%)}}
.wrap{max-width:1180px;margin:0 auto;padding:18px 14px 60px}
.logo{text-align:center;padding:26px 0 6px}
.gameicon{width:128px;height:128px;border-radius:30px;border:2px solid var(--gold);box-shadow:0 0 44px rgba(245,196,81,.45),0 18px 44px rgba(0,0,0,.6);animation:floaty 3.6s ease-in-out infinite}
@keyframes floaty{50%{transform:translateY(-8px)}}
.avaimg{width:100%;height:100%;object-fit:cover;border-radius:inherit;display:block}
.av{overflow:hidden;padding:0}.av img{width:100%;height:100%;object-fit:cover;display:block}
.pcard .ava img{width:44px;height:44px;border-radius:13px;object-fit:cover;border:1.5px solid var(--gold)}
.slot .ava img{width:46px;height:46px;border-radius:13px;object-fit:cover}
.radar .core img{width:104px;height:104px;border-radius:26px;object-fit:cover;box-shadow:0 0 30px rgba(245,196,81,.5)}
.face .cardicon{width:168px;height:168px;border-radius:36px;border:2px solid var(--gold);box-shadow:0 0 44px rgba(245,196,81,.45)}
h1{font-size:clamp(38px,8vw,68px);letter-spacing:2px;background:linear-gradient(180deg,#fff6da,var(--gold) 55%,#b97e10);-webkit-background-clip:text;background-clip:text;color:transparent;text-shadow:0 0 34px rgba(245,196,81,.25)}
.logo p{color:var(--mut);margin-top:6px;font-size:15px}
.vipbadge{display:inline-block;margin-top:10px;padding:5px 16px;border:1px solid var(--line);border-radius:99px;color:var(--gold2);background:rgba(245,196,81,.08);font-weight:700;letter-spacing:2px;font-size:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:20px;backdrop-filter:blur(10px);box-shadow:0 18px 50px rgba(0,0,0,.5)}
.grid2{display:grid;grid-template-columns:1.15fr .85fr;gap:16px;margin-top:20px}
@media(max-width:820px){.grid2{grid-template-columns:1fr}}
label{font-size:13px;color:var(--mut);font-weight:600;letter-spacing:.4px}
input[type=text],input[type=password]{width:100%;margin:7px 0 14px;padding:14px;border-radius:13px;border:1px solid var(--line);background:rgba(0,0,0,.4);color:var(--txt);font-size:16px;outline:none}
input:focus{border-color:var(--gold);box-shadow:0 0 0 3px rgba(245,196,81,.18)}
.avatars{display:flex;gap:9px;flex-wrap:wrap;margin:8px 0 16px}
.av{font-size:27px;width:52px;height:52px;border-radius:15px;border:2px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);cursor:pointer;transition:.15s}
.av.sel{border-color:var(--gold);background:rgba(245,196,81,.16);transform:scale(1.1);box-shadow:0 0 18px rgba(245,196,81,.4)}
.modes{display:grid;grid-template-columns:1fr 1fr;gap:11px;margin:8px 0 18px}
.mode{border:1.5px solid rgba(255,255,255,.15);border-radius:16px;padding:14px;cursor:pointer;background:rgba(255,255,255,.04);transition:.15s}
.mode.sel{border-color:var(--gold);background:linear-gradient(160deg,rgba(245,196,81,.18),rgba(230,57,70,.1));box-shadow:0 0 22px rgba(245,196,81,.22)}
.mode b{font-size:16px}.mode span{display:block;color:var(--mut);font-size:12.5px;margin-top:4px;line-height:1.45}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;border:none;cursor:pointer;border-radius:14px;padding:14px 22px;font-size:16px;font-weight:800;transition:.15s;color:#241a02;background:linear-gradient(180deg,var(--gold2),var(--gold) 60%,#d99a1f);box-shadow:0 8px 26px rgba(245,196,81,.35)}
.btn:hover{transform:translateY(-2px)}.btn:active{transform:scale(.98)}.btn:disabled{opacity:.45;transform:none;cursor:wait}
.btn.big{width:100%;padding:18px;font-size:19px;letter-spacing:1px}
.btn.ghost{background:rgba(255,255,255,.07);color:var(--txt);border:1px solid var(--line);box-shadow:none}
.btn.red{background:linear-gradient(180deg,#ff7b86,var(--red) 60%,#a41623);color:#fff;box-shadow:0 8px 26px rgba(230,57,70,.4)}
.btn.small{padding:9px 15px;font-size:14px;border-radius:11px}
h2{font-size:19px;margin-bottom:12px;color:var(--gold2)}
.small{font-size:13px;color:var(--mut);line-height:1.55}
.roles{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:14px}
.rolecard{border:1px solid rgba(255,255,255,.12);border-radius:15px;padding:13px;background:rgba(255,255,255,.04)}
.rolecard .ic{font-size:26px}.rolecard b{display:block;margin:5px 0 3px;font-size:14.5px}.rolecard span{font-size:12px;color:var(--mut);line-height:1.45;display:block}
.dsstatus{padding:11px 14px;border-radius:12px;font-size:13.5px;margin-bottom:12px;border:1px solid var(--line);background:rgba(0,0,0,.3);line-height:1.5}
.hidden{display:none!important}
/* ghép trận */
.radar{width:190px;height:190px;margin:8px auto 18px;border-radius:50%;position:relative;border:2px solid var(--line);background:radial-gradient(circle,rgba(245,196,81,.12),transparent 70%)}
.radar:before,.radar:after{content:"";position:absolute;inset:26%;border:1px solid rgba(245,196,81,.3);border-radius:50%}
.radar:after{inset:6%}
.sweep{position:absolute;inset:0;border-radius:50%;background:conic-gradient(from 0deg,rgba(245,196,81,.55),transparent 22%);animation:spin 1.6s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.radar .core{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:46px}
.slots{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:16px}
.slot{border:1.5px dashed rgba(255,255,255,.18);border-radius:15px;padding:12px;min-height:76px;color:var(--mut);font-size:13px;display:flex;align-items:center;justify-content:center;text-align:center}
.slot.filled{border-style:solid;border-color:var(--line);background:rgba(245,196,81,.07);color:var(--txt);justify-content:flex-start;text-align:left;animation:pop .35s}
@keyframes pop{from{transform:scale(.8);opacity:0}}
.slot .ava{font-size:30px;margin-right:10px}.slot b{font-size:14.5px}.slot span{display:block;font-size:11.5px;color:var(--mut)}
/* game */
.topbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:8px 0 14px}
.phasepill{padding:9px 18px;border-radius:99px;font-weight:800;border:1px solid var(--line);background:rgba(0,0,0,.45)}
.phasepill.night{color:#bcd0ff}.phasepill.day{color:var(--gold2)}
.timer{font-variant-numeric:tabular-nums;font-weight:800;color:var(--gold2)}
.mycard{margin-left:auto;display:flex;align-items:center;gap:10px;border:1px solid var(--line);border-radius:15px;padding:8px 14px;background:linear-gradient(150deg,rgba(245,196,81,.16),rgba(0,0,0,.35))}
.gamegrid{display:grid;grid-template-columns:1.05fr .95fr;gap:16px;align-items:start}
@media(max-width:900px){.gamegrid{grid-template-columns:1fr}}
.pgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:9px}
@media(max-width:520px){.pgrid{grid-template-columns:repeat(3,1fr)}}
.pcard{position:relative;border:1.5px solid rgba(255,255,255,.13);border-radius:16px;padding:11px 6px 9px;text-align:center;background:rgba(255,255,255,.045);transition:.15s;overflow:hidden}
.pcard .ava{font-size:32px;line-height:1.15}
.pcard b{display:block;font-size:12.5px;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pcard span{font-size:10.5px;color:var(--mut);display:block}
.pcard.you{border-color:var(--gold);background:linear-gradient(170deg,rgba(245,196,81,.2),rgba(0,0,0,.3));box-shadow:0 0 18px rgba(245,196,81,.25)}
.pcard.dead{opacity:.42;filter:grayscale(.9)}
.pcard.dead:after{content:"💀";position:absolute;top:5px;right:7px;font-size:16px}
.pcard.pickable{cursor:pointer}.pcard.pickable:hover{border-color:var(--gold2);transform:translateY(-2px)}
.pcard.picked{border-color:var(--red);background:rgba(230,57,70,.22);box-shadow:0 0 20px rgba(230,57,70,.5)}
.pcard .votecount{position:absolute;top:5px;left:6px;background:var(--red);color:#fff;font-weight:800;font-size:11px;border-radius:99px;padding:2px 8px}
.actionbox{margin-top:14px}
.actionbox p{line-height:1.6;font-size:15px}
.btnrow{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
.chatbox{display:flex;flex-direction:column;height:560px}
@media(max-width:900px){.chatbox{height:460px}}
.chathead{display:flex;align-items:center;gap:8px;padding-bottom:11px;border-bottom:1px solid rgba(255,255,255,.1)}
.chathead b{font-size:16px}.chathead span{font-size:12px;color:var(--mut)}
#chat{flex:1;overflow-y:auto;padding:14px 2px;display:flex;flex-direction:column;gap:11px;scroll-behavior:smooth}
.msg{display:flex;gap:9px;animation:msgIn .3s;max-width:92%}
@keyframes msgIn{from{opacity:0;transform:translateY(9px)}}
.msg .ava{font-size:24px;width:40px;height:40px;flex:none;border-radius:13px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);display:flex;align-items:center;justify-content:center}
.msg .bubble{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.09);border-radius:4px 15px 15px 15px;padding:8px 12px;font-size:14.5px;line-height:1.5;word-break:break-word}
.msg .who{font-size:11.5px;color:var(--gold2);font-weight:700;margin-bottom:2px}
.msg.me{align-self:flex-end;flex-direction:row-reverse}
.msg.me .bubble{background:linear-gradient(150deg,rgba(245,196,81,.32),rgba(230,57,70,.2));border-color:var(--line);border-radius:15px 4px 15px 15px}
.typing{display:flex;gap:4px;padding:12px 14px}.typing i{width:7px;height:7px;border-radius:50%;background:var(--gold);animation:tp 1s infinite}.typing i:nth-child(2){animation-delay:.15s}.typing i:nth-child(3){animation-delay:.3s}
@keyframes tp{50%{transform:translateY(-5px);opacity:.4}}
.chatinput{display:flex;gap:9px;padding-top:11px;border-top:1px solid rgba(255,255,255,.1)}
.chatinput input{flex:1;margin:0}
.logbox{margin-top:14px;font-size:13px;line-height:1.7;color:var(--mut);max-height:170px;overflow-y:auto}
.tallyrow{display:flex;align-items:center;gap:10px;margin:7px 0;font-size:14px}
.tallybar{flex:1;height:13px;border-radius:99px;background:rgba(255,255,255,.09);overflow:hidden}
.tallybar i{display:block;height:100%;background:linear-gradient(90deg,var(--gold),var(--red));border-radius:99px;transition:width .8s}
/* overlay */
.overlay{position:fixed;inset:0;z-index:50;background:rgba(4,2,12,.88);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:18px}
.flipwrap{perspective:1200px;width:min(340px,90vw)}
.flipcard{position:relative;width:100%;height:460px;transform-style:preserve-3d;transition:transform 1s cubic-bezier(.2,.8,.25,1)}
.flipcard.flipped{transform:rotateY(180deg)}
.face{position:absolute;inset:0;backface-visibility:hidden;border-radius:26px;border:2px solid var(--gold);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:26px;text-align:center;background:radial-gradient(400px 300px at 50% 0%,rgba(230,57,70,.35),transparent),linear-gradient(170deg,#241445,#0d0820);box-shadow:0 0 60px rgba(245,196,81,.35)}
.face.back{transform:rotateY(180deg)}
.face .bigic{font-size:92px;filter:drop-shadow(0 0 24px rgba(245,196,81,.6))}
.face h3{font-size:32px;color:var(--gold2);margin:12px 0 8px}
.face p{color:var(--mut);line-height:1.65;font-size:14.5px}
.slash{position:fixed;inset:0;z-index:60;pointer-events:none;display:flex;align-items:center;justify-content:center}
.slash .banner{background:linear-gradient(90deg,transparent,rgba(120,5,20,.92) 18%,rgba(120,5,20,.92) 82%,transparent);padding:26px 60px;text-align:center;animation:slashIn .45s;width:100%}
@keyframes slashIn{from{transform:translateX(-60%) skewX(-12deg);opacity:0}}
.slash h3{font-size:clamp(24px,6vw,40px);color:#fff}
.slash p{color:#ffd9dc;margin-top:5px}
.toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);z-index:70;background:#1d1438;border:1px solid var(--line);color:var(--txt);padding:13px 20px;border-radius:14px;font-size:14.5px;box-shadow:0 14px 40px rgba(0,0,0,.6);max-width:92vw;text-align:center}
.winbox{text-align:center;max-width:520px}
.winbox .bigic{font-size:84px}.winbox h3{font-size:34px;color:var(--gold2);margin:10px 0}
footer{text-align:center;color:var(--mut);font-size:12.5px;margin-top:34px;line-height:1.7}
</style></head><body>
<div class="sky"></div><div class="moon"></div><div class="fog"></div>
<div class="wrap">
<!-- HOME -->
<section id="home">
  <div class="logo"><img class="gameicon" src="/icon.webp" alt="Icon Ma Sói VIP"><h1>MA SÓI VIP</h1>
  <p>1 mình bạn đấu <b>15 AI</b> biết chat, nói dối và đổ tội như người thật</p>
  <span class="vipbadge">✦ AHKAKA ARENA ✦ GEMINI AI ✦</span></div>
  <div class="grid2">
    <div class="panel">
      <h2>⚔️ Vào trận</h2>
      <label>Tên hiển thị</label>
      <input type="text" id="pname" maxlength="20" value="Mặc">
      <label>Chọn avatar VIP</label>
      <div class="avatars" id="avatars"></div>
      <label>Chế độ</label>
      <div class="modes">
        <div class="mode" data-mode="normal"><b>🌾 Thường</b><span>AI hiền hơn, hợp làm quen luật chơi. Thưởng +100 xu.</span></div>
        <div class="mode sel" data-mode="vip"><b>👑 VIP Rank</b><span>AI sắc bén, sói biết diễn sâu, phiếu vote tính toán kỹ. Thưởng +300 xu.</span></div>
      </div>
      <button class="btn big" id="playBtn">🌕 GHÉP TRẬN NGAY</button>
      <p class="small" style="margin-top:12px" id="profileLine"></p>
      <p class="small" style="margin-top:6px">16 người/ván: 4 Sói (có Sói Chúa) · Tiên Tri · Phù Thủy · Bảo Vệ · Thợ Săn · Thần Tình Yêu · Kẻ Ngốc · Già Làng · 5 Dân Làng.</p>
    </div>
    <div class="panel">
      <h2>✨ AI chat bằng Gemini</h2>
      <div class="dsstatus" id="dsStatus">Đang kiểm tra kết nối…</div>
      <label>API key Gemini của bạn (nếu server chưa gắn)</label>
      <input type="password" id="dsKey" placeholder="AIza…" autocomplete="off">
      <div class="btnrow" style="margin-top:2px">
        <button class="btn small" id="dsSave">💾 Lưu key</button>
        <button class="btn small ghost" id="dsTest">🔌 Test kết nối</button>
      </div>
      <p class="small" style="margin-top:12px">Chưa có key? Lấy miễn phí tại <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener" style="color:var(--gold2)">Google AI Studio</a> bằng tài khoản Google, không cần thẻ. Key chỉ lưu trong trình duyệt của bạn và gửi tới server này khi AI chat để gọi Gemini — server không lưu key. Chưa có key vẫn chơi được: AI dùng bộ não dự phòng, kém "người" hơn một chút.</p>
      <h2 style="margin-top:20px">📜 Luật nhanh</h2>
      <p class="small">🌙 Đêm: sói cắn người, các vai đặc biệt hành động bí mật.<br>
      ☀️ Ngày: cả làng chat thảo luận, bạn gõ tin nhắn để buộc tội / bênh vực — AI sẽ phản ứng thật theo lời bạn.<br>
      🪢 Bỏ phiếu: ai nhiều phiếu nhất bị treo cổ. Dân thắng khi diệt hết sói, sói thắng khi số sói ≥ số còn lại, Kẻ Ngốc thắng nếu bị treo cổ, cặp tình nhân thắng nếu sống sót cuối cùng.</p>
    </div>
  </div>
  <div class="panel" style="margin-top:16px"><h2>🃏 Các vai trong ván</h2><div class="roles" id="roleGallery"></div></div>
  <footer>Ahaka Ma Sói VIP · Chạy trên Render · AI chat: Gemini<br>Render Free ngủ sau ~15 phút không ai vào — lần mở đầu có thể chờ ~30 giây để server thức dậy.</footer>
</section>
<!-- MATCHING -->
<section id="matching" class="hidden">
  <div class="logo"><h1 style="font-size:clamp(30px,6vw,46px)">ĐANG GHÉP TRẬN</h1><p id="matchStatus">Đang tìm người chơi trong khu vực VIP…</p></div>
  <div class="panel">
    <div class="radar"><div class="sweep"></div><div class="core"><img src="/icon.webp" alt="Ma Sói VIP"></div></div>
    <div style="text-align:center;font-weight:800" id="matchCount">0/16 người chơi</div>
    <div class="slots" id="slots"></div>
  </div>
</section>
<!-- GAME -->
<section id="game" class="hidden">
  <div class="topbar">
    <span class="phasepill night" id="phasePill">🌙 Đêm 1</span>
    <span class="timer" id="timer"></span>
    <button class="btn small ghost" id="soundBtn">🔊 Âm thanh</button>
    <button class="btn small ghost" id="quitBtn">🚪 Rời ván</button>
    <div class="mycard" id="myCard"></div>
  </div>
  <div class="gamegrid">
    <div>
      <div class="panel"><h2 style="margin-bottom:12px">🏘️ Ngôi làng <span class="small" id="aliveCount"></span></h2>
        <div class="pgrid" id="pgrid"></div>
        <div class="actionbox" id="actionBox"></div>
      </div>
      <div class="panel logbox" id="logBox"></div>
    </div>
    <div class="panel chatbox">
      <div class="chathead"><b>💬 Kênh làng</b><span id="chatSource"></span></div>
      <div id="chat"></div>
      <div class="chatinput">
        <input type="text" id="chatText" maxlength="300" placeholder="Nhắn gì đó… buộc tội ai thì gọi tên họ nhé">
        <button class="btn small" id="sendBtn">Gửi</button>
      </div>
    </div>
  </div>
</section>
</div>
<div id="overlayRoot"></div>
<script>
const $=s=>document.querySelector(s);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let S=null, selected=[], pickMode=null, pickMax=1, busy=false, renderedChat=new Set(), timerInt=null, soundOn=true, discussed=false;
let myAvatar="icon", myMode="vip";
const AVATARS=["icon","🐺","🦊","🐉","👑","🥷","🦉","🐯","🦄","👻","🔥"];
function avaHTML(a){return a==="icon"?'<img src="/icon.webp" alt="icon">':esc(a)}
const ROLE_INFO=[["👑🐺","Sói Chúa","Đầu đàn, phiếu cắn tính đôi"],["🐺","Ma Sói","Cắn người mỗi đêm"],["🔮","Tiên Tri","Soi thân phận"],["🧪","Phù Thủy","1 cứu + 1 độc"],["🛡️","Bảo Vệ","Chặn sói cắn"],["🏹","Thợ Săn","Chết kéo theo 1 người"],["💘","Thần Tình Yêu","Ghép đôi tình nhân"],["🃏","Kẻ Ngốc","Bị treo cổ là thắng"],["🧙","Già Làng","Thoát sói cắn 1 lần"],["🌾","Dân Làng","Phân tích & vote"]];
for(let i=0;i<70;i++){const st=document.createElement("div");st.className="star";const z=Math.random()*2.2+.6;st.style.cssText=`left:${Math.random()*100}vw;top:${Math.random()*70}vh;width:${z}px;height:${z}px;opacity:${.35+Math.random()*.65};animation-delay:${Math.random()*3}s`;document.body.appendChild(st)}
$("#avatars").innerHTML=AVATARS.map(a=>`<button class="av${a===myAvatar?" sel":""}" data-av="${a}" title="${a==="icon"?"Icon VIP của game":""}">${avaHTML(a)}</button>`).join("");
document.querySelectorAll(".av").forEach(b=>b.onclick=()=>{myAvatar=b.dataset.av;document.querySelectorAll(".av").forEach(x=>x.classList.toggle("sel",x===b));beep(700,.06)});
document.querySelectorAll(".mode").forEach(m=>m.onclick=()=>{myMode=m.dataset.mode;document.querySelectorAll(".mode").forEach(x=>x.classList.toggle("sel",x===m))});
$("#roleGallery").innerHTML=ROLE_INFO.map(r=>`<div class="rolecard"><div class="ic">${r[0]}</div><b>${r[1]}</b><span>${r[2]}</span></div>`).join("");
function profile(){try{return JSON.parse(localStorage.getItem("ahaka_wolf_profile")||"{}")}catch(e){return{}}}
function saveProfile(p){localStorage.setItem("ahaka_wolf_profile",JSON.stringify(p));renderProfile()}
function renderProfile(){const p=profile();$("#profileLine").textContent=`🏆 Thắng ${p.wins||0}/${p.games||0} ván · 🪙 ${p.coins||0} xu VIP`}
renderProfile();
function dsKey(){return localStorage.getItem("ahaka_gemini_key")||""}
$("#dsKey").value=dsKey();
async function api(path,body){
  const r=await fetch(path,{method:body?"POST":"GET",headers:{"Content-Type":"application/json","X-Gemini-Key":dsKey()},
    body:body?JSON.stringify(body):undefined});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(d.error||("Lỗi "+r.status));
  return d;
}
async function checkDS(){
  try{const h=await api("/api/health");
    $("#dsStatus").innerHTML=h.gemini_env?`✅ Server đã gắn sẵn Gemini (<b>${esc(h.model)}</b>) — AI chat thật 100%.`
      :(dsKey()?`🔑 Đang dùng API key bạn đã lưu trong trình duyệt (model ${esc(h.model)}). Bấm Test để kiểm tra.`
               :`⚠️ Server chưa gắn Gemini key. Dán key của bạn vào ô dưới để AI chat như thật, hoặc chơi tạm bằng bộ não dự phòng.`);
  }catch(e){$("#dsStatus").textContent="Không kiểm tra được server."}
}
checkDS();
$("#dsSave").onclick=()=>{const k=$("#dsKey").value.trim();if(k)localStorage.setItem("ahaka_gemini_key",k);else localStorage.removeItem("ahaka_gemini_key");toast(k?"Đã lưu key trong trình duyệt 🔑":"Đã xóa key.");checkDS()};
$("#dsTest").onclick=async()=>{const k=$("#dsKey").value.trim();if(k)localStorage.setItem("ahaka_gemini_key",k);
  $("#dsTest").disabled=true;$("#dsTest").textContent="Đang test…";
  try{const d=await api("/api/gemini/test",{});toast(d.ok?`✅ Gemini OK (${d.model}) — AI sẽ chat thật!`:"❌ "+d.error)}
  catch(e){toast("❌ "+e.message)}
  $("#dsTest").disabled=false;$("#dsTest").textContent="🔌 Test kết nối";checkDS()};
function toast(t){const el=document.createElement("div");el.className="toast";el.textContent=t;document.body.appendChild(el);setTimeout(()=>el.remove(),3800)}
let AC=null;
function beep(f,dur=.15,type="sine",vol=.12){if(!soundOn)return;try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();
  const o=AC.createOscillator(),g=AC.createGain();o.type=type;o.frequency.value=f;g.gain.setValueAtTime(vol,AC.currentTime);
  g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+dur);o.connect(g).connect(AC.destination);o.start();o.stop(AC.currentTime+dur)}catch(e){}}
function howl(){if(!soundOn)return;try{AC=AC||new(window.AudioContext||window.webkitAudioContext)();
  const o=AC.createOscillator(),g=AC.createGain();o.type="sine";
  o.frequency.setValueAtTime(320,AC.currentTime);o.frequency.linearRampToValueAtTime(720,AC.currentTime+.7);
  o.frequency.linearRampToValueAtTime(430,AC.currentTime+1.5);g.gain.setValueAtTime(.0001,AC.currentTime);
  g.gain.exponentialRampToValueAtTime(.14,AC.currentTime+.35);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+1.6);
  o.connect(g).connect(AC.destination);o.start();o.stop(AC.currentTime+1.65)}catch(e){}}
$("#soundBtn").onclick=()=>{soundOn=!soundOn;$("#soundBtn").textContent=soundOn?"🔊 Âm thanh":"🔇 Tắt tiếng"};
$("#quitBtn").onclick=()=>location.reload();
/* ---------- ghép trận ---------- */
$("#playBtn").onclick=startMatch;
async function startMatch(){
  const btn=$("#playBtn");btn.disabled=true;btn.textContent="⏳ Đang kết nối server…";
  try{
    const d=await api("/api/match",{name:$("#pname").value.trim()||"Mặc",avatar:myAvatar,mode:myMode});
    S=d.state;
    $("#home").classList.add("hidden");$("#matching").classList.remove("hidden");
    const slots=$("#slots");slots.innerHTML=Array.from({length:16},(_,i)=>`<div class="slot" id="slot${i}">⏳ Đang chờ…</div>`).join("");
    const order=[S.players[0],...S.players.slice(1).sort(()=>Math.random()-.5)];
    const statuses=["Đang tìm người chơi trong khu vực VIP…","Đã kết nối máy chủ Singapore 🇸🇬","Đang cân bằng trình độ (rank)…","Sói đang trà trộn vào làng… 🐺"];
    for(let i=0;i<order.length;i++){
      const p=order[i];await sleep(i===0?500:260+Math.random()*430);
      const el=$("#slot"+i);el.className="slot filled";
      el.innerHTML=`<div class="ava">${avaHTML(p.avatar)}</div><div><b>${esc(p.name)}${p.is_you?" (bạn)":""} ${p.vip?"👑":""}</b><span>${esc(p.rank)} · Lv.${p.level} · ping ${p.ping}ms</span></div>`;
      $("#matchCount").textContent=`${i+1}/16 người chơi`;
      $("#matchStatus").textContent=statuses[Math.min(statuses.length-1,Math.floor(i/5))];
      beep(520+i*28,.07,"sine",.06);
    }
    $("#matchStatus").textContent="✅ ĐÃ GHÉP ĐỦ 16 NGƯỜI — CHIA VAI!";
    howl();await sleep(1100);
    showRoleReveal();
  }catch(e){toast("❌ "+e.message+" (Render Free lần đầu có thể cần ~30s thức dậy, thử lại nhé)")}
  btn.disabled=false;btn.textContent="🌕 GHÉP TRẬN NGAY";
}
function showRoleReveal(){
  const y=S.you;
  $("#overlayRoot").innerHTML=`<div class="overlay"><div>
    <div class="flipwrap"><div class="flipcard" id="flipCard">
      <div class="face"><img class="cardicon" src="/icon.webp" alt="Ma Sói VIP"><h3>MA SÓI VIP</h3><p>Vai của bạn đã được chia.<br>Giữ bí mật tuyệt đối nhé…</p></div>
      <div class="face back"><div class="bigic">${esc(y.role_icon)}</div><h3>${esc(y.role_name)}</h3>
      <p>${esc(y.role_desc)}</p>${y.lover?`<p style="margin-top:8px">💘 Người yêu: <b>${esc(y.lover)}</b></p>`:""}
      <p style="margin-top:10px;color:var(--gold2);font-weight:700">${y.team==="wolf"?"🐺 Phe Sói — đồng đội đã hiện trên bàn làng":y.team==="jester"?"🃏 Phe riêng — bị treo cổ là thắng":"🌾 Phe Dân Làng"}</p></div>
    </div></div>
    <div style="text-align:center;margin-top:20px"><button class="btn big" id="flipBtn" style="width:min(340px,90vw)">🃏 LẬT BÀI XEM VAI</button></div>
  </div></div>`;
  let flipped=false;
  $("#flipBtn").onclick=async()=>{
    if(!flipped){flipped=true;$("#flipCard").classList.add("flipped");beep(880,.25,"triangle",.14);
      $("#flipBtn").textContent="🌙 VÀO ĐÊM ĐẦU TIÊN";return}
    $("#overlayRoot").innerHTML="";$("#matching").classList.add("hidden");$("#game").classList.remove("hidden");
    renderedChat=new Set();$("#chat").innerHTML="";
    localMsg("🌕 Quản trò","Đêm đầu tiên buông xuống. Cả làng nhắm mắt… Sói ơi, dậy đi!");
    renderAll();renderNight();
  };
}
/* ---------- render chung ---------- */
function renderAll(){
  const y=S.you, aliveN=S.players.filter(p=>p.alive).length;
  const pill=$("#phasePill");
  pill.textContent=S.phase==="night"?`🌙 Đêm ${S.day}`:S.phase==="day"?`☀️ Ngày ${S.day} — Thảo luận`:S.phase==="hunter"?"🏹 Thợ Săn bắn trả":"🏁 Kết thúc";
  pill.className="phasepill "+(S.phase==="day"?"day":"night");
  $("#aliveCount").textContent=`· còn ${aliveN}/16 người sống`;
  $("#myCard").innerHTML=`<span style="font-size:26px">${esc(y.role_icon)}</span><div><b>${esc(y.role_name)}</b>
    <div class="small">${y.alive?"💚 Đang sống":"💀 Đã chết — xem tiếp"}${y.lover?" · 💘 "+esc(y.lover):""}${y.potions?` · 🧪 cứu:${y.potions.save?"1":"0"} độc:${y.potions.poison?"1":"0"}`:""}</div></div>`;
  renderPlayers();
  $("#logBox").innerHTML="<b style='color:var(--gold2)'>📜 Nhật ký làng</b><br>"+S.log.map(l=>esc(l.text)).join("<br>");
  $("#logBox").scrollTop=1e6;
}
function renderPlayers(tally){
  $("#pgrid").innerHTML=S.players.map(p=>`
    <div class="pcard${p.is_you?" you":""}${p.alive?"":" dead"}" data-id="${p.id}">
      ${tally&&tally[p.id]?`<span class="votecount">🗳️ ${tally[p.id]}</span>`:""}
      <div class="ava">${avaHTML(p.avatar)}</div><b>${esc(p.name)}${p.is_you?" ⭐":""}</b>
      <span>${p.role_name?esc(p.role_icon+" "+p.role_name):esc(p.rank)+" · Lv."+p.level}</span>
    </div>`).join("");
  document.querySelectorAll(".pcard").forEach(c=>c.onclick=()=>pickPlayer(c.dataset.id));
  refreshPicks();
}
function canPick(p){
  if(!pickMode||!p.alive)return false;
  if(pickMode==="cupid"||pickMode==="guard")return true;
  return !p.is_you;
}
function refreshPicks(){
  document.querySelectorAll(".pcard").forEach(c=>{
    const p=S.players.find(x=>x.id===c.dataset.id);
    c.classList.toggle("pickable",canPick(p));
    c.classList.toggle("picked",selected.includes(p.id));
  });
}
function pickPlayer(id){
  const p=S.players.find(x=>x.id===id);
  if(!canPick(p))return;
  if(selected.includes(id))selected=selected.filter(x=>x!==id);
  else{if(selected.length>=pickMax)selected.shift();selected.push(id)}
  beep(640,.06);refreshPicks();
  const names=selected.map(x=>S.players.find(p=>p.id===x).name).join(", ");
  const lbl=$("#pickLabel");if(lbl)lbl.textContent=names?("Đã chọn: "+names):"Chưa chọn ai — bấm vào thẻ người chơi";
  const cf=$("#confirmBtn");if(cf)cf.disabled=selected.length<pickMax&&pickMode!=="witchpoison";
}
function startTimer(sec,onEnd){
  clearInterval(timerInt);let left=sec;
  const el=$("#timer");el.textContent="⏱️ "+left+"s";
  timerInt=setInterval(()=>{left--;el.textContent=left>0?"⏱️ "+left+"s":"⏱️ Hết giờ";
    if(left===10)beep(980,.15,"square",.07);
    if(left<=0){clearInterval(timerInt);if(onEnd)onEnd()}},1000);
}
function stopTimer(){clearInterval(timerInt);$("#timer").textContent=""}
function actionHTML(html){$("#actionBox").innerHTML=html}
/* ---------- đêm ---------- */
function renderNight(){
  selected=[];discussed=false;renderAll();
  const y=S.you;
  if(!y.alive){pickMode=null;
    actionHTML(`<p>💀 Bạn đã chết, linh hồn bay trên làng xem đêm ${S.day} diễn ra…</p>
      <div class="btnrow"><button class="btn" id="confirmBtn">👻 Xem đêm diễn ra</button></div>`);
    $("#confirmBtn").onclick=()=>submitNight({});
    startTimer(90,()=>{if(!busy)submitNight({})});return;
  }
  const conf={
    alpha:["🐺 Sói Chúa thức dậy! Chọn nạn nhân đêm nay (phiếu của bạn tính đôi). Đồng đội sói đã đánh dấu trên bàn.",1,"CẮN NGƯỜI NÀY"],
    wolf:["🐺 Bầy sói thức dậy! Chọn nạn nhân đêm nay. Đồng đội sói đã đánh dấu trên bàn.",1,"CẮN NGƯỜI NÀY"],
    seer:["🔮 Tiên Tri thức dậy! Chọn một người để soi thân phận thật.",1,"SOI NGƯỜI NÀY"],
    guard:["🛡️ Bảo Vệ thức dậy! Chọn một người để che chở đêm nay (không trùng đêm trước).",1,"BẢO VỆ NGƯỜI NÀY"],
    cupid:S.day===1?["💘 Thần Tình Yêu thức dậy! Chọn HAI người ghép thành cặp tình nhân.",2,"GHÉP ĐÔI 💘"]:null,
    witch:["🧪 Phù Thủy thức dậy! Mở mắt xem đêm nay sói cắn ai, rồi quyết định dùng bình cứu / bình độc.",0,"MỞ MẮT XEM NẠN NHÂN"],
  }[y.role];
  if(!conf){pickMode=null;
    actionHTML(`<p>🌙 Bạn là <b>${esc(y.role_name)}</b>. Đêm nay không có hành động — ngủ ngon, nhưng tai vẫn nghe tiếng sói tru xa xa…</p>
      <div class="btnrow"><button class="btn" id="confirmBtn">😴 Ngủ tới sáng</button></div>`);
    $("#confirmBtn").onclick=()=>submitNight({});
  }else{
    pickMode=y.role==="cupid"?"cupid":y.role==="guard"?"guard":"night";pickMax=conf[1];
    actionHTML(`<p>${conf[0]}</p><p class="small" id="pickLabel" style="margin-top:8px">${pickMax?"Chưa chọn ai — bấm vào thẻ người chơi":""}</p>
      <div class="btnrow"><button class="btn red" id="confirmBtn" ${pickMax?"disabled":""}>${conf[2]}</button></div>`);
    $("#confirmBtn").onclick=()=>submitNight({});
    refreshPicks();
  }
  howl();
  startTimer(90,()=>{if(!busy){toast("⏱️ Hết giờ đêm — tự động qua đêm.");submitNight({})}});
}
async function submitNight(extra){
  if(busy)return;busy=true;stopTimer();pickMode=null;refreshPicks();
  actionHTML(`<p>🌙 Đêm đang diễn ra… tiếng tru vang khắp làng.</p>`);
  try{
    const body={target:selected[0]||null,lovers:selected,...extra};
    const d=await api(`/api/game/${S.game_id}/night`,body);
    S=d.state;
    if(d.need_witch){busy=false;renderWitch(d);return}
    busy=false;
    await showDeaths(d.deaths);
    const ev=[...(d.events||[])];if(d.seer_result)ev.push(d.seer_result.text);
    renderResult("☀️ Bình minh ngày "+S.day,ev,d.deaths,null,null,()=>{
      if(S.phase==="ended")renderEnded();
      else if(S.phase==="hunter")renderHunter();
      else renderDay(true);
    });
  }catch(e){busy=false;toast("❌ "+e.message);renderNight()}
}
let witchSave=false;
function renderWitch(d){
  renderAll();selected=[];witchSave=false;pickMode="witchpoison";pickMax=1;
  const pot=S.you.potions||{save:false,poison:false};
  actionHTML(`<p>🧪 Sói đêm nay cắn <b>${esc(d.victim_name||"không ai")}</b>${d.victim_protected?" — nhưng Bảo Vệ đã chặn sẵn, người này không chết.":"!"}</p>
    <p class="small" style="margin-top:6px">Bình cứu: ${pot.save?"còn 1":"đã hết"} · Bình độc: ${pot.poison?"còn 1 (bấm chọn người muốn đầu độc, không bắt buộc)":"đã hết"}</p>
    <p class="small" id="pickLabel" style="margin-top:6px">Chưa chọn ai để đầu độc</p>
    <div class="btnrow">
      ${pot.save&&d.victim_name&&!d.victim_protected?`<button class="btn ghost" id="saveBtn">💚 Dùng bình cứu ${esc(d.victim_name)}</button>`:""}
      <button class="btn" id="confirmBtn">🌅 Xong, trời sáng</button>
    </div>`);
  const sb=$("#saveBtn");
  if(sb)sb.onclick=()=>{witchSave=!witchSave;sb.textContent=witchSave?"✅ Sẽ cứu — bấm để hủy":"💚 Dùng bình cứu "+d.victim_name;beep(760,.08)};
  $("#confirmBtn").onclick=()=>submitNight({witch_done:true,save:witchSave,poison:selected[0]||null});
  refreshPicks();startTimer(90,()=>{if(!busy)submitNight({witch_done:true,save:false,poison:null})});
}
/* ---------- ngày / chat ---------- */
function renderDay(autoDiscuss){
  selected=[];pickMode=null;renderAll();
  const y=S.you;
  actionHTML(`<p>☀️ <b>Ngày ${S.day}.</b> Cả làng thảo luận. ${y.alive?"Gõ tin nhắn để buộc tội, bênh vực, hoặc giả vờ — 15 AI sẽ phản ứng theo lời bạn.":"Bạn đã chết, chỉ xem được thôi."}</p>
    <div class="btnrow">
      <button class="btn ghost" id="moreChatBtn">💬 Để làng nói tiếp</button>
      <button class="btn red" id="voteBtn">${y.alive?"🪢 BỎ PHIẾU TREO CỔ":"👻 Xem kết quả bỏ phiếu"}</button>
    </div>`);
  $("#moreChatBtn").onclick=()=>discuss("");
  $("#voteBtn").onclick=renderVote;
  startTimer(180,()=>toast("⏱️ Thảo luận lâu rồi — cân nhắc bỏ phiếu treo cổ nhé!"));
  if(autoDiscuss&&!discussed){discussed=true;setTimeout(()=>discuss(""),600)}
}
function localMsg(name,text){
  const el=document.createElement("div");el.className="msg";
  el.innerHTML=`<div class="ava"><img class="avaimg" src="/icon.webp" alt=""></div><div class="bubble"><div class="who">${esc(name)}</div>${esc(text)}</div>`;
  $("#chat").appendChild(el);$("#chat").scrollTop=1e6;
}
function chatEl(m){
  const el=document.createElement("div");el.className="msg"+(m.pid==="you"?" me":"");
  el.innerHTML=`<div class="ava">${avaHTML(m.avatar)}</div><div class="bubble"><div class="who">${esc(m.name)}${m.pid==="you"?" (bạn)":""}</div>${esc(m.text)}</div>`;
  return el;
}
async function discuss(message){
  if(busy||S.phase!=="day")return;busy=true;
  let tempEl=null;
  if(message){tempEl=chatEl({pid:"you",name:S.you.name,avatar:S.players[0].avatar,text:message});
    $("#chat").appendChild(tempEl);$("#chat").scrollTop=1e6}
  try{
    const d=await api(`/api/game/${S.game_id}/discuss`,{message});
    S=d.state;
    $("#chatSource").textContent=d.source==="gemini"?"· ✨ Gemini đang điều khiển AI":"· AI dự phòng (gắn key Gemini để chat thật hơn)";
    const fresh=S.chat.filter(m=>!renderedChat.has(m.id));
    for(const m of fresh){
      renderedChat.add(m.id);
      if(m.pid==="you"){if(tempEl)tempEl.replaceWith(chatEl(m));continue}
      const tp=document.createElement("div");tp.className="msg";
      tp.innerHTML=`<div class="ava">${avaHTML(m.avatar)}</div><div class="bubble"><div class="who">${esc(m.name)} đang gõ…</div><div class="typing"><i></i><i></i><i></i></div></div>`;
      $("#chat").appendChild(tp);$("#chat").scrollTop=1e6;
      await sleep(650+Math.random()*950);
      tp.replaceWith(chatEl(m));$("#chat").scrollTop=1e6;beep(500+Math.random()*300,.05,"sine",.035);
    }
    renderAll();
  }catch(e){toast("❌ "+e.message)}
  busy=false;
}
$("#sendBtn").onclick=sendChat;
$("#chatText").addEventListener("keydown",e=>{if(e.key==="Enter")sendChat()});
function sendChat(){
  const t=$("#chatText").value.trim();if(!t)return;
  if(!S||S.phase!=="day"){toast("🌙 Ban đêm cả làng phải im lặng…");return}
  if(!S.you.alive){toast("💀 Người chết không chat được với làng.");return}
  $("#chatText").value="";discuss(t);
}
/* ---------- vote / hunter / kết quả ---------- */
function renderVote(){
  stopTimer();selected=[];
  if(!S.you.alive){submitVote(null);return}
  pickMode="vote";pickMax=1;renderAll();refreshPicks();
  actionHTML(`<p>🪢 <b>Phiên treo cổ ngày ${S.day}.</b> Chọn người bạn nghi là sói nhất. 15 AI cũng bỏ phiếu cùng lúc — cẩn thận Kẻ Ngốc đấy!</p>
    <p class="small" id="pickLabel" style="margin-top:8px">Chưa chọn ai — bấm vào thẻ người chơi</p>
    <div class="btnrow"><button class="btn red" id="confirmBtn" disabled>🗳️ BỎ PHIẾU</button>
    <button class="btn ghost" id="backBtn">↩️ Quay lại thảo luận</button></div>`);
  $("#confirmBtn").onclick=()=>submitVote(selected[0]);
  $("#backBtn").onclick=()=>renderDay(false);
  refreshPicks();
}
async function submitVote(target){
  if(busy)return;busy=true;pickMode=null;
  actionHTML(`<p>🗳️ Đang kiểm phiếu… cả làng nín thở.</p>`);
  try{
    const d=await api(`/api/game/${S.game_id}/vote`,{target});
    S=d.state;busy=false;
    await showDeaths(d.deaths);
    renderResult("🗳️ Kết quả bỏ phiếu",d.events,d.deaths,d.tally,d.ballots,()=>{
      if(S.phase==="ended")renderEnded();
      else if(S.phase==="hunter")renderHunter();
      else renderNight();
    });
  }catch(e){busy=false;toast("❌ "+e.message);renderDay(false)}
}
function renderHunter(){
  selected=[];pickMode="hunter";pickMax=1;renderAll();refreshPicks();stopTimer();
  actionHTML(`<p>🏹 Bạn là Thợ Săn vừa ngã xuống! Phát bắn cuối cùng — chọn một người kéo theo.</p>
    <p class="small" id="pickLabel" style="margin-top:8px">Chưa chọn ai — bấm vào thẻ người chơi</p>
    <div class="btnrow"><button class="btn red" id="confirmBtn" disabled>🏹 BẮN!</button>
    <button class="btn ghost" id="skipBtn">Không bắn ai</button></div>`);
  const shoot=async(target)=>{
    if(busy)return;busy=true;pickMode=null;
    try{const d=await api(`/api/game/${S.game_id}/hunter`,{target});S=d.state;busy=false;
      await showDeaths(d.deaths);
      renderResult("🏹 Phát bắn cuối",d.events,d.deaths,null,null,()=>{
        if(S.phase==="ended")renderEnded();
        else if(S.phase==="night")renderNight();
        else renderDay(true);
      });
    }catch(e){busy=false;toast("❌ "+e.message)}
  };
  $("#confirmBtn").onclick=()=>shoot(selected[0]);
  $("#skipBtn").onclick=()=>shoot(null);
  refreshPicks();
}
async function showDeaths(deaths){
  for(const d of (deaths||[])){
    document.body.classList.add("shake");beep(130,.5,"sawtooth",.14);
    const el=document.createElement("div");el.className="slash";
    el.innerHTML=`<div class="banner"><h3>💀 ${esc(d.name)} ĐÃ CHẾT</h3><p>${esc(d.cause)} · Thân phận: ${esc(d.role_icon)} ${esc(d.role_name)}</p></div>`;
    document.body.appendChild(el);await sleep(1900);el.remove();
    document.body.classList.remove("shake");
  }
}
function renderResult(title,events,deaths,tally,ballots,next){
  renderAll();if(tally)renderPlayers(tally);
  let html=`<p><b>${esc(title)}</b></p>`;
  (events||[]).forEach(e=>html+=`<p style="margin-top:7px">${esc(e)}</p>`);
  if(tally){
    const max=Math.max(1,...Object.values(tally));
    html+=`<div style="margin-top:12px">`+Object.entries(tally).sort((a,b)=>b[1]-a[1]).map(([id,c])=>{
      const p=S.players.find(x=>x.id===id);
      return `<div class="tallyrow"><span style="min-width:105px">${esc(p?p.avatar+" "+p.name:id)}</span><div class="tallybar"><i style="width:${c/max*100}%"></i></div><b>${c}</b></div>`}).join("")+`</div>`;
  }
  if(ballots&&ballots.length)
    html+=`<p class="small" style="margin-top:10px">${ballots.map(b=>`${esc(b.voter)}→${esc(b.target)}`).join(" · ")}</p>`;
  html+=`<div class="btnrow"><button class="btn" id="nextBtn">${S.phase==="ended"?"🏁 Xem kết quả ván":"Tiếp tục ▶️"}</button></div>`;
  actionHTML(html);
  $("#nextBtn").onclick=next;
}
let rewarded=false;
function renderEnded(){
  stopTimer();pickMode=null;renderAll();
  const y=S.you;
  const won=(S.winner==="village"&&y.team==="village")||(S.winner==="wolf"&&y.team==="wolf")||
            (S.winner==="jester"&&y.role==="jester")||(S.winner==="lovers"&&!!y.lover);
  if(!rewarded){rewarded=true;const p=profile();p.games=(p.games||0)+1;
    if(won){p.wins=(p.wins||0)+1;p.coins=(p.coins||0)+(S.mode==="vip"?300:100)}
    saveProfile(p)}
  const icon=S.winner==="wolf"?"🐺":S.winner==="jester"?"🃏":S.winner==="lovers"?"💘":"🌾";
  $("#overlayRoot").innerHTML=`<div class="overlay"><div class="panel winbox">
    <div class="bigic">${icon}</div><h3>${won?"🏆 BẠN THẮNG!":"💀 BẠN THUA"}</h3>
    <p style="line-height:1.65">${esc(S.win_text)}</p>
    <p class="small" style="margin-top:8px">Bạn là ${esc(y.role_icon)} ${esc(y.role_name)} · ${S.day} ngày · ${won?("+"+(S.mode==="vip"?300:100)+" xu VIP 🪙"):"Không sao, ván sau phục thù!"}</p>
    <div class="btnrow" style="justify-content:center">
      <button class="btn" onclick="location.reload()">🌕 CHƠI VÁN MỚI</button>
      <button class="btn ghost" id="seeBoardBtn">Xem bàn làng</button>
    </div></div></div>`;
  $("#seeBoardBtn").onclick=()=>{$("#overlayRoot").innerHTML="";
    actionHTML(`<p>${esc(S.win_text)}</p><div class="btnrow"><button class="btn" onclick="location.reload()">🌕 Chơi ván mới</button></div>`)};
  if(won){[660,880,1100,1320].forEach((f,i)=>setTimeout(()=>beep(f,.3,"triangle",.13),i*160))}else howl();
}
</script>
</body></html>"""

if __name__ == "__main__":
    main()
