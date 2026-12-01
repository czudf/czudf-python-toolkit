# SPDX-FileCopyrightText: 2026 Yunqi Inc
# SPDX-License-Identifier: Apache-2.0

import importlib
import sys
from types import ModuleType
from typing import Any

import pytest

from czudf import BaseUDAF, _runtime, _udaf, annotate


def _legacy_runtime_module() -> ModuleType:
    runtime_module = ModuleType("custom.runtime")
    runtime_module.udtf_base_class = lambda: object  # type: ignore[attr-defined]
    runtime_module.register_function = lambda: (  # type: ignore[attr-defined]
        lambda signature: lambda cls: cls
    )
    runtime_module.udtf_decorator = lambda: (  # type: ignore[attr-defined]
        lambda return_type: lambda cls: cls
    )
    return runtime_module


def _run_udaf(
    udaf: BaseUDAF,
    rows: list[tuple[Any, ...]],
) -> Any:
    buffer = udaf.new_buffer()
    for row in rows:
        udaf.iterate(buffer, *row)
    return udaf.terminate(buffer)


def test_udaf_aggregates_rows() -> None:
    class Sum(BaseUDAF):
        def new_buffer(self) -> list[int]:
            return [0]

        def iterate(self, buffer: list[int], x: int, y: int) -> None:
            buffer[0] += x + y

        def merge(self, buffer: list[int], pbuffer: list[int]) -> None:
            buffer[0] += pbuffer[0]

        def terminate(self, buffer: list[int]) -> int:
            return buffer[0]

    assert _run_udaf(Sum(), [(1, 2), (3, 4)]) == 10


def test_udaf_merges_partial_buffers() -> None:
    class Mean(BaseUDAF):
        def new_buffer(self) -> list[int]:
            return [0, 0]

        def iterate(self, buffer: list[int], value: int) -> None:
            buffer[0] += value
            buffer[1] += 1

        def merge(self, buffer: list[int], pbuffer: list[int]) -> None:
            buffer[0] += pbuffer[0]
            buffer[1] += pbuffer[1]

        def terminate(self, buffer: list[int]) -> float:
            return buffer[0] / buffer[1] if buffer[1] else 0.0

    left = Mean()
    left_buffer = left.new_buffer()
    for value in (1, 2, 3):
        left.iterate(left_buffer, value)

    right = Mean()
    right_buffer = right.new_buffer()
    for value in (4, 5):
        right.iterate(right_buffer, value)

    left.merge(left_buffer, right_buffer)
    assert left.terminate(left_buffer) == 3.0


def test_udaf_does_not_require_super_init() -> None:
    class Count(BaseUDAF):
        def __init__(self) -> None:
            self.offset = 1

        def new_buffer(self) -> list[int]:
            return [self.offset]

        def iterate(self, buffer: list[int], value: Any) -> None:
            buffer[0] += 1

        def merge(self, buffer: list[int], pbuffer: list[int]) -> None:
            buffer[0] += pbuffer[0]

        def terminate(self, buffer: list[int]) -> int:
            return buffer[0]

    assert _run_udaf(Count(), [("a",), ("b",)]) == 3


@pytest.mark.parametrize(
    ("method", "args", "message"),
    [
        ("new_buffer", (), "must implement new_buffer"),
        ("iterate", ([0], 1), "must implement iterate"),
        ("merge", ([0], [1]), "must implement merge"),
        ("terminate", ([0],), "must implement terminate"),
    ],
)
def test_udaf_methods_must_be_implemented(
    method: str,
    args: tuple[Any, ...],
    message: str,
) -> None:
    with pytest.raises(NotImplementedError, match=message):
        getattr(BaseUDAF(), method)(*args)


def test_udaf_works_with_annotate() -> None:
    @annotate("bigint,bigint->bigint")
    class Sum(BaseUDAF):
        def new_buffer(self) -> list[int]:
            return [0]

        def iterate(self, buffer: list[int], x: int, y: int) -> None:
            buffer[0] += x + y

        def merge(self, buffer: list[int], pbuffer: list[int]) -> None:
            buffer[0] += pbuffer[0]

        def terminate(self, buffer: list[int]) -> int:
            return buffer[0]

    assert _run_udaf(Sum(), [(1, 2)]) == 3


def test_base_udaf_inherits_platform_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class PlatformBaseUDAF:
        pass

    runtime_module = ModuleType("custom.runtime")
    runtime_module.udtf_base_class = lambda: object  # type: ignore[attr-defined]
    runtime_module.udaf_base_class = lambda: PlatformBaseUDAF  # type: ignore[attr-defined]
    runtime_module.register_function = lambda: (  # type: ignore[attr-defined]
        lambda signature: lambda cls: cls
    )
    runtime_module.udtf_decorator = lambda: (  # type: ignore[attr-defined]
        lambda return_type: lambda cls: cls
    )

    with monkeypatch.context() as context:
        context.setenv("CZUDF_RUNTIME_MODULE", "custom.runtime")
        context.setitem(sys.modules, "custom.runtime", runtime_module)
        importlib.reload(_runtime)
        runtime_udaf_module = importlib.reload(_udaf)

        assert issubclass(runtime_udaf_module.BaseUDAF, PlatformBaseUDAF)

    importlib.reload(_runtime)
    importlib.reload(_udaf)


def test_base_udaf_falls_back_without_udaf_runtime_hook(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_module = _legacy_runtime_module()

    with monkeypatch.context() as context:
        context.setenv("CZUDF_RUNTIME_MODULE", "custom.runtime")
        context.setitem(sys.modules, "custom.runtime", runtime_module)
        importlib.reload(_runtime)
        runtime_udaf_module = importlib.reload(_udaf)

        assert runtime_udaf_module.BaseUDAF.__mro__[1] is _runtime._BaseUDAFStub

    importlib.reload(_runtime)
    importlib.reload(_udaf)
