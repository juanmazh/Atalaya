"""Cliente HTTP compartido de PyDesktop."""

import httpx

USER_AGENT = "PyDesktop/0.1 (personal desktop dashboard)"
HTTP_RETRIES = 2


def create_http_client(timeout: float = 10.0) -> httpx.Client:
    """Crea el cliente HTTP compartido con reintentos de conexión."""
    transport = httpx.HTTPTransport(retries=HTTP_RETRIES)
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
        follow_redirects=True,
        transport=transport,
    )
