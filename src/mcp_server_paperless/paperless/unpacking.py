"""Reading a compressed body in bounded pieces.

The decoders of httpx2 bound what one piece unpacks to, but not what unpacks to nothing: data after
the end of the stream is kept (and copied again with every piece), empty blocks cost time only. So
gzip and deflate are unpacked here, where the end of the stream is the end of the body, and a JSON
read counts the bytes that arrive, too. A gzip stream may hold several members, one after the
other: a streamed read unpacks each, and the end of the last one is the end of the body; a page
read with ``unpacked`` refuses a second member as data after the end (decision-77).
"""

import zlib
from typing import TYPE_CHECKING, Final, cast, final, override

from httpx2 import AsyncByteStream, DecodingError, Response

from mcp_server_paperless.domain.errors import AnswerTooLarge

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterable, Iterator

# The encodings that are unpacked here, as they are asked for.
ENCODINGS: Final = ("gzip", "deflate")
PIECE: Final = 1024 * 1024
# The first bytes that tell a zlib stream from a raw one (both are sent as "deflate").
HEADER: Final = 2
# The encodings left to httpx2 (brotli if it is installed): data after their end is not kept.
OTHERS: Final = ("br", "zstd")
MAX_LAYERS: Final = 5  # as in httpx2
# How a gzip member starts, and how zlib is told to read one.
MAGIC: Final = b"\x1f\x8b"
GZIP_BITS: Final = zlib.MAX_WBITS | 16


class BrokenBodyError(Exception):
    """A compressed body is broken, cut off or goes on after its end."""


@final
class Cut(AsyncByteStream):
    """The first ``limit`` bytes of a stream, as they arrive."""

    def __init__(self, stream: object, limit: int) -> None:
        """Cut ``stream``, the one of an async response."""
        self._stream: AsyncByteStream = cast("AsyncByteStream", stream)
        self._left: int = limit

    @override
    async def __aiter__(self) -> AsyncGenerator[bytes]:
        async for chunk in self._stream:
            yield chunk[: self._left]
            self._left -= len(chunk)
            if self._left <= 0:
                return

    @override
    async def aclose(self) -> None:
        await self._stream.aclose()


def _zlibbed(start: bytes) -> bool:
    """Whether a stream is a zlib one: its header says so, and what is there unpacks as one."""
    if start[0] & 0x0F != zlib.DEFLATED or int.from_bytes(start[:HEADER]) % 31:
        return False
    try:
        _ = zlib.decompressobj().decompress(start, PIECE)
    except zlib.error:
        return False
    return True


@final
class _Unpacker:
    """Unpacks one stream; with ``members``, every gzip member of it, one after the other."""

    def __init__(self, encoding: str, *, members: bool = False) -> None:
        self._gzip: bool = encoding == "gzip"
        self._members: bool = members and self._gzip
        self._start: bytes = b""
        self._stream = None
        # The start of what came after the end of a member, if it may start another one.
        self._after: bytes = b""
        self._junk: bool = False  # what came after the end is no member

    def unpack(self, data: bytes) -> Iterator[bytes]:
        """What ``data`` unpacks to, at most ``PIECE`` bytes at a time; none after the end.

        Raises:
            BrokenBodyError: It is broken.
        """
        if self._stream is None:
            data = self._start + data
            if len(data) < HEADER:
                self._start = data
                return
            bits = zlib.MAX_WBITS if _zlibbed(data) else -zlib.MAX_WBITS
            self._stream = zlib.decompressobj(GZIP_BITS if self._gzip else bits)
        held = bytearray()  # the pieces of many small members, joined
        while (rest := self._next(data)) is not None:
            stream, data = self._stream, rest
            going = bool(data)
            while going:
                try:
                    piece = stream.decompress(data, PIECE - len(held))
                except zlib.error as error:
                    raise BrokenBodyError from error
                data = stream.unconsumed_tail
                held += piece
                full = len(held) == PIECE
                if full:
                    yield bytes(held)
                    held.clear()
                # More can wait inside, also when all data has gone in; none after the end.
                going = full and not stream.eof
            if not stream.eof:
                break
            data = stream.unused_data
        if held:
            yield bytes(held)

    def _next(self, data: bytes) -> bytes | None:
        """What is to be unpacked now; none if what follows the end of the stream is no member.

        After the end of a gzip member a new stream starts where the next member does.
        """
        if self._stream is None or not self._stream.eof:
            return data
        after = self._after + data
        if self._junk or not after:
            return None
        if not self._members or not MAGIC.startswith(after[: len(MAGIC)]):
            self._after, self._junk = b"", True  # refused or left out, as data after the end
            return None
        if len(after) < len(MAGIC):
            self._after = after
            return None
        self._after = b""
        self._stream = zlib.decompressobj(GZIP_BITS)
        return after

    @property
    def ended(self) -> bool:
        """The stream came to its end, and nothing waits to tell whether another member starts."""
        return self._stream is not None and self._stream.eof and not self._after

    @property
    def exceeded(self) -> bool:
        """Data came after the end of the stream, and it starts no member that is read."""
        return self._junk


async def decoded(response: Response) -> AsyncGenerator[bytes]:
    """The streamed body like ``aiter_bytes()``, but it ends where a gzip or deflate stream ends.

    A gzip stream ends with its last member. At most one piece is read on from there, to see the
    end of the answer if it is there. A stream without an end gives what arrived, as with httpx2.

    Raises:
        DecodingError: The body is broken, or packed more than ``MAX_LAYERS`` times.
    """
    # Not aiter_raw(): see unpacked().
    body = cast("AsyncIterable[bytes]", response.stream)
    names = response.headers.get_list("Content-Encoding", split_commas=True)
    layers = [name for n in names if (name := n.lower()) in {*ENCODINGS, *OTHERS}]
    if len(layers) > MAX_LAYERS:
        message = f"Cannot apply more than {MAX_LAYERS} content encodings."
        raise DecodingError(message)
    for layer in reversed(layers):
        if layer in ENCODINGS:
            body = _to_its_end(body, layer)
        else:
            body = Response(200, headers={"Content-Encoding": layer}, content=body).aiter_bytes()
    async for chunk in body:
        yield chunk


async def _to_its_end(body: AsyncIterable[bytes], encoding: str) -> AsyncGenerator[bytes]:
    unpacker = _Unpacker(encoding, members=True)
    async for chunk in body:
        try:
            for piece in unpacker.unpack(chunk):
                yield piece
        except BrokenBodyError as error:
            message = "The body cannot be unpacked."
            raise DecodingError(message) from error
        if unpacker.exceeded:
            return


async def unpacked(response: Response, encoding: str, max_bytes: int) -> AsyncGenerator[bytes]:
    """The streamed body, unpacked if ``encoding`` is one of ``ENCODINGS``, as it arrives.

    Raises:
        AnswerTooLarge: More than ``max_bytes`` bytes arrived.
        BrokenBodyError: See there.
    """
    unpacker = _Unpacker(encoding) if encoding in ENCODINGS else None
    arrived = 0
    # Not aiter_raw(): the schema guard of the tests has read the body already.
    body = cast("AsyncByteStream", response.stream)
    async for chunk in body:
        arrived += len(chunk)
        if arrived > max_bytes:
            path = response.request.url.path
            message = f"Paperless sent more than {max_bytes} bytes for GET {path}."
            raise AnswerTooLarge(message)
        if unpacker is None:
            yield chunk
        else:
            for piece in unpacker.unpack(chunk):
                yield piece
            if unpacker.exceeded:
                raise BrokenBodyError
    if unpacker is not None and not unpacker.ended:
        raise BrokenBodyError
