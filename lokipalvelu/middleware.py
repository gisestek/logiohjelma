class TurvaOtsakkeet:
    """Estää selainta lataamasta mitään muualta kuin omalta palvelimelta."""

    CSP = (
        "default-src 'self'; "
        "img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; "
        "worker-src 'self' blob:; "
        "connect-src 'self'; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        vastaus = self.get_response(request)
        vastaus.setdefault("Content-Security-Policy", self.CSP)
        vastaus.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(self)")
        vastaus.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return vastaus
