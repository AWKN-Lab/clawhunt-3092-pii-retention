"""对象存储 mock：只用于测试与本地验证，不连真实对象存储。

接口与生产对象存储客户端对齐（put / get / delete / exists），
删除是真实删除（键从字典里去掉），不是打删除标记。
"""

from __future__ import annotations


class ObjectStorageMock:
    """内存对象存储：键 -> 字节内容。"""

    def __init__(self) -> None:
        self._objects: dict[str, bytes] = {}

    def put(self, key: str, content: bytes) -> None:
        self._objects[key] = content

    def get(self, key: str) -> bytes | None:
        return self._objects.get(key)

    def exists(self, key: str) -> bool:
        return key in self._objects

    def delete(self, key: str) -> bool:
        """删除指定键；键存在返回 True，不存在返回 False。"""
        if key in self._objects:
            del self._objects[key]
            return True
        return False

    def keys(self) -> list[str]:
        return sorted(self._objects)
