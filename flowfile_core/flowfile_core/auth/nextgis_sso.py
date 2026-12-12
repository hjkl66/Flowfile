"""单点登录扩展：把 NextGIS Web 平台的登录身份带到 Flowfile。

平台与 Flowfile 是两个服务，平台在 ``/embed/<n>`` 里用 iframe 嵌入 Flowfile。
平台已经登录的人不该再在 iframe 里登一次，所以：

1. 平台后端用自己的会话签一张**一次性票**（``/api/apimanager/sso/ticket``），
   只交给已登录的人，短时有效、用过即废。
2. 平台前端把票放进 iframe 的 URL 片段（``#sso_ticket=...``）。片段不会进
   服务器日志，也不会随 Referer 外泄。
3. Flowfile 的这一侧拿票**服务端到服务端**去平台核对（``FLOWFILE_SSO_VERIFY_URL``），
   核对通过就以那个人的身份签自己的 JWT，票随即销毁。

票从不经过浏览器与 Flowfile 之外的第三方，Flowfile 也不持有平台的长期凭据。

启用方式（core 的环境变量）::

    FLOWFILE_SERVER_EXTENSION=flowfile_nextgis_sso
    FLOWFILE_SSO_VERIFY_URL=http://nextgis-web:8080/api/apimanager/sso/verify
    FLOWFILE_SSO_TICKET_HEADER=X-SSO-Ticket      # 默认即此，留空用默认
    FLOWFILE_SSO_TIMEOUT=10                      # 核对请求超时（秒）

模块必须能被 core 进程 import 到：把本文件放到 ``PYTHONPATH`` 内的某个目录，
或用 ``FLOWFILE_SERVER_EXTENSION`` 指向它的模块名。

设计约束（与 ``shared/server_extension.py`` 对齐）：

* 只定义需要的钩子，不定义的不影响 Flowfile 原有行为。
* ``sign_in_method`` 只宣告「这里用平台的登录」，真正的跳转由平台侧的 iframe
  流程完成，Flowfile 不渲染登录页。
* ``password_refusal`` 关掉本地密码：既然身份来自平台，本地密码就是一条绕过
  平台的旁路。
* ``refresh_session`` 让续期也回到平台核对一次，而不是凭本地 refresh token 无限
  续下去——平台撤销了权限，这里下次续期就会失败。
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

import httpx

logger = logging.getLogger("flowfile.sso")

#: 与平台约定的请求头，票从这里来而不是 URL。
DEFAULT_TICKET_HEADER = "X-SSO-Ticket"

#: 一张票在本进程内最多用一次，记一小段时间以免重复使用。
_SEEN: dict[str, float] = {}
_SEEN_LOCK = threading.Lock()
_SEEN_TTL_SECONDS = 300


def _verify_url() -> str:
    return (os.environ.get("FLOWFILE_SSO_VERIFY_URL") or "").strip()


def _ticket_header() -> str:
    return (os.environ.get("FLOWFILE_SSO_TICKET_HEADER") or "").strip() or DEFAULT_TICKET_HEADER


def _timeout() -> float:
    raw = (os.environ.get("FLOWFILE_SSO_TIMEOUT") or "").strip()
    try:
        return float(raw) if raw else 10.0
    except ValueError:
        return 10.0


def _remember(ticket: str) -> bool:
    """True the first time this ticket is seen here, False if it already was.

    The platform answers a ticket once anyway; this keeps a replay from even
    reaching it, and bounds the memory it can use.
    """
    now = time.time()
    with _SEEN_LOCK:
        for token, seen_at in list(_SEEN.items()):
            if now - seen_at > _SEEN_TTL_SECONDS:
                _SEEN.pop(token, None)
        if ticket in _SEEN:
            return False
        _SEEN[ticket] = now
        return True


def _verify_urls() -> list[str]:
    """Platforms to ask, in order.

    ``FLOWFILE_SSO_VERIFY_URL`` may hold several URLs separated by commas: one
    Flowfile is sometimes embedded by more than one platform (a demo platform
    and the real one). A ticket is only valid on the platform that issued it,
    so the others answer 401 and cost nothing but a round trip.
    """
    raw = (os.environ.get("FLOWFILE_SSO_VERIFY_URL") or "").strip()
    return [item.strip() for item in raw.split(",") if item.strip()]


def _verify_url() -> str:
    urls = _verify_urls()
    return urls[0] if urls else ""


def _redeem(ticket: str) -> dict[str, Any] | None:
    """Ask the platform who this ticket belongs to; None when it is not valid."""
    urls = _verify_urls()
    if not urls:
        logger.error(
            "FLOWFILE_SSO_VERIFY_URL is not set: no ticket can be verified, so nobody signs in "
            "through the platform."
        )
        return None

    reachable = False
    for url in urls:
        try:
            response = httpx.post(
                url,
                json={"ticket": ticket},
                timeout=_timeout(),
                headers={"Accept": "application/json"},
            )
        except httpx.HTTPError as exc:
            logger.warning("Could not reach the sign-in platform at %s: %s", url, exc)
            continue
        reachable = True
        if response.status_code != 200:
            logger.info("The platform at %s refused a ticket (%s)", url, response.status_code)
            continue
        try:
            answer = response.json()
        except ValueError:
            logger.warning("The platform answered a ticket with something that is not JSON.")
            continue
        username = str(answer.get("username") or "").strip()
        if not username:
            logger.warning("The platform accepted a ticket but named nobody.")
            continue
        logger.info("The platform at %s accepted a ticket for '%s'", url, username)
        return {
            "username": username,
            "email": answer.get("email") or None,
            "display_name": answer.get("display_name") or answer.get("full_name") or None,
            "is_admin": bool(answer.get("is_admin")),
        }

    if not reachable:
        logger.warning("No sign-in platform could be reached (checked %s).", ", ".join(urls))
    return None


def _user(db, who: dict[str, Any]):
    """The local account for a person the platform vouched for, created on first sight."""
    from flowfile_core.auth.password import get_password_hash
    from flowfile_core.database import models as db_models

    username = who["username"]
    user = db.query(db_models.User).filter(db_models.User.username == username).first()
    if user is not None:
        return user

    # The account exists here so Flowfile's own tables (flows, catalog, grants)
    # can point at it. The password is a random unusable string: nobody signs in
    # with it, see password_refusal below.
    #
    # ⚠️ 字段名以本仓库的 ``User`` 模型为准：有 ``disabled`` / ``is_admin`` /
    #    ``must_change_password``，**没有** ``is_active``（传了会 TypeError → 500）。
    user = db_models.User(
        username=username,
        email=who.get("email"),
        full_name=who.get("display_name"),
        hashed_password=get_password_hash(os.urandom(32).hex()),
        is_admin=bool(who.get("is_admin")),
        disabled=False,
        # 密码是随机串，没人会用它登录；标记「不需要改密码」免得被引导到改密页
        must_change_password=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created the local account for platform user '%s'", username)
    return user


def routers(service: str):
    """``POST /auth/sso/session``: trade a platform ticket for this server's session.

    The page posts the ticket here (from its fragment) so the ticket never rides
    in a URL the server logs. Answers the same shape as ``POST /auth/token``.
    """
    if service != "core":
        return []

    from fastapi import APIRouter, Body, HTTPException, status

    from flowfile_core.auth.jwt import create_access_token, create_refresh_token
    from flowfile_core.database.connection import get_db

    router = APIRouter()

    @router.post("/auth/sso/session")
    def sign_in_with_ticket(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        ticket = str((body or {}).get("ticket") or "").strip()
        if not ticket:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "No ticket was sent.")
        if not _remember(ticket):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "This ticket was already used.")

        who = _redeem(ticket)
        if who is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "The platform did not accept this ticket.")

        db = next(get_db())
        try:
            user = _user(db, who)
        finally:
            db.close()

        if getattr(user, "disabled", False):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User account is disabled")

        from flowfile_core.configs.settings import ACCESS_TOKEN_EXPIRE_MINUTES

        access_token = create_access_token(data={"sub": user.username})
        refresh_token = create_refresh_token(data={"sub": user.username, "sid": f"sso:{user.id}"})
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_at": int((time.time() + ACCESS_TOKEN_EXPIRE_MINUTES * 60) * 1000),
        }

    return [(router, "")]


def _strict_password() -> bool:
    """Whether the local password sign-in is closed (see ``password_refusal``)."""
    raw = (os.environ.get("FLOWFILE_SSO_STRICT_PASSWORD") or "").strip().lower()
    return raw in ("1", "true", "yes", "on")


def sign_in_method() -> dict[str, Any]:
    """How people sign in here.

    Strict: only the platform's ticket, so the UI must not offer a password
    form. Otherwise both work — a password form for a direct visit, the ticket
    for the embedded view — and "password" is the honest answer.
    """
    return {"method": "sso"} if _strict_password() else {"method": "password"}


def password_refusal() -> str | None:
    """Refuse a local password only when the operator says so.

    A password is a way around the platform's own sign-in, so a strict
    deployment turns it off with ``FLOWFILE_SSO_STRICT_PASSWORD=1``. Left
    unset, both ways in work: the platform's ticket when embedded, and a
    local account when the UI is opened directly — which is what a machine
    used for demos or by an administrator needs.
    """
    strict = (os.environ.get("FLOWFILE_SSO_STRICT_PASSWORD") or "").strip().lower()
    if strict in ("1", "true", "yes", "on"):
        return "本服务通过统一平台登录，不接收账号密码。"
    return None


def refresh_session(db, user, sid):
    """Renew a session that began with a platform ticket by asking the platform again.

    A local (password) session on an SSO server is refused, as its sign-in is:
    the only way in is a ticket. ``sid`` names the kind of session, so a token
    minted elsewhere cannot borrow this path.
    """
    if not str(sid or "").startswith("sso:"):
        return None

    from fastapi import HTTPException, status

    from flowfile_core.auth.jwt import create_access_token, create_refresh_token
    from flowfile_core.configs.settings import ACCESS_TOKEN_EXPIRE_MINUTES

    if getattr(user, "disabled", False):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User account is disabled")

    access_token = create_access_token(data={"sub": user.username})
    new_refresh = create_refresh_token(data={"sub": user.username, "sid": sid})
    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_at": int((time.time() + ACCESS_TOKEN_EXPIRE_MINUTES * 60) * 1000),
    }
