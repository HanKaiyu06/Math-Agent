"""Shared wire and storage limits. Errors never interpolate input or credentials."""
import json
import os
import re

MAX_ROUNDS = 4
MAX_ACTION = 4096
MAX_REQUEST = 32768
MAX_RESPONSE = 65536
MAX_TRACE = 131072
MAX_RESULT = 12288


class Fault(ValueError):
    """Only constant, public messages may be passed here."""


def require(condition, message="数据结构或字段不符合约定"):
    if not condition:
        raise Fault(message)


def bounded(value, size):
    require(type(value) is str and 0 < len(value) <= size and
            value.isprintable() and value.strip(), "字段为空、过长或含控制字符")
    require(len(value.encode("utf-8")) <= size, "字段超过 UTF-8 字节上限")
    unsecret(value)
    return value


def unsecret(value):
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    require(not (key and key in value) and
            not re.search(r"sk-[a-zA-Z0-9_-]{16,}", value),
            "检测到疑似密钥，拒绝处理该输入")


def budget(value):
    require(type(value) is int and 1 <= value <= MAX_ROUNDS, "轮次必须是 1 至 4 的整数")
    return value


def fields(data, names):
    require(type(data) is dict and set(data) == set(names))


def pack(value, cap=MAX_TRACE):
    try:
        binary = json.dumps(value, ensure_ascii=False, allow_nan=False,
                            separators=(",", ":"), sort_keys=True).encode("utf-8")
    except (ValueError, TypeError, RecursionError):
        raise Fault("无法编码为受限 JSON") from None
    require(len(binary) <= cap, "JSON 超出字节上限")
    unsecret(binary.decode("utf-8"))
    return binary


def _unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "拒绝重复 JSON 键")
    return data


def _integer(token):
    require(len(token) <= 20, "JSON 整数过长")
    return int(token)


def _constant(_):
    raise Fault("拒绝非标准 JSON 数值")


def unpack(raw, cap):
    require(type(raw) is bytes and len(raw) <= cap, "JSON 非字节串或超过上限")
    try:
        text = raw.decode("utf-8")
        # Bound depth before handing data to the recursive JSON decoder.
        depth = 0
        quoted = escaped = False
        for c in text:
            if quoted:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    quoted = False
            elif c == '"':
                quoted = True
            elif c in "[{":
                depth += 1
                require(depth <= 16, "JSON 嵌套过深")
            elif c in "]}":
                depth -= 1
        return json.loads(text, object_pairs_hook=_unique, parse_int=_integer,
                          parse_constant=_constant)
    except Fault:
        raise
    except (ValueError, RecursionError):
        raise Fault("JSON 解码失败") from None
