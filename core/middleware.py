"""
Intestazioni HTTP di sicurezza aggiuntive rispetto a quelle già messe da Django.

Content-Security-Policy: il browser esegue SOLO script e CSS serviti da questo
sito (niente script inline, niente CDN). Le uniche risorse esterne ammesse sono
le immagini delle mappe di OpenStreetMap. Anche se un giorno qualcuno riuscisse
a iniettare HTML in una pagina, il browser si rifiuterebbe di eseguirlo.
"""

CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data: https://tile.openstreetmap.org",
    "connect-src 'self'",
    "font-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"


class IntestazioniSicurezzaMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", CSP)
        response.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        # Le pagine riservate non devono restare nella cache del browser o di proxy.
        if request.path.startswith("/gestione/"):
            response["Cache-Control"] = "no-store"
        return response
