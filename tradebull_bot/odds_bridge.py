"""
External odds consensus bridge.

Sources (in order):
  1) The Odds API  — set THE_ODDS_API_KEY in .env (free tier OK)
  2) Optional: cached last good consensus per fuzzy match

Maps bookmaker H2H odds → implied probabilities (de-vigged) → p_yes for
Polymarket titles that look like sports matchups / "Will X win" questions.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import config


def _implied_from_decimal(odds: float) -> float:
    if odds <= 1.0:
        return 0.0
    return 1.0 / odds


def _devig_two_way(p_a: float, p_b: float) -> Tuple[float, float]:
    s = p_a + p_b
    if s <= 0:
        return 0.5, 0.5
    return p_a / s, p_b / s


def _norm_name(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    # common aliases
    aliases = {
        "usa": "united states",
        "us ": "united states ",
        "uk": "united kingdom",
        "psg": "paris saint germain",
    }
    for a, b in aliases.items():
        s = s.replace(a, b)
    return s


def _token_set(s: str) -> set:
    stop = {"will", "win", "the", "a", "an", "of", "on", "by", "vs", "v", "and", "to", "in"}
    return {t for t in _norm_name(s).split() if t not in stop and len(t) > 1}


def _name_score(a: str, b: str) -> float:
    ta, tb = _token_set(a), _token_set(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    return inter / max(len(ta), len(tb))


class OddsBridge:
    """Pull sportsbook consensus and match to Polymarket titles."""

    def __init__(self):
        self.api_key = getattr(config, "THE_ODDS_API_KEY", "") or ""
        self._cache: List[Dict[str, Any]] = []
        self._cache_ts = 0.0
        self._cache_ttl = float(getattr(config, "ODDS_CACHE_SECONDS", 120) or 120)
        self.enabled = bool(self.api_key)
        if self.enabled:
            print("[Odds] The Odds API key present — consensus bridge ON")
        else:
            print("[Odds] No THE_ODDS_API_KEY — consensus bridge idle (quant still runs)")

    def refresh(self, force: bool = False) -> None:
        if not self.enabled:
            return
        now = time.time()
        if not force and self._cache and (now - self._cache_ts) < self._cache_ttl:
            return
        try:
            # Soccer + basketball + American football cover most liquid Polymarket sports
            sports = [
                "soccer_fifa_world_cup",
                "soccer_uefa_champs_league",
                "soccer_epl",
                "basketball_nba",
                "americanfootball_nfl",
                "mma_mixed_martial_arts",
                "tennis_atp_aus_open_singles",
            ]
            # Also list live sports from API and take top popular
            listed = self._list_sports()
            for s in listed[:12]:
                if s not in sports:
                    sports.append(s)

            events: List[Dict[str, Any]] = []
            for sport in sports[:8]:  # cap free-tier burn
                batch = self._fetch_sport(sport)
                events.extend(batch)
                if len(events) > 80:
                    break
            self._cache = events
            self._cache_ts = now
            print(f"[Odds] Cached {len(events)} book events")
        except Exception as e:
            print(f"[Odds] refresh failed: {e}")

    def _list_sports(self) -> List[str]:
        try:
            r = requests.get(
                "https://api.the-odds-api.com/v4/sports",
                params={"apiKey": self.api_key},
                timeout=12,
            )
            if not r.ok:
                return []
            data = r.json()
            out = []
            for s in data:
                if s.get("active") and not s.get("has_outrights"):
                    out.append(s["key"])
            return out
        except Exception:
            return []

    def _fetch_sport(self, sport_key: str) -> List[Dict[str, Any]]:
        try:
            r = requests.get(
                f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds",
                params={
                    "apiKey": self.api_key,
                    "regions": "us,uk,eu",
                    "markets": "h2h",
                    "oddsFormat": "decimal",
                },
                timeout=15,
            )
            if not r.ok:
                return []
            return r.json() if isinstance(r.json(), list) else []
        except Exception:
            return []

    def consensus_for_title(self, title: str) -> Optional[Dict[str, Any]]:
        """
        Return:
          {
            p_home / p_away or p_yes,
            matched: str,
            books: int,
            edge_hint: float,  # external p - can map to YES
            side_hint: "BUY_YES"|"BUY_NO"|None
          }
        """
        self.refresh()
        if not self._cache:
            return None

        title_n = _norm_name(title)
        # Pattern: "Team A vs Team B" / "Team A vs. Team B"
        m = re.search(
            r"(.+?)\s+vs\.?\s+(.+?)(?:\s*[:\-–].*)?$",
            title,
            re.I,
        )
        team_a = team_b = None
        if m:
            team_a, team_b = m.group(1).strip(), m.group(2).strip()
            # strip trailing market type after colon already handled
            team_b = re.split(r"[:\-–]", team_b)[0].strip()

        # Pattern: "Will X win ..."
        will = re.search(r"will\s+(.+?)\s+win\b", title, re.I)
        subject = will.group(1).strip() if will else None

        best = None
        best_score = 0.0

        for ev in self._cache:
            home = ev.get("home_team") or ""
            away = ev.get("away_team") or ""
            if team_a and team_b:
                s1 = (_name_score(team_a, home) + _name_score(team_b, away)) / 2
                s2 = (_name_score(team_a, away) + _name_score(team_b, home)) / 2
                score = max(s1, s2)
                flipped = s2 > s1
            elif subject:
                score = max(_name_score(subject, home), _name_score(subject, away))
                flipped = False
            else:
                # fuzzy whole title
                score = max(
                    _name_score(title_n, f"{home} {away}"),
                    _name_score(title_n, home),
                    _name_score(title_n, away),
                )
                flipped = False

            if score < 0.45:
                continue

            consensus = self._event_consensus(ev)
            if not consensus:
                continue
            if score > best_score:
                best_score = score
                best = {
                    "event": ev,
                    "score": score,
                    "flipped": flipped,
                    "consensus": consensus,
                    "subject": subject,
                    "team_a": team_a,
                    "team_b": team_b,
                }

        if not best:
            return None

        c = best["consensus"]
        p_home, p_away = c["p_home"], c["p_away"]
        home = best["event"].get("home_team", "")
        away = best["event"].get("away_team", "")

        # Map to Polymarket YES
        p_yes = None
        side_hint = None
        if best.get("subject"):
            # "Will X win" → match X to home or away
            if _name_score(best["subject"], home) >= _name_score(best["subject"], away):
                p_yes = p_home
            else:
                p_yes = p_away
        elif best.get("team_a") and best.get("team_b"):
            # Polymarket often YES = first team or "home" narrative
            if best["flipped"]:
                # title team_a matched away
                p_yes = p_away  # if YES means team_a
                # Actually if flipped, team_a is away → p(team_a)=p_away
                p_yes = p_away
            else:
                p_yes = p_home  # team_a ~ home
            # Prefer mapping YES to clearer "Will X" — for "A vs B: Team to Advance"
            # use higher of the two only as external prior on favorite
        else:
            p_yes = max(p_home, p_away)

        if p_yes is None:
            return None

        return {
            "p_yes_external": float(p_yes),
            "p_home": p_home,
            "p_away": p_away,
            "home": home,
            "away": away,
            "match_score": best_score,
            "books": c["books"],
            "matched": f"{home} vs {away}",
            "source": "the_odds_api",
        }

    def _event_consensus(self, ev: Dict[str, Any]) -> Optional[Dict[str, float]]:
        home = ev.get("home_team")
        away = ev.get("away_team")
        if not home or not away:
            return None
        ph_list, pa_list = [], []
        books = 0
        for bk in ev.get("bookmakers") or []:
            for market in bk.get("markets") or []:
                if market.get("key") != "h2h":
                    continue
                prices = {o.get("name"): o.get("price") for o in market.get("outcomes") or []}
                if home in prices and away in prices:
                    try:
                        ih = _implied_from_decimal(float(prices[home]))
                        ia = _implied_from_decimal(float(prices[away]))
                        ih, ia = _devig_two_way(ih, ia)
                        ph_list.append(ih)
                        pa_list.append(ia)
                        books += 1
                    except (TypeError, ValueError):
                        continue
        if not ph_list:
            return None
        return {
            "p_home": sum(ph_list) / len(ph_list),
            "p_away": sum(pa_list) / len(pa_list),
            "books": books,
        }


_bridge: Optional[OddsBridge] = None


def get_odds_bridge() -> OddsBridge:
    global _bridge
    if _bridge is None:
        _bridge = OddsBridge()
    return _bridge
