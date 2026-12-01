# SPDX-FileCopyrightText: 2026 Yunqi Inc
# SPDX-License-Identifier: Apache-2.0

from typing import Any

from ._runtime import _RuntimeBaseUDAF


class BaseUDAF(_RuntimeBaseUDAF):  # type: ignore[misc]
    """Base class for user-defined aggregate functions.

    Subclasses are annotated with :func:`czudf.annotate` and implement four
    methods:

    * :meth:`new_buffer` creates a fresh aggregation buffer.
    * :meth:`iterate` aggregates one input row into a buffer.
    * :meth:`merge` merges a partial buffer into another buffer.
    * :meth:`terminate` turns the final buffer into the result value.

    Example:

    >>> @annotate("bigint,bigint->bigint")
    ... class Sum(BaseUDAF):
    ...     def new_buffer(self):
    ...         return [0]
    ...     def iterate(self, buffer, x, y):
    ...         buffer[0] += x + y
    ...     def merge(self, buffer, pbuffer):
    ...         buffer[0] += pbuffer[0]
    ...     def terminate(self, buffer):
    ...         return buffer[0]

    ``BaseUDAF`` deliberately has no constructor state. This allows subclasses
    to define ``__init__`` without having to call ``super().__init__()``.
    """

    def new_buffer(self) -> Any:
        """Create and return a new aggregation buffer.

        Raises:
            NotImplementedError: Always, unless implemented by a subclass.
        """
        raise NotImplementedError(f"{type(self).__name__} must implement new_buffer()")

    def iterate(self, buffer: Any, *args: Any) -> None:
        """Aggregate one input row into ``buffer``.

        Args:
            buffer: The mutable buffer created by :meth:`new_buffer`.
            *args: Values from the input row.

        Raises:
            NotImplementedError: Always, unless implemented by a subclass.
        """
        raise NotImplementedError(f"{type(self).__name__} must implement iterate()")

    def merge(self, buffer: Any, pbuffer: Any) -> None:
        """Merge a partial buffer into ``buffer``.

        Args:
            buffer: The target mutable buffer.
            pbuffer: The partial buffer to merge into ``buffer``.

        Raises:
            NotImplementedError: Always, unless implemented by a subclass.
        """
        raise NotImplementedError(f"{type(self).__name__} must implement merge()")

    def terminate(self, buffer: Any) -> Any:
        """Return the final aggregate value of ``buffer``.

        Args:
            buffer: The buffer to finalize.

        Raises:
            NotImplementedError: Always, unless implemented by a subclass.
        """
        raise NotImplementedError(f"{type(self).__name__} must implement terminate()")
