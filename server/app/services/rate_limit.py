"""로그인·가입 횟수 제한. 횟수는 Redis 에 세고, 정해진 시간이 지나면 저절로 0이 된다.

주의: 도커로 돌리면 모든 접속이 같은 주소(도커 게이트웨이)로 보일 수 있어서 주소별 한도는 넉넉하게 둔다.
비밀번호 추측은 주로 이메일별 실패 횟수로 막는다.
"""

from __future__ import annotations

import hashlib
import logging
from functools import lru_cache
from typing import Annotated, Protocol

from fastapi import Depends, HTTPException, status

from app.config import get_settings

log = logging.getLogger(__name__)


class Counter(Protocol):
    def hit(self, key: str, window: int) -> tuple[int, int]: ...
    def reset(self, key: str) -> None: ...


class RedisCounter:
    def __init__(self, url: str) -> None:
        import redis

        self.client = redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1)

    def hit(self, key: str, window: int) -> tuple[int, int]:
        """1 늘리고 (지금까지 횟수, 0이 될 때까지 남은 초)를 돌려준다."""
        with self.client.pipeline() as p:  # 한 번에 실행해서 만료 시간 없는 숫자가 남지 않게 한다
            p.set(key, 0, ex=window, nx=True)
            p.incr(key)
            p.ttl(key)
            _, count, ttl = p.execute()
        return int(count), max(int(ttl), 1)

    def reset(self, key: str) -> None:
        self.client.delete(key)


@lru_cache
def get_counter() -> Counter:
    return RedisCounter(get_settings().redis_url)


CounterDep = Annotated[Counter, Depends(get_counter)]


def _key(name: str, who: str) -> str:
    # 이메일·IP 를 그대로 남기지 않는다
    return f"limit:{name}:{hashlib.sha256(who.encode('utf-8')).hexdigest()[:32]}"


def check(counter: Counter, name: str, who: str, limit: int, window: int) -> None:
    """횟수를 1 늘리고, 한도를 넘었으면 429 오류. Redis 가 꺼져 있으면 막지 않고 통과시킨다."""
    try:
        count, wait = counter.hit(_key(name, who), window)
    except Exception as e:
        log.warning("횟수 제한을 확인하지 못함 (Redis): %s", e)
        return
    if count > limit:
        minutes = -(-wait // 60)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"너무 많이 시도했어요. {minutes}분 뒤에 다시 해 주세요",
                            headers={"Retry-After": str(wait)})


def clear(counter: Counter, name: str, who: str) -> None:
    try:
        counter.reset(_key(name, who))
    except Exception as e:
        log.warning("횟수를 지우지 못함 (Redis): %s", e)
