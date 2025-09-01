import json
import threading
from queue import Queue, Empty
from typing import Dict, List, Any


class Broadcaster:
    """بث بسيط قائم على الذاكرة باستخدام قوائم انتظار لكل مستخدم.
    غير دائم ومناسب للإشعارات الفورية الخفيفة داخل عملية واحدة.
    """
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: Dict[int, List[Queue]] = {}

    def subscribe(self, user_id: int) -> Queue:
        q: Queue = Queue()
        with self._lock:
            self._subs.setdefault(user_id, []).append(q)
        return q

    def unsubscribe(self, user_id: int, q: Queue) -> None:
        with self._lock:
            lst = self._subs.get(user_id)
            if not lst:
                return
            try:
                lst.remove(q)
            except ValueError:
                pass
            if not lst:
                self._subs.pop(user_id, None)

    def publish(self, user_id: int, payload: Any) -> None:
        """دفع رسالة إلى جميع المشتركين لهذا المستخدم."""
        with self._lock:
            lst = list(self._subs.get(user_id, []))
        for q in lst:
            try:
                q.put_nowait(payload)
            except Exception:
                # نتجاهل ازدحام الطابور في هذا السياق البسيط
                pass


# مُصدِّر وحيد للاستيراد عبر بقية التطبيق
broadcaster = Broadcaster()
