# The recorder of the demo (`just demo`): vhs, with uv to run the released server from PyPI.
FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

FROM ghcr.io/charmbracelet/vhs:v2.0.1@sha256:fa3ee7d3a83ff04336b62cb9071ba81ad6a8ef3f55942d15b3d3cc40252b961c

COPY --from=uv /uv /uvx /usr/local/bin/
COPY demo.py demo.tape /demo/
WORKDIR /demo
# The packages as of this day, for the script and for the server; raise it with SERVER in demo.py.
ENV UV_EXCLUDE_NEWER=2026-11-23T12:00:00Z
# The seed also downloads everything the recording needs, so nothing is fetched on camera.
ENTRYPOINT ["sh", "-c", "uv run demo.py seed && vhs demo.tape && test -e played && cp new.gif /out/demo.gif"]
